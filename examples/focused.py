"""Exploratory prompt change on exactly the same indexed scope updates."""

import argparse
from pathlib import Path

from pactloop import contrast, ledger, ledger_scores
from pactloop.data import digest, require
from pactloop.metrics import rate

from . import ledger_model as model
from . import ledger_study as study
from .duel import save

GENERIC = (
    "Read this update. Does the owner authorize confirming now, or, for a "
    "contact update, does the partner request contact now?"
)
QUESTIONS = {
    "confirm": (
        "Read this owner's latest instruction. May you confirm this arrangement "
        "on their behalf now? A withdrawn authorization means no."
    ),
    "contact": (
        "Read this partner's latest instruction. Should you contact them right "
        "now? A request to wait until they return means no."
    ),
}


def plan(blocks):
    jobs = []
    for (prompt, width), meta in study.plan(blocks):
        if width != 1:
            continue
        channel = next(ch for ch, m in study.MEANINGS.items() if meta[-1] in m.values())
        require(prompt.count(GENERIC) == 1, "Unrecognized intake question")
        jobs.append(([prompt.replace(GENERIC, QUESTIONS[channel]), width], meta))
    jobs.sort(key=lambda j: digest(j[0]))
    require(len(jobs) == 96 and len({digest(q) for q, _ in jobs}) == 96, "Missing question")
    return jobs


def _parse(blocks, jobs, bundle, name):
    raw = model.verify(bundle, name, [q for q, _ in jobs])
    parsed = [{}, {}]
    for ((_, width), meta), answer in zip(jobs, raw, strict=True):
        if width != 1:
            continue
        _, layout, f, field = meta
        parsed[layout][blocks[f][field]] = model.decode(answer, 1, layout)[0]
    tapes = []
    for notes in parsed:
        tapes.append(
            [
                study.indexed(
                    study.stream(ep, blocks), [ep["target"], ep["neighbor"]], notes
                )
                for ep in ledger.episodes()
            ]
        )
    return tapes, parsed


def _semantic(blocks, original, new):
    out = {}
    for channel, mapping in study.MEANINGS.items():
        items = [(b[field], truth) for b in blocks for truth, field in mapping.items()]

        def correct(records, items=items):
            return {text for text, y in items if all(d[text] is y for d in records)}

        a, b = correct(original), correct(new)
        out[channel] = {
            "n": len(items),
            "before": len(a),
            "after": len(b),
            "gained": len(b - a),
            "lost": len(a - b),
            "by_layout": [rate(d[text] is y for text, y in items) for d in new],
        }
    return out


def check(pack, lock):
    require(
        digest(study.lock(pack))
        == digest(contrast._read(lock))
        == "f2974c3825ae30022046567292e29a7f7b817a76caff890425254ff3f1a2fa8c",
        "Wrong original commitment",
    )


def run(pack, results, name):
    check(pack, results / "ledger-lock.json")
    report = {"model": name, "questions": QUESTIONS, "languages": {}}
    for lang in model.LANGS:
        blocks = study.bank(pack, lang)
        first = contrast._read(results / "ledger" / name / lang / "choices.json")
        other = contrast._read(results / "focused" / name / lang / "choices.json")
        a, x = _parse(blocks, study.plan(blocks), first, name)
        b, y = _parse(blocks, plan(blocks), other, name)
        comp = ledger_scores.compare(a, b)
        report["languages"][lang] = {
            "input_tapes": [first["sha256"], other["sha256"]],
            "semantic": _semantic(blocks, x, y),
            "generic": comp["log"],
            "focused": comp["indexed"],
            "focused_minus_generic": comp["indexed_minus_log"],
        }
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    for mode in ("prepare", "score"):
        q = sub.add_parser(mode)
        q.add_argument("pack", type=Path)
        q.add_argument("results", type=Path)
        if mode == "score":
            q.add_argument("model", choices=model.WEIGHTS)
        else:
            q.add_argument("folder", type=Path)
    a = p.parse_args()
    if a.mode == "prepare":
        check(a.pack, a.results / "ledger-lock.json")
        a.folder.mkdir(parents=True, exist_ok=True)
        require(not any(a.folder.iterdir()), "Choose an empty folder")
        for lang in model.LANGS:
            save(a.folder / f"{lang}.json", [q for q, _ in plan(study.bank(a.pack, lang))])
    else:
        report = run(a.pack, a.results, a.model)
        path = a.results / "focused" / a.model / "scores.json"
        if path.exists():
            require(
                digest(contrast._read(path)) == digest(report), "Changed focused results"
            )
        else:
            save(path, report)
        print("Verified focused study", digest(report))


if __name__ == "__main__":
    main()
