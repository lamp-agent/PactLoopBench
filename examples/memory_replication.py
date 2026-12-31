"""Freeze the two public question packets as a single bilingual local run."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import robustness as study
from pactloop.data import digest, require

from . import shift_model as model
from .duel import checksum

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "results" / "memory"
LOCK = DEST / "lock.json"
WEIGHTS = ("smol17", "qwen3b", "qwen27b")


def packets(folder):
    data = {}
    for label, options in (
        ("original", {"demo": True}),
        ("rewritten", {"public": ROOT / "data/pact"}),
    ):
        study.prepare(folder / label, **options)
        data[label] = study.study(folder / label)
    return data


def mapping(data, lang):
    ids = []
    for label, (_, questions, jobs) in data.items():
        for q in questions["questions"]:
            if jobs[q["id"]][0][1] == lang:
                require(q["seed"] == 42, "Unexpected seed")
                ids.append((q["id"], label, q["prompt"]))
    require(len(ids) == 576, "Changed schedule")
    return sorted(ids)


def inputs(data, lang):
    return [[prompt, 1] for _, _, prompt in mapping(data, lang)]


def build(data):
    sources = [
        "docs/memory-replication-plan.md",
        "examples/memory_replication.py",
        "examples/ledger_model.py",
        "examples/shift_model.py",
        "examples/split_reply.py",
        "pactloop/pact.py",
        "pactloop/pact_score.py",
        "pactloop/pact_notes.py",
        "pactloop/dispatch.py",
    ]
    return {
        "protocol": "pactloop/memory-replication-1",
        "sources": {p: checksum(ROOT / p) for p in sources},
        "packets": {label: v[0] for label, v in data.items()},
        "runs": {
            lang: {name: model.settings(name, inputs(data, lang)) for name in WEIGHTS}
            for lang in model.LANGS
        },
    }


def check(data):
    h = digest(build(data))
    require(digest(study.load(LOCK)) == h, "Changed memory replication inputs")
    return h


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check", "freeze", "prepare"))
    parser.add_argument("--out", type=Path)
    a = parser.parse_args()
    with TemporaryDirectory() as tmp:
        data = packets(Path(tmp))
        if a.mode == "freeze":
            require(not LOCK.exists(), "Existing lock")
            study.save(LOCK, build(data))
        print(check(data))
        if a.mode == "prepare":
            require(a.out is not None, "Expected --out")
            a.out.mkdir(parents=True, exist_ok=False)
            for lang in model.LANGS:
                study.save(a.out / f"{lang}.json", inputs(data, lang))


if __name__ == "__main__":
    main()
