"""Freeze the observations for the bilingual two-round dispatch study."""

import argparse
from itertools import product
from pathlib import Path

from pactloop import contrast, dispatch
from pactloop.data import digest, require
from pactloop.pact_notes import prompt

from . import shift_model as model
from .duel import checksum, save

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "pact"
MODELS = ("qwen3b", "qwen27b")
SOURCES = (
    "docs/pact-plan.md",
    "examples/pact_inputs.py",
    "pactloop/pact_notes.py",
    "pactloop/dispatch.py",
    "examples/shift_model.py",
    "examples/ledger_model.py",
    "examples/split_reply.py",
)
ITEMS = dispatch.ITEMS
EDITS = tuple(product(ITEMS, ("no", "yes")))


def plan(lang):
    require(lang in model.LANGS, "Unknown language")
    histories = [((k, v),) for k, v in EDITS]
    for a, b in product(("no", "yes"), repeat=2):
        start = (("a", a), ("b", b))
        histories.append(start)
        histories.extend((*start, change) for change in EDITS)
    jobs = []
    for domain, role, layout, events in product(
        dispatch.DOMAINS, dispatch.SIDES, (0, 1), histories
    ):
        for target in ITEMS if len(events) > 1 else [events[0][0]]:
            key = (domain, role, layout, events, target)
            jobs.append(([prompt(domain, role, events, target, layout, lang), 1], key))
    require(len(jobs) == len({q[0] for q, _ in jobs}) == 528, "Prompt count changed")
    return sorted(jobs, key=lambda item: digest(item[0]))


def lock():
    record = {
        "protocol": "pactloop/pact-notes-1",
        "sources": {p: checksum(ROOT / p) for p in SOURCES},
        "languages": {},
    }
    for lang in model.LANGS:
        jobs = plan(lang)
        queries = [q for q, _ in jobs]
        record["languages"][lang] = {
            "mapping": digest(jobs),
            "settings": {m: model.settings(m, queries) for m in MODELS},
        }
    return record


def check():
    h = digest(lock())
    require(h == digest(contrast._read(RESULTS / "lock.json")), "Changed study inputs")
    return h


def votes(name, lang, base=RESULTS):
    jobs = plan(lang)
    bundle = contrast._read(base / name / lang / "choices.json")
    raw = model.verify(bundle, name, [q for q, _ in jobs])
    table = {}
    for (_, k), token in zip(jobs, raw, strict=True):
        value = model.decode(token, 1, k[2])[0]
        table[k] = {True: "yes", False: "no", None: "invalid"}[value]
    return table, bundle["sha256"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "prepare", "check"))
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.mode == "freeze":
        RESULTS.mkdir(parents=True, exist_ok=True)
        path = RESULTS / "lock.json"
        require(not path.exists(), "Lock already exists")
        save(path, lock())
    print("Pact inputs", check())
    if args.mode == "prepare":
        require(args.out is not None, "Specify --out")
        args.out.mkdir(parents=True, exist_ok=False)
        for lang in model.LANGS:
            save(args.out / (lang + ".json"), [q for q, _ in plan(lang)])


if __name__ == "__main__":
    main()
