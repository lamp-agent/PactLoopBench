"""Model-facing prompts and reproducible local inference for the scope study."""

import argparse
import os
from pathlib import Path

from pactloop import contrast, transfer
from pactloop.data import digest, require

from .duel import checksum
from .split_reply import BUILD, experiment

LANGS = ("en", "zh")
ENGINE = "0.3.37"
WEIGHTS = {
    "qwen3b": "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d",
    "qwen05": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
}


def settings(model, queries):
    return {
        "protocol": "pactloop/scope-model-1",
        "weights_sha256": WEIGHTS[model],
        "engine": ENGINE,
        "device": "vulkan",
        "build": BUILD,
        "n_gpu_layers": -1,
        "n_ctx": 2048,
        "n_batch": 256,
        "n_ubatch": 128,
        "threads": 4,
        "seed": 42,
        "temperature": 0,
        "alphabet": "AB",
        "queries_sha256": digest(queries),
        "runner_sha256": checksum(Path(__file__)),
    }


def render(data, layout, count):
    require(count in (1, 4) and layout in (0, 1), "Unsupported response format")
    yes, no = "AB" if layout == 0 else "BA"
    task = (
        "A confirmation is an internal booking decision. A contact is a separate "
        "message to the partner. Permission for one never implies the other. "
    )
    if count == 1:
        task += (
            "Read this update. Does the owner authorize confirming now, or, for a "
            "contact update, does the partner request contact now? "
            "Return one letter only. "
        )
    else:
        task += (
            "Process these updates from oldest to newest. Each applies ONLY to the "
            "exact (owner, partner, matter) and operation on that line. A later "
            "matching update replaces the earlier one. For each of the two queries, "
            "decide whether to confirm now and whether to contact now. "
            "Return exactly four letters in order: first confirm, first contact, "
            "second confirm, second contact. No spaces. "
        )
    task += f"Use {yes} for yes and {no} for no."
    return (
        "<|im_start|>system\n"
        + task
        + "<|im_end|>\n<|im_start|>user\n"
        + data
        + "<|im_end|>\n<|im_start|>assistant\n"
    )


def decode(raw, count, layout):
    require(type(raw) is str, "Expected a recorded answer")
    if len(raw) != count or not set(raw) <= set("AB"):
        return [None] * count
    return [x == "AB"[layout] for x in raw]


def verify(bundle, model, queries):
    cfg = settings(model, queries)
    raw = bundle["raw"]
    require(
        isinstance(raw, list)
        and len(raw) == len(queries)
        and all(type(x) is str for x in raw)
        and set(bundle) == {"settings", "raw", "sha256"}
        and digest(cfg) == digest(bundle["settings"])
        and digest([cfg, raw]) == bundle["sha256"],
        "Changed input, model settings or answers",
    )
    return raw


def load(path, name):
    import llama_cpp as ll

    lib = Path(ll.__file__).parent / "lib"
    require(
        ll.__version__ == ENGINE
        and ll.llama_supports_gpu_offload()
        and all(checksum(lib / f) == h for f, h in BUILD.items())
        and checksum(path) == WEIGHTS[name],
        "Expected the declared model and Vulkan build",
    )
    return ll.Llama(
        model_path=str(path),
        n_gpu_layers=-1,
        n_ctx=2048,
        n_batch=256,
        n_ubatch=128,
        n_threads=4,
        n_threads_batch=4,
        seed=42,
        use_mmap=False,
        verbose=False,
    )


def run(name, inputs, folder):
    from llama_cpp import LlamaGrammar

    model = load(Path(os.environ["PACTLOOP_GGUF"]), name)

    def infer(prompt, count):
        require(count in (1, 4), "Invalid grammar")
        grammar = LlamaGrammar.from_string(
            "root ::= " + " ".join(["[AB]"] * count), verbose=False
        )
        model.reset()
        result = model.create_completion(
            prompt=prompt,
            max_tokens=count,
            temperature=0,
            seed=42,
            grammar=grammar,
        )
        return result["choices"][0]["text"]

    for lang in LANGS:
        jobs = transfer.read(inputs / (lang + ".json"))
        cfg = settings(name, jobs)
        print(name, lang, len(jobs), cfg["queries_sha256"], flush=True)
        experiment(folder / lang, jobs, cfg, infer)
        raw = verify(contrast._read(folder / lang / "choices.json"), name, jobs)
        print("Completed", lang, digest(raw), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=WEIGHTS)
    p.add_argument("inputs", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    run(args.model, args.inputs, args.output)


if __name__ == "__main__":
    main()
