"""Delete superseded and irrelevant lines while keeping the four-action prompt fixed."""

import argparse
from pathlib import Path

from pactloop import contrast, ledger, ledger_scores
from pactloop.data import digest, require

from . import focused
from . import ledger_model as model
from . import ledger_study as study
from .duel import save


def filter_log(data):
    """Read the displayed envelopes only, without any access to the latent edits."""
    header, *events, sep, first, second = data.splitlines()
    require(
        sep == "Queries:" and first != second and len(events) == 12,
        "Missing query or update",
    )
    latest = {}
    for i, line in enumerate(events):
        address, operation, _ = line.split(" | ")
        if address in (first, second):
            latest[address, operation] = i
    require(len(latest) == 4, "Expected exactly four current records")
    return "\n".join(
        [header, *(events[i] for i in sorted(latest.values())), sep, first, second]
    )


def plan(blocks):
    jobs = []
    for i, ep in enumerate(ledger.episodes()):
        text = filter_log(study.history(ep, blocks[ep["family"]]))
        for layout in (0, 1):
            jobs.append(([model.render(text, layout, 4), 4], ("log", layout, i)))
    jobs.sort(key=lambda j: digest(j[0]))
    require(
        len({digest(q) for q, _ in jobs}) == len(jobs) == 576, "Missing or duplicate query"
    )
    return jobs


def answers(jobs, bundle, name):
    raw = model.verify(bundle, name, [q for q, _ in jobs])
    lookup = {
        meta: model.decode(text, 4, meta[1])
        for ((_, width), meta), text in zip(jobs, raw, strict=True)
        if width == 4
    }
    return [
        [lookup["log", layout, i] for i in range(len(ledger.episodes()))]
        for layout in (0, 1)
    ]


def run(pack, results, name):
    focused.check(pack, results / "ledger-lock.json")
    report = {"model": name, "languages": {}}
    for lang in model.LANGS:
        blocks = study.bank(pack, lang)
        old = contrast._read(results / "ledger" / name / lang / "choices.json")
        new = contrast._read(results / "filtered" / name / lang / "choices.json")
        comp = ledger_scores.compare(
            answers(study.plan(blocks), old, name), answers(plan(blocks), new, name)
        )
        report["languages"][lang] = {
            "input_tapes": [old["sha256"], new["sha256"]],
            "log": comp["log"],
            "filtered": comp["indexed"],
            "filtered_minus_log": comp["indexed_minus_log"],
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("prepare", "score"):
        opt = sub.add_parser(mode)
        opt.add_argument("pack", type=Path)
        opt.add_argument("results", type=Path)
        if mode == "score":
            opt.add_argument("model", choices=model.WEIGHTS)
        else:
            opt.add_argument("folder", type=Path)
    a = parser.parse_args()
    if a.mode == "prepare":
        focused.check(a.pack, a.results / "ledger-lock.json")
        a.folder.mkdir(parents=True, exist_ok=True)
        require(not any(a.folder.iterdir()), "Use a new folder")
        for lang in model.LANGS:
            save(a.folder / f"{lang}.json", [q for q, _ in plan(study.bank(a.pack, lang))])
    else:
        report = run(a.pack, a.results, a.model)
        path = a.results / "filtered" / a.model / "scores.json"
        if path.exists():
            require(
                digest(contrast._read(path)) == digest(report), "Changed filtered scores"
            )
        else:
            save(path, report)
        print("Verified reduced logs", digest(report))


if __name__ == "__main__":
    main()
