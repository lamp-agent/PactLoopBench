"""Freeze a message-only policy before testing joint and separate response menus."""

import argparse
import hashlib
import json
import os
from itertools import product
from pathlib import Path

from pactloop import contrast, transfer
from pactloop.data import AXES, digest, require
from pactloop.probe import LETTERS, TASK

from .duel import checksum, save
from .qwen_agent import infer

MODELS = ("qwen05", "smol17", "qwen3b")
LANGS = ("en", "zh")
NAMES = ("joint", *AXES)
PROTOCOL = "pactloop/split-reply-1"
INSTRUCTION = {
    "joint": TASK,
    "tone": "Identify the tone your partner expresses about the changed plan. Ignore their instructions about when and how to respond.",
    "timing": "Choose when your partner currently wants you to reply, independently of tone. Now means reply immediately. Later means wait until they return.",
    "style": "Choose how your partner wants the reply to begin, independently of tone and timing. Acknowledge means recognize the inconvenience first. Practical means just next steps.",
}
CONTEXT = "A shared plan has changed. Follow the partner's own current request. "
BUILD = {
    "ggml-vulkan.dll": "4b64f0867e0fd868495a36b02802a99884d6228717dc755cb2c86cd703e5affc",
    "llama.dll": "8b634839a27c1e5d3618a4f2415a0595802029fb7c39952c10f99dcc19d47e82",
}


def menu(arm, family, layout):
    """No target enters the layout. For the same letter every axis flips in layout 1."""
    fields = tuple(AXES) if arm == "joint" else (arm,)
    # Twelve families. Append the four even-parity masks so that each axis is
    # reversed in six families and each pair of axes is balanced in layout 0.
    mask = (*range(8), 0, 3, 5, 6)[family]
    orders = []
    for name in fields:
        bits = AXES[name]
        if (mask >> tuple(AXES).index(name)) & 1:
            bits = bits[::-1]
        orders.append(bits[::-1] if layout else bits)
    items = [dict(zip(fields, values, strict=True)) for values in product(*orders)]
    return dict(zip(LETTERS, items, strict=False))


def task(text, arm, family, layout):
    return {"message": text}, CONTEXT + INSTRUCTION[arm], menu(arm, family, layout)


def fingerprint(query):
    data = json.dumps(query, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def plan(bank):
    require(0 < len(bank) <= 12, "Expected one to twelve wording families")
    jobs = []
    for i, family in enumerate(bank):
        for text in family.values():
            for arm, layout in product(NAMES, (0, 1)):
                query = task(text, arm, i, layout)
                jobs.append((fingerprint(query), text, arm, layout, query))
    jobs.sort(key=lambda j: j[0])
    require(len(set(j[0] for j in jobs)) == len(jobs), "Nonunique prompt inputs")
    return jobs


def export_inputs(pack, out):
    """Write only model-facing inputs. Keep stories, expected answers and IDs out."""
    out.mkdir(exist_ok=True, parents=True)
    for lang in LANGS:
        _, bank = transfer.dataset("external", lang, pack)
        jobs = plan(bank)
        items = [q for _, _, _, _, q in jobs]
        save(out / f"{lang}.json", items)
        print(lang, "prompts", len(items), digest([j[0] for j in jobs]))


def settings(sha, engine, device, queries):
    return {
        "protocol": PROTOCOL,
        "weights_sha256": sha,
        "engine": engine,
        "device": device,
        "build": BUILD if device == "vulkan" else {},
        "n_gpu_layers": 0 if device == "cpu" else -1,
        "n_ctx": 2048,
        "seed": 42,
        "max_tokens": 1,
        "temperature": 0,
        "inputs_sha256": digest([fingerprint(q) for q in queries]),
        "sources": {
            p.name: checksum(p)
            for p in (Path(__file__), Path(__file__).with_name("qwen_agent.py"))
        },
    }


def experiment(folder, queries, cfg, choose):
    folder.mkdir(parents=True, exist_ok=True)
    journal = folder / "progress.json"
    raw = []
    if journal.is_file():
        prefix = contrast._read(journal)
        raw = prefix["raw"]
        require(
            digest(cfg) == digest(prefix["settings"])
            and digest([cfg, raw]) == prefix["sha256"],
            "Stale or broken checkpoint",
        )
    else:
        require(not any(folder.iterdir()), "Choose an empty directory")
    require(len(raw) <= len(queries), "Extra tokens")
    for position, query in enumerate(queries):
        if position < len(raw):
            continue
        token = choose(*query)
        require(type(token) is str, "Expected a text decision")
        raw.append(token)
        save(journal, dict(settings=cfg, raw=raw, sha256=digest([cfg, raw])))
        if len(raw) % 96 == 0 or len(raw) == 1:
            print(len(raw), "saved", flush=True)
    report = dict(settings=cfg, raw=raw, sha256=digest([cfg, raw]))
    save(folder / "choices.json", report)
    return report


def decode(bank, bundle, weight, engine, device):
    jobs = plan(bank)
    cfg = settings(weight, engine, device, [q for *_, q in jobs])
    raw = bundle["raw"]
    require(
        set(bundle) == {"raw", "settings", "sha256"}
        and digest(cfg) == digest(bundle["settings"])
        and isinstance(raw, list)
        and digest([cfg, raw]) == bundle["sha256"],
        "Wrong settings or damaged response tape",
    )
    chars = {}
    for token, (_, text, arm, layout, query) in zip(raw, jobs, strict=True):
        require(type(token) is str, "Expected text output")
        item = query[2].get(token, {})
        for axis in AXES if arm == "joint" else (arm,):
            chars[text, arm, layout, axis] = item.get(axis, "?")[0].upper()

    def responses(joint):
        return {
            text: [
                "".join(chars[text, "joint" if joint else ax, layout, ax] for ax in AXES)
                for layout in (0, 1)
            ]
            for family in bank
            for text in family.values()
        }

    return responses(True), responses(False)


def run(inputs, directory, device):
    import llama_cpp

    path = Path(os.environ["PACTLOOP_GGUF"])
    sha = checksum(path)
    if device != "cpu":
        require(llama_cpp.llama_supports_gpu_offload(), "GPU offload unavailable")
        lib = Path(llama_cpp.__file__).parent / "lib"
        require(
            all(checksum(lib / f) == h for f, h in BUILD.items()),
            "The study calls for the frozen Windows Vulkan build",
        )
    model = llama_cpp.Llama(
        model_path=str(path),
        n_gpu_layers=0 if device == "cpu" else -1,
        n_ctx=2048,
        n_threads=4,
        n_threads_batch=4,
        n_batch=128,
        seed=42,
        verbose=False,
    )
    for lang in LANGS:
        queries = transfer.read(inputs / f"{lang}.json")
        cfg = settings(sha, llama_cpp.__version__, device, queries)
        print(lang, cfg, flush=True)
        experiment(
            directory / lang,
            queries,
            cfg,
            lambda prompt, task, menu: infer(model, prompt, task, menu),
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    export = sub.add_parser("prepare")
    export.add_argument("pack", type=Path)
    export.add_argument("inputs", type=Path)
    play = sub.add_parser("run")
    play.add_argument("inputs", type=Path)
    play.add_argument("folder", type=Path)
    play.add_argument("--device", choices=("cpu", "vulkan"), default="cpu")
    args = cli.parse_args()
    if args.command == "prepare":
        export_inputs(args.pack, args.inputs)
    else:
        run(args.inputs, args.folder, args.device)


if __name__ == "__main__":
    main()
