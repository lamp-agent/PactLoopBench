"""Change only the private note on the isolated Ledger questions."""

import argparse
from itertools import product
from pathlib import Path

from pactloop import contrast
from pactloop.data import digest, require
from pactloop.dispatch import DOMAINS, ITEMS, SIDES
from pactloop.pact_notes import note, prompt

from . import pact_inputs as source
from .duel import checksum, save

VOICES = ("voice_a", "voice_b", "voice_c")
LANGS = ("en", "zh")
FOLDER = source.RESULTS / "reword"
PACK = source.ROOT / "data" / "pact"


def bank():
    mapping = {}
    for voice in VOICES:
        records = contrast._read(PACK / (voice + ".json"))
        require(records.keys() == set(DOMAINS), "Missing service")
        for domain, item, seat in product(DOMAINS, ITEMS, SIDES):
            require(
                records[domain].keys() == set(ITEMS)
                and records[domain][item].keys() == set(SIDES),
                "Missing seat or item",
            )
            pair = records[domain][item][seat]
            require(type(pair) is list and len(pair) == 2, "Need two decisions")
            for value, row in zip(("no", "yes"), pair, strict=True):
                require(type(row) is list and len(row) == 2, "Missing translation")
                for lang, text in zip(LANGS, row, strict=True):
                    require(
                        type(text) is str
                        and text.strip() == text
                        and len(text.splitlines()) == 1
                        and 4 <= len(text) <= 240
                        and "<|" not in text,
                        "Bad private note",
                    )
                    require(
                        text != note(domain, seat, item, value, lang), "Repeated base note"
                    )
                    mapping[voice, lang, domain, item, seat, value] = text
    require(len(set(mapping.values())) == 144, "Duplicate statement")
    return mapping


def plan(lang):
    banked = bank()
    jobs = []
    for voice, domain, seat, layout, (item, value) in product(
        VOICES, DOMAINS, SIDES, (0, 1), source.EDITS
    ):
        events = ((item, value),)
        question = prompt(domain, seat, events, item, layout, lang)
        old = note(domain, seat, item, value, lang)
        require(question.count(old) == 1, "Ambiguous substitution")
        new = banked[voice, lang, domain, item, seat, value]
        jobs.append(
            ([question.replace(old, new), 1], (voice, domain, seat, layout, events, item))
        )
    require(len({q[0] for q, _ in jobs}) == 144, "Duplicate observations")
    return sorted(jobs, key=lambda x: digest(x[0]))


def lock():
    scope = (
        "docs/pact-transfer-plan.md",
        "examples/pact_agent.py",
        "examples/pact_variants.py",
        "examples/pact_models.py",
        "pactloop/pact.py",
        "pactloop/pact_score.py",
    )
    data = {
        "base": source.check(),
        "sources": {p: checksum(source.ROOT / p) for p in scope},
        "notes": {v: checksum(PACK / (v + ".json")) for v in VOICES},
        "languages": {},
    }
    for lang in LANGS:
        jobs = plan(lang)
        data["languages"][lang] = {
            "mapping": digest(jobs),
            "settings": {
                n: source.model.settings(n, [q for q, _ in jobs]) for n in source.MODELS
            },
        }
    return data


def check():
    h = digest(lock())
    require(h == digest(contrast._read(FOLDER / "lock.json")), "Changed transfer inputs")
    return h


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "prepare", "check"))
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.mode == "freeze":
        FOLDER.mkdir(exist_ok=True)
        require(not (FOLDER / "lock.json").exists(), "Existing lock")
        save(FOLDER / "lock.json", lock())
    print(check())
    if args.mode == "prepare":
        require(args.out is not None, "Supply output directory")
        args.out.mkdir(parents=True, exist_ok=False)
        for lang in LANGS:
            save(args.out / (lang + ".json"), [q for q, _ in plan(lang)])


if __name__ == "__main__":
    main()
