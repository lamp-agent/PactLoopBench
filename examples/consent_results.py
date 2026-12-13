"""Replay paired votes, all ordered model pairs and the order of exact checks."""

import argparse
import json
from itertools import product
from pathlib import Path

from pactloop import consent, contrast, verification
from pactloop.data import digest, require

from . import consent_study as study

PACK = Path("data/consent")
RESULTS = Path("results/consent")


def stability(record):
    """How much does the contrast depend on common writing sessions?"""
    shared, private = (record[arm]["conflict_by_story"] for arm in consent.ARMS)
    differences = {}
    for block in consent.BLOCKS:
        idx = [i for i, sid in enumerate(consent.IDS) if sid.startswith(block)]
        x = sum(shared[i] for i in idx)
        y = sum(private[i] for i in idx)
        require(len(idx) == 8, "Unbalanced topics")
        differences[block] = {
            "shared": x,
            "private": y,
            "delta": y - x,
            "without": (sum(private) - sum(shared) - y + x) / 192,
        }
    deltas = [v["delta"] for v in differences.values()]
    extreme = sum(
        abs(sum(a * b for a, b in zip(flip, deltas, strict=True))) >= abs(sum(deltas))
        for flip in product((-1, 1), repeat=4)
    )
    return {"blocks": differences, "four_block_sign_flip_p": extreme / 16}


def _summarize(record):
    out = {}
    for arm in consent.ARMS:
        rec = record[arm]
        out[arm] = {k: v for k, v in rec.items() if type(v) is int}
        out[arm]["opposite_conflict_correct"] = rec["opposite_layouts"]["conflict_correct"]
        out[arm]["confusion"] = rec["confusion"]
    return out


def collect():
    h = study.check(PACK, RESULTS)
    raw = {k: {} for k in study.model.LANGS}
    scores = {}
    for model in study.MODELS:
        record = contrast._read(RESULTS / model / "scores.json")
        require(
            record["model"] == model and record["lock"] == h, "Wrong consent commitment"
        )
        scores[model] = record
    pairs, reads = {}, {}
    for lang in study.model.LANGS:
        jobs = study.plan(study.bank(PACK), lang)
        tapes = {}
        pairs[lang], reads[lang] = {}, {}
        for name in study.MODELS:
            bundle = contrast._read(RESULTS / name / lang / "choices.json")
            choices = study.model.verify(bundle, name, [q for q, _ in jobs])
            tapes[name] = study.decode(jobs, choices)
            raw[lang][name] = bundle["sha256"]
        for sender, recipient in product(study.MODELS, repeat=2):
            key = f"{sender}/{recipient}"
            joined = {
                k: tapes[sender if k[-1] == "owner" else recipient][k] for k in consent.KEYS
            }
            rec = consent.score(joined)
            pair = _summarize(rec)
            if sender == recipient:
                require(
                    digest(scores[sender]["languages"][lang])
                    == digest(dict(raw_sha256=raw[lang][sender], **rec)),
                    "Self-play differs from the frozen analysis",
                )
                pair["sensitivity"] = stability(rec)
            pairs[lang][key] = pair
            reads[lang][key] = verification.study(joined)
    primary = scores["qwen3b"]["languages"]["en"]["private_minus_shared"]
    require(
        scores["qwen3b"]["primary_supported"] is study.supported(primary),
        "Wrong primary decision",
    )
    return {
        name: {"lock": h, "records": raw, "languages": data}
        for name, data in (("pairs", pairs), ("verification", reads))
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    for name, data in collect().items():
        path = RESULTS / (name + ".json")
        if args.check or path.exists():
            require(digest(contrast._read(path)) == digest(data), f"Changed {name} results")
        else:
            with path.open("x", encoding="utf8", newline="\n") as stream:
                stream.write(json.dumps(data, indent=2) + "\n")
        print(name, digest(data))


if __name__ == "__main__":
    main()
