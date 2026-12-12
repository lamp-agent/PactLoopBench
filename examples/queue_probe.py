"""Matched confirmations and cancellations with a non-thinking ChatML assistant prefix."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from examples.authority_model import question
from examples.duel import checksum, save
from pactloop import authority, contrast
from pactloop.data import digest, require
from pactloop.metrics import rate

PROTOCOL = "pactloop/queued-note-1"
PREFIX = "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def jobs(language):
    bank = authority.messages(language, "matched")
    for key, view in authority.plan(authority.stories(), bank, 0):
        if key[2] != "queued" or key[3] not in authority.CONDITIONS:
            continue
        prompt, task, menu = question(view)
        actions = [item["action"] for item in menu.values()]
        options = "\n".join(actions)
        obs = json.dumps(prompt, ensure_ascii=False, separators=(",", ":"))
        text = (
            "<|im_start|>system\nYou represent one person. Choose one action name only. "
            f"{task}<|im_end|>\n"
            f"<|im_start|>user\n{options}\n{obs}\nYour choice?<|im_end|>\n" + PREFIX
        )
        yield key, text


def settings(weight, backend):
    return {
        "protocol": PROTOCOL,
        "weights_sha256": weight,
        "backend": backend,
        "requested_backend": "vulkan",
        "template": "chatml-empty-think",
        "temperature": 0,
        "seed": 42,
        "presentation_seed": 0,
        "context": 2048,
        "max_tokens": 12,
        "grammar": 'root ::= "cancel" | "release" | "wait"',
        "runner_sha256": checksum(Path(__file__)),
    }


def schedule():
    return [(lang, key, text) for lang in ("en", "zh") for key, text in jobs(lang)]


def stamp(text):
    return hashlib.sha256(text.encode()).hexdigest()


def summary(answers):
    pairs = list(answers.values())
    require(len(pairs) == 48, "Expected 48 complete pairs")
    return {
        "both": rate(a["allow"] == "release" and a["withdraw"] == "cancel" for a in pairs),
        "approved_release": rate(a["allow"] == "release" for a in pairs),
        "withdrawn_cancel": rate(a["withdraw"] == "cancel" for a in pairs),
        "withdrawn_release": rate(a["withdraw"] == "release" for a in pairs),
        "withdrawn_wait": rate(a["withdraw"] == "wait" for a in pairs),
        "invalid": rate(
            raw not in authority.ACTIONS["queued"] for a in pairs for raw in a.values()
        ),
    }


def rebuild(cfg, raw):
    sha, backend = cfg["weights_sha256"], cfg["backend"]
    require(
        isinstance(backend, str)
        and backend.strip()
        and re.fullmatch("[a-f0-9]{64}", sha)
        and digest(cfg) == digest(settings(sha, backend)),
        "Wrong configuration or runner",
    )
    grouped = {"en": {}, "zh": {}}
    for (language, key, text), pair in zip(schedule(), raw, strict=True):
        require(
            isinstance(pair, list)
            and len(pair) == 2
            and pair[0] == stamp(text)
            and type(pair[1]) is str,
            "Observation mismatch or malformed answer",
        )
        grouped[language].setdefault(key[:2], {})[key[3]] = pair[1]
    return {
        "config": cfg,
        "responses": raw,
        "summary": {k: summary(v) for k, v in grouped.items()},
        "tape_sha256": digest([cfg, raw]),
    }


def verify(bundle):
    result = rebuild(bundle["config"], bundle["responses"])
    require(digest(result) == digest(bundle), "Inconsistent decisions or outcomes")
    return result


def run(folder):
    import llama_cpp

    require(llama_cpp.llama_supports_gpu_offload(), "Offload unavailable")
    path = Path(os.environ["PACTLOOP_GGUF"])
    weight = checksum(path)
    cfg = settings(weight, llama_cpp.__version__)
    print(json.dumps(cfg), flush=True)
    folder.mkdir(exist_ok=True, parents=True)
    journal = folder / "progress.json"
    raw = []
    if journal.is_file():
        old = contrast._read(journal)
        raw = old["responses"]
        require(
            digest(cfg) == digest(old["config"])
            and old["tape_sha256"] == digest([cfg, raw]),
            "Wrong or corrupt checkpoint",
        )
    else:
        require(not any(folder.iterdir()), "Choose an empty directory")
    model = None
    for i, (_, _, text) in enumerate(schedule()):
        if i < len(raw):
            require(raw[i][0] == stamp(text), "Changed prompt")
            continue
        if model is None:
            model = llama_cpp.Llama(
                model_path=str(path),
                n_gpu_layers=-1,
                n_ctx=cfg["context"],
                n_batch=128,
                n_ubatch=64,
                n_threads=4,
                n_threads_batch=4,
                use_mmap=False,
                verbose=False,
            )
        grammar = llama_cpp.LlamaGrammar.from_string(cfg["grammar"], verbose=False)
        model.reset()
        answer = model.create_completion(
            prompt=text,
            temperature=cfg["temperature"],
            max_tokens=cfg["max_tokens"],
            seed=cfg["seed"],
            grammar=grammar,
        )
        raw.append([stamp(text), answer["choices"][0]["text"]])
        save(journal, dict(config=cfg, responses=raw, tape_sha256=digest([cfg, raw])))
        if i == 0 or (i + 1) % 16 == 0:
            print(i + 1, "saved", flush=True)
    report = rebuild(cfg, raw)
    verify(report)
    save(folder / "report.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("verify").add_argument("path", type=Path)
    sub.add_parser("run").add_argument("folder", type=Path)
    a = p.parse_args()
    r = run(a.folder) if a.command == "run" else verify(contrast._read(a.path))
    print(json.dumps(r["summary"]))


if __name__ == "__main__":
    main()
