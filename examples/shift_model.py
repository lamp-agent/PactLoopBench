"""Run the two additional checkpoints in the scoped visit study."""

import argparse
import os
from pathlib import Path

from pactloop import transfer
from pactloop.data import digest, require

from . import ledger_model as base
from .duel import checksum
from .ledger_model import LANGS as LANGS
from .ledger_model import decode as decode
from .ledger_model import render as render
from .split_reply import experiment

EXTRA = {
    "smol17": "decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33",
    "qwen27b": "f5f1dd8920d417aac2718b0bda3403da274301efdd6760b4f0f4b864ff2ad57d",
}
WEIGHTS = {**base.WEIGHTS, **EXTRA}


def prompts(name, queries):
    suffix = "<think>\n\n</think>\n\n" if name == "qwen27b" else ""
    require(
        all(n == 1 and p.endswith("<|im_start|>assistant\n") for p, n in queries),
        "Expected single decisions",
    )
    return [[p + suffix, n] for p, n in queries]


def settings(name, queries):
    if name in base.WEIGHTS:
        return base.settings(name, queries)
    sent = prompts(name, queries)
    return dict(
        base.settings("qwen3b", queries),
        protocol="pactloop/shift-extra-1",
        weights_sha256=EXTRA[name],
        n_batch=128,
        n_ubatch=64,
        rendered_sha256=digest(sent),
        runner_sha256=checksum(Path(__file__)),
        template="chatml-empty-think" if name == "qwen27b" else "chatml",
    )


def verify(bundle, name, queries):
    if name in base.WEIGHTS:
        return base.verify(bundle, name, queries)
    raw = bundle["raw"]
    cfg = settings(name, queries)
    require(
        set(bundle) == {"settings", "raw", "sha256"}
        and isinstance(raw, list)
        and len(raw) == len(queries)
        and all(type(x) is str for x in raw)
        and digest(bundle["settings"]) == digest(cfg)
        and digest([cfg, raw]) == bundle["sha256"],
        "Altered shift tape or prompts",
    )
    return raw


def run(name, inputs, folder):
    import llama_cpp as ll

    path = Path(os.environ["PACTLOOP_GGUF"])
    lib = Path(ll.__file__).parent / "lib"
    require(
        ll.__version__ == base.ENGINE
        and ll.llama_supports_gpu_offload()
        and all(checksum(lib / f) == h for f, h in base.BUILD.items())
        and checksum(path) == EXTRA[name],
        "Unexpected weights or Vulkan build",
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

    def infer(prompt, width):
        require(width == 1, "Expected a single token")
        grammar = ll.LlamaGrammar.from_string("root ::= [AB]", verbose=False)
        model.reset()
        result = model.create_completion(
            prompt=prompt, max_tokens=1, temperature=0, seed=42, grammar=grammar
        )
        return result["choices"][0]["text"]

    for lang in LANGS:
        queries = transfer.read(inputs / (lang + ".json"))
        cfg = settings(name, queries)
        print(name, lang, cfg["rendered_sha256"], flush=True)
        bundle = experiment(folder / lang, prompts(name, queries), cfg, infer)
        verify(bundle, name, queries)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", choices=EXTRA)
    p.add_argument("inputs", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    run(args.name, args.inputs, args.out)
