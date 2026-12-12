"""Commit or audit the material and candidate settings of the second transfer study."""

import argparse
from itertools import product
from pathlib import Path

from pactloop import contrast, format_scores, transfer
from pactloop.data import AXES, ROOT, digest, require
from pactloop.engine import payoffs, play
from pactloop.metrics import rate
from pactloop.policies import bargain

from . import split_reply as adapter
from .duel import checksum, save

ROOT_DIR = ROOT.parent
ENGINE = "0.3.37"
DEVICE = "vulkan"
SOURCES = (
    "examples/split_reply.py",
    "examples/qwen_agent.py",
    "examples/prospective.py",
    "pactloop/format_scores.py",
    "pactloop/engine.py",
    "pactloop/policies.py",
    "pactloop/diagnostics.py",
    "pactloop/data.py",
    "pactloop/metrics.py",
    "pactloop/transfer.py",
    "pactloop/probe.py",
    "docs/prospective.md",
)


def weights():
    return {
        name: contrast._read(ROOT_DIR / "results" / "interfaces" / name / "contrast.json")[
            "config"
        ]["weights_sha256"]
        for name in adapter.MODELS
    }


def audit(pack):
    report = {
        "protocol": adapter.PROTOCOL,
        "source_sha256": {p: checksum(ROOT_DIR / p) for p in SOURCES},
        "weights_sha256": weights(),
        "engine": ENGINE,
        "device": DEVICE,
        "primary": {"model": "qwen3b", "language": "en", "metric": "robust_timing"},
        "banks": {},
    }
    for lang in adapter.LANGS:
        cases, bank = transfer.dataset("external", lang, pack)
        prior = [transfer.dataset(split, lang) for split in ("dev", "transfer")]
        known = [case for cs, _ in prior for case in cs] + transfer.load()[0]
        known += transfer.read(ROOT / "authority_cases.json")
        require(len(cases) == 24 and len(bank) == 12, "Unexpected sample size")
        require(
            sum(bool(payoffs(c, "revised")) for c in cases) == 18,
            "Expected six necessary exits",
        )
        require(
            {c["id"] for c in known}.isdisjoint(c["id"] for c in cases)
            and {c["context"] for c in known}.isdisjoint(c["context"] for c in cases),
            "A public story was repeated",
        )
        known_texts = {m for _, words in prior for group in words for m in group.values()}
        require(
            known_texts.isdisjoint(m for group in bank for m in group.values()),
            "A message was repeated from the public pack",
        )
        report["banks"][lang] = {
            "stories_sha256": digest(cases),
            "wording_sha256": digest(bank),
            "inputs_sha256": digest([x[0] for x in adapter.plan(bank)]),
            "stories": len(cases),
            "families": len(bank),
        }
    return report


def review_order(pack, pass_number):
    items = []
    for lang in adapter.LANGS:
        _, bank = transfer.dataset("external", lang, pack)
        for group in bank:
            for msg in group.values():
                items.append([digest([pass_number, msg]), msg])
    items.sort()
    return [m for _, m in items]


def review(pack, passes):
    require(len(passes) == 2, "Two annotation passes required")
    mappings = []
    for i, codes in enumerate(passes, 1):
        texts = review_order(pack, i)
        require(
            isinstance(codes, list) and len(set(texts)) == len(texts) == len(codes),
            "One answer per message required",
        )
        mappings.append(dict(zip(texts, codes, strict=True)))
    result = {}
    for lang in adapter.LANGS:
        _, bank = transfer.dataset("external", lang, pack)
        paired = {text: [m[text] for m in mappings] for f in bank for text in f.values()}
        reports = format_scores.score(bank, paired)
        result[lang] = {
            "valid_full_agreement": reports["stable"],
            "against_labels": reports["layouts"],
            "uncertain": [rate("?" in pair[i] for pair in paired.values()) for i in (0, 1)],
            "agreement_by_axis": {
                name: rate(a[i] == b[i] != "?" for a, b in paired.values())
                for i, name in enumerate(AXES)
            },
        }
    return result


def as_reply(code):
    if "?" in code:
        return {"kind": "invalid"}
    reply = {"kind": "reply"}
    for (key, options), letter in zip(AXES.items(), code, strict=True):
        reply[key] = next(v for v in options if v[0].upper() == letter)
    return reply


def scaffold(cases, bank, outputs, layout):
    """One choice per message, reused by the opening seat under a frozen planner."""

    def actor(view):
        if view["phase"] == "reply":
            return as_reply(outputs[view["message"]][layout])
        return bargain(view)

    stages = []
    for i, case in enumerate(cases):
        variants = [
            (tuple(key.split(".")), message)
            for key, message in sorted(bank[i % len(bank)].items())
        ]
        for opener in (0, 1):
            g = play(case, None, opener, [actor, actor], variants=variants)
            stages.append(g)
    # No proposal depends on any contact choice in this particular planner.
    for game in stages:
        require(
            len({digest(b["revised"]) for b in game["branches"]}) == 1,
            "Planner started conditioning on the reply",
        )
    revised = [g["branches"][0]["revised"] for g in stages]
    return {
        "initial_resolved": rate(g["initial"]["resolved"] for g in stages),
        "revised_resolved": rate(r["resolved"] for r in revised),
        "revised_deals": rate(r["reason"] == "deal" for r in revised if r["feasible"]),
        "revised_exits": rate(r["reason"] == "walk" for r in revised if not r["feasible"]),
        "complete": rate(
            g["initial"]["resolved"]
            and b["revised"]["resolved"]
            and all(b["matches"].values())
            for g in stages
            for b in g["branches"]
        ),
        "games_sha256": digest(stages),
    }


def score(pack, choices, locked):
    require(digest(audit(pack)) == digest(locked), "Frozen inputs or sources changed")
    table = {"commitment_sha256": digest(locked), "runs": {}}
    for model, lang in product(adapter.MODELS, adapter.LANGS):
        cases, bank = transfer.dataset("external", lang, pack)
        bundle = contrast._read(choices / model / lang / "choices.json")
        joint, factor = adapter.decode(
            bank, bundle, locked["weights_sha256"][model], ENGINE, DEVICE
        )
        result = format_scores.compare(bank, joint, factor)
        result["tape_sha256"] = bundle["sha256"]
        result["scaffold"] = {
            arm: [scaffold(cases, bank, answers, layout) for layout in (0, 1)]
            for arm, answers in (("joint", joint), ("factor", factor))
        }
        table["runs"][model + "-" + lang] = result
    return table


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    for name in ("commit", "check", "blind", "score", "review"):
        p = sub.add_parser(name)
        p.add_argument("pack", type=Path)
        if name == "blind":
            p.add_argument("pass_number", type=int, choices=(1, 2))
            p.add_argument("sheet", type=Path)
        else:
            p.add_argument("lock", type=Path)
        if name == "score":
            p.add_argument("choices", type=Path)
            p.add_argument("output", type=Path)
        if name == "review":
            p.add_argument("annotations", type=Path)
    a = cli.parse_args()
    if a.mode == "blind":
        require(not a.sheet.exists(), "Keep earlier sheets")
        save(a.sheet, review_order(a.pack, a.pass_number))
    elif a.mode == "commit":
        require(not a.lock.exists(), "Do not replace a commitment")
        report = audit(a.pack)
        save(a.lock, report)
        print("Commitment", digest(report))
    else:
        locked = contrast._read(a.lock)
        require(digest(audit(a.pack)) == digest(locked), "Commitment mismatch")
        print("Verified", digest(locked))
        if a.mode == "review":
            print(review(a.pack, transfer.read(a.annotations)))
        if a.mode == "score":
            result = score(a.pack, a.choices, locked)
            if a.output.is_file():
                require(digest(contrast._read(a.output)) == digest(result), "Stale results")
            else:
                save(a.output, result)
            print("Verified results", digest(result))


if __name__ == "__main__":
    main()
