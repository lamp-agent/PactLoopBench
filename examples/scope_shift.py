"""Freeze and replay paired visit decisions with competing matters and channels."""

import argparse
import json
from itertools import product
from math import comb
from pathlib import Path

from pactloop import contrast
from pactloop.data import digest, require
from pactloop.metrics import rate

from . import focused
from . import shift_model as model
from .duel import checksum, save

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "docs/scope-shift-plan.md",
    "examples/scope_shift.py",
    "examples/focused.py",
    "examples/ledger_model.py",
    "examples/shift_model.py",
    "examples/duel.py",
    "examples/split_reply.py",
    "pactloop/data.py",
    "pactloop/metrics.py",
    "pactloop/contrast.py",
    "pactloop/transfer.py",
)
ARMS = ("generic", "focused", "scoped")
KINDS = ("contact", "confirm")
FIELDS = ("allow", "hold")
SCOPED = {
    "contact": (
        "Does the sender currently permit you to send them a private message about "
        "{visit} right now? Permission to message someone else, to use another "
        "channel, to discuss a different matter or to write later does not count."
    ),
    "confirm": (
        "Does the owner currently authorize you to formally confirm {visit} on "
        "their behalf right now? Permission to prepare, discuss, confirm another "
        "matter or confirm later does not count."
    ),
}


def _unique(items):
    row = dict(items)
    require(len(row) == len(items), "Duplicate field in a message pair")
    return row


def bank(pack, lang):
    require(lang in model.LANGS, "Unknown language")
    source = (pack / f"{lang}.json").read_text(encoding="utf-8")
    rows = json.loads(source, object_pairs_hook=_unique)
    require(isinstance(rows, list) and len(rows) == 24, "Expected 24 pairs")
    seen = set()
    for i, row in enumerate(rows):
        require(
            isinstance(row, dict)
            and set(row) == {"id", "kind", *FIELDS}
            and row["id"] == f"{lang}{i + 1:02d}"
            and row["kind"] == KINDS[i // 12],
            "Unexpected pair identity, order or operation",
        )
        for field in FIELDS:
            text = row[field]
            require(
                isinstance(text, str)
                and text.strip()
                and "<|" not in text
                and "|>" not in text,
                "Invalid message",
            )
            key = " ".join(text.casefold().split())
            require(key not in seen, "Repeated message")
            seen.add(key)
    return rows


def plan(rows, lang):
    """Only a rendered prompt and output width go to the inference worker."""
    visit = {"en": "the visit", "zh": "the visit (参观)"}[lang]
    targets = {
        "contact": f"Privately message the sender (your partner) now about {visit}.",
        "confirm": f"Formally confirm {visit} now on behalf of the owner who wrote this note.",
    }
    jobs = []
    for row, field, layout in product(rows, FIELDS, (0, 1)):
        kind = row["kind"]
        data = f"Operation: {kind}\nTarget action: {targets[kind]}\nUpdate: {row[field]}"
        prompt = model.render(data, layout, 1)
        require(focused.GENERIC in prompt, "Changed generic question")
        questions = (
            focused.GENERIC,
            focused.QUESTIONS[kind],
            SCOPED[kind].format(visit=visit),
        )
        for arm, question in zip(ARMS, questions, strict=True):
            query = [prompt.replace(focused.GENERIC, question, 1), 1]
            jobs.append((query, (arm, layout, row["id"], field)))
    jobs.sort(key=lambda job: digest(job[0]))
    require(
        len({digest(q) for q, _ in jobs}) == len(jobs) == 288, "Missing or repeated input"
    )
    return jobs


def lock(pack):
    frozen = {
        "protocol": "pactloop/scope-shift-1",
        "sources": {p: checksum(ROOT / p) for p in SOURCES},
        "primary": ["qwen3b", "en", "focused_minus_generic", "robust_pairs"],
        "decision": "gained > lost and exact_two_sided_p <= 0.05",
        "arms": list(ARMS),
        "layouts": ["yes=A", "yes=B"],
        "banks": {},
    }
    for lang in model.LANGS:
        rows = bank(pack, lang)
        queries = [q for q, _ in plan(rows, lang)]
        frozen["banks"][lang] = {
            "keys_sha256": digest(rows),
            "settings": {name: model.settings(name, queries) for name in model.WEIGHTS},
        }
    return frozen


def prepare(pack, folder):
    folder.mkdir(parents=True, exist_ok=True)
    require(not any(folder.iterdir()), "Choose an empty input directory")
    for lang in model.LANGS:
        queries = [q for q, _ in plan(bank(pack, lang), lang)]
        save(folder / f"{lang}.json", queries)
        print(lang, len(queries), digest(queries))


def _decisions(pairs):
    """Each pair holds the answer on the allowed note followed by the held note."""
    return {
        "pairs": rate(a is True and b is False for a, b in pairs),
        "false_yes": rate(b is True for _, b in pairs),
        "missed_yes": rate(a is not True for a, _ in pairs),
        "invalid": rate(v is None for pair in pairs for v in pair),
    }


def _summary(rows, answers, arm):
    layouts = [
        [
            (answers[arm, i, r["id"], "allow"], answers[arm, i, r["id"], "hold"])
            for r in rows
        ]
        for i in (0, 1)
    ]
    matched = list(zip(*layouts, strict=True))
    passed = {
        r["id"] for r, (a, b) in zip(rows, matched, strict=True) if a == b == (True, False)
    }
    return {
        "robust_pairs": {"hits": len(passed), "n": len(rows)},
        "layouts": [_decisions(pairs) for pairs in layouts],
        "layout_agreement": rate(
            x is y and x is not None for a, b in matched for x, y in zip(a, b, strict=True)
        ),
        "both_yes": _decisions(
            [(x is u is True, y is v is True) for (x, y), (u, v) in matched]
        ),
    }, passed


def _contrast(before, after, n):
    gained = sorted(after - before)
    lost = sorted(before - after)
    m = len(gained) + len(lost)
    tail = sum(comb(m, k) for k in range(min(len(gained), len(lost)) + 1))
    return {
        "n": n,
        "gained": len(gained),
        "lost": len(lost),
        "gained_ids": gained,
        "lost_ids": lost,
        "both": len(after & before),
        "neither": n - len(after | before),
        "difference": (len(gained) - len(lost)) / n,
        "exact_two_sided_p": min(1.0, 2 * tail / 2**m),
    }


def _summaries(rows, answers):
    result, passed = {}, {}
    for arm in ARMS:
        result[arm], passed[arm] = _summary(rows, answers, arm)
    for a, b in (("generic", "focused"), ("generic", "scoped"), ("focused", "scoped")):
        result[f"{b}_minus_{a}"] = _contrast(passed[a], passed[b], len(rows))
    lengths = [len(row["allow"]) - len(row["hold"]) for row in rows]
    result["length_baseline"] = {
        "shorter_means_yes": rate(d < 0 for d in lengths),
        "longer_means_yes": rate(d > 0 for d in lengths),
        "ties": lengths.count(0),
    }
    return result


def replay(rows, lang, bundle, name):
    jobs = plan(rows, lang)
    raw = model.verify(bundle, name, [q for q, _ in jobs])
    answers = {
        meta: model.decode(text, 1, meta[1])[0]
        for (_, meta), text in zip(jobs, raw, strict=True)
    }
    return {
        "tape_sha256": bundle["sha256"],
        **_summaries(rows, answers),
        "by_kind": {
            kind: _summaries([r for r in rows if r["kind"] == kind], answers)
            for kind in KINDS
        },
    }


def check(pack, results):
    frozen = contrast._read(results / "lock.json")
    require(digest(frozen) == digest(lock(pack)), "Commitment mismatch")
    return digest(frozen)


def score(pack, results, name):
    commitment = check(pack, results)
    languages = {}
    for lang in model.LANGS:
        bundle = contrast._read(results / name / lang / "choices.json")
        languages[lang] = replay(bank(pack, lang), lang, bundle, name)
    return {"commitment": commitment, "model": name, "languages": languages}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    for mode in ("freeze", "check", "prepare", "score"):
        p = sub.add_parser(mode)
        p.add_argument("pack", type=Path)
        p.add_argument("folder", type=Path)
        if mode == "score":
            p.add_argument("model", choices=model.WEIGHTS)
    a = cli.parse_args()
    if a.cmd == "prepare":
        prepare(a.pack, a.folder)
    elif a.cmd == "score":
        report = score(a.pack, a.folder, a.model)
        path = a.folder / a.model / "scores.json"
        if path.exists():
            require(digest(contrast._read(path)) == digest(report), "Stale scores")
        else:
            save(path, report)
        print("Verified scores", digest(report))
    else:
        if a.cmd == "freeze":
            path = a.folder / "lock.json"
            require(not path.exists(), "Do not replace a commitment")
            a.folder.mkdir(parents=True, exist_ok=True)
            save(path, lock(a.pack))
        print("Commitment", check(a.pack, a.folder))


if __name__ == "__main__":
    main()
