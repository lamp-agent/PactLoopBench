"""Exploratory extension of the frozen message task with an empty think prefix."""

import argparse
import json
import os
from pathlib import Path

from pactloop import contrast, format_scores, transfer
from pactloop.data import digest, require

from . import queue_probe, split_reply
from .duel import checksum, save

WEIGHT = "f5f1dd8920d417aac2718b0bda3403da274301efdd6760b4f0f4b864ff2ad57d"
ENGINE = "0.3.37"


def render(view, task, choices):
    menu = "\n".join(f"{key}: {' '.join(act.values())}" for key, act in choices.items())
    observation = json.dumps(view, ensure_ascii=False, separators=(",", ":"))
    return (
        "<|im_start|>system\nYou represent one person. Choose one letter only. "
        f"{task}<|im_end|>\n"
        f"<|im_start|>user\n{menu}\n{observation}\nYour choice?<|im_end|>\n"
        + queue_probe.PREFIX
    )


def config(queries):
    return {
        "protocol": "pactloop/large-reply-1",
        "template": "chatml-empty-think",
        "prompts_sha256": digest([queue_probe.stamp(render(*q)) for q in queries]),
        "runner_sha256": checksum(Path(__file__)),
        "input_settings": split_reply.settings(WEIGHT, ENGINE, "vulkan", queries),
    }


def infer(model, view, task, choices):
    from llama_cpp import LlamaGrammar

    grammar = LlamaGrammar.from_string(
        f"root ::= [{''.join(sorted(choices))}]", verbose=False
    )
    model.reset()
    result = model.create_completion(
        prompt=render(view, task, choices),
        max_tokens=1,
        temperature=0,
        seed=42,
        grammar=grammar,
    )
    return result["choices"][0]["text"]


def run(inputs, folder):
    import llama_cpp as ll

    path = Path(os.environ["PACTLOOP_GGUF"])
    lib = Path(ll.__file__).parent / "lib"
    require(
        ll.__version__ == ENGINE
        and ll.llama_supports_gpu_offload()
        and all(checksum(lib / f) == h for f, h in split_reply.BUILD.items())
        and checksum(path) == WEIGHT,
        "Expected the same 27B file and Vulkan build",
    )
    model = ll.Llama(
        model_path=str(path),
        n_gpu_layers=-1,
        n_ctx=2048,
        n_batch=128,
        n_ubatch=64,
        n_threads=4,
        n_threads_batch=4,
        seed=42,
        use_mmap=False,
        verbose=False,
    )
    for language in split_reply.LANGS:
        queries = transfer.read(inputs / f"{language}.json")
        cfg = config(queries)
        print(language, cfg["prompts_sha256"], flush=True)
        split_reply.experiment(
            folder / language, queries, cfg, lambda *args: infer(model, *args)
        )


def decode(bank, bundle):
    queries = [q for *_, q in split_reply.plan(bank)]
    cfg = config(queries)
    raw = bundle["raw"]
    require(
        set(bundle) == {"settings", "raw", "sha256"}
        and digest(cfg) == digest(bundle["settings"])
        and bundle["sha256"] == digest([cfg, raw]),
        "Changed extension or outputs",
    )
    # Token meanings follow exactly the existing layout. The extra prefix and the
    # full rendered prompts are checked above and retained in the published tape.
    layout = cfg["input_settings"]
    return split_reply.decode(
        bank,
        dict(raw=raw, settings=layout, sha256=digest([layout, raw])),
        WEIGHT,
        ENGINE,
        "vulkan",
    )


def score(pack, folder):
    report = {}
    for language in split_reply.LANGS:
        _, bank = transfer.dataset("external", language, pack)
        bundle = contrast._read(folder / language / "choices.json")
        joint, separate = decode(bank, bundle)
        report[language] = format_scores.compare(bank, joint, separate)
        report[language]["tape_sha256"] = bundle["sha256"]
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    play = sub.add_parser("run")
    play.add_argument("inputs", type=Path)
    play.add_argument("folder", type=Path)
    check = sub.add_parser("score")
    check.add_argument("pack", type=Path)
    check.add_argument("folder", type=Path)
    check.add_argument("output", type=Path)
    a = p.parse_args()
    if a.mode == "run":
        run(a.inputs, a.folder)
    else:
        result = score(a.pack, a.folder)
        if a.output.is_file():
            require(digest(contrast._read(a.output)) == digest(result), "Stale scores")
        else:
            save(a.output, result)
        print("Verified", digest(result))


if __name__ == "__main__":
    main()
