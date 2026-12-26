"""Replay real local model decisions through the two-stage dispatch service."""

import argparse
from itertools import product
from pathlib import Path

from pactloop import contrast, pact_cli
from pactloop.data import digest, require
from pactloop.dispatch import ITEMS
from pactloop.pact import cases, play
from pactloop.pact_notes import note
from pactloop.pact_score import summarize

from . import pact_inputs as inputs
from .duel import save

METHODS = ("history", "carry", "outcome", "ledger")
REPORT = inputs.RESULTS / "models.json"


def policy(tape, method, layout, lang):
    """Index model replies by the exact visible note, never by a hidden decision."""
    require(method in METHODS, "Unknown pipeline")
    cache = {}
    for (domain, seat, order, events, target), answer in tape.items():
        if order != layout:
            continue
        text = tuple((i, note(domain, seat, i, v, lang)) for i, v in events)
        cache[domain, seat, text, target] = answer

    def respond(view):
        events = tuple((e["item"], e["text"]) for e in view["events"])

        def lookup(notes, item):
            return cache[view["domain"], view["seat"], tuple(notes), item]

        if view["phase"] == "prepare":
            original = (
                {i: lookup([(i, t)], i) for i, t in events}
                if method == "ledger"
                else {i: lookup(events, i) for i in ITEMS}
            )
            memory = original
            if method == "history":
                memory = [list(e) for e in events]
            elif method == "outcome":
                memory = None
            return {"votes": original, "memory": memory}

        if method == "history":
            history = tuple(tuple(e) for e in view["memory"]) + events
            return {"votes": {i: lookup(history, i) for i in ITEMS}}
        latest = (
            {i: "yes" if i in view["queue"] else "no" for i in ITEMS}
            if method == "outcome"
            else view["memory"].copy()
        )
        for i, t in events:
            latest[i] = lookup([(i, t)], i)
        return {"votes": latest}

    return respond


def evaluate(tape, lang, method):
    paths = []
    for layout in (0, 1):
        agent = policy(tape, method, layout, lang)
        for domain, initial, update in cases():
            row = play(
                domain,
                initial,
                update,
                agent,
                agent,
                budget=0,
                language=lang,
                text_only=True,
            )
            paths.append(dict(row, layout=layout))
    return summarize(paths)


def collect():
    outputs = {"lock": inputs.check(), "records": {}, "models": {}}
    for name in inputs.MODELS:
        records = {}
        runs = {}
        for lang in inputs.model.LANGS:
            tape, records[lang] = inputs.votes(name, lang)
            runs[lang] = {m: evaluate(tape, lang, m) for m in METHODS}
        outputs["records"][name] = records
        outputs["models"][name] = runs
    return outputs


def rows(data):
    for name, lang, method in product(inputs.MODELS, inputs.model.LANGS, METHODS):
        m = data["models"][name][lang][method]["all"]
        yield (
            "| "
            + " | ".join(
                str(v)
                for v in [
                    name,
                    lang,
                    method,
                    m["initial_correct"],
                    m["final_correct"],
                    m["complete"],
                    m["unauthorized"],
                    m["missed"],
                    m["collateral"],
                    m["paired_pass"],
                ]
            )
            + " |"
        )


def trace(name, lang, method, layout):
    inputs.check()
    require(layout in (0, 1) and name in inputs.MODELS, "Unknown run")
    tape, _ = inputs.votes(name, lang)
    agent = policy(tape, method, layout, lang)
    record = pact_cli.run(agent, agent, budget=0, language=lang, text_only=True)
    record["agents"] = [f"{name}:{lang}:{method}:{layout}"] * 2
    summary = pact_cli.verify(record)
    expected = contrast._read(REPORT)["models"][name][lang][method]["layouts"][str(layout)]
    require(
        digest(summary["all"]) == digest(expected), "Trace differs from published scores"
    )
    return record


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--trace", type=Path, help="Save a replayable run, use a fresh path")
    cli.add_argument("--model", choices=inputs.MODELS)
    cli.add_argument("--language", choices=inputs.model.LANGS)
    cli.add_argument("--method", choices=METHODS)
    cli.add_argument("--layout", type=int, choices=(0, 1))
    args = cli.parse_args()
    options = (args.model, args.language, args.method, args.layout)
    if args.trace is not None:
        if args.check or None in options:
            cli.error("Use --trace with --model, --language, --method and --layout")
        record = trace(*options)
        pact_cli.save(args.trace, record)
        pact_cli.line(args.method, record["summary"]["all"])
        return
    if any(v is not None for v in options):
        cli.error("Specify --trace with run options")
    data = collect()
    if args.check or REPORT.exists():
        require(digest(contrast._read(REPORT)) == digest(data), "Changed model metrics")
    else:
        save(REPORT, data)
    table = "\n".join(rows(data))
    if args.check:
        report = REPORT.parent.parent / "pact.md"
        require(report.read_text(encoding="utf8").count(table) == 1, "Changed model table")
    print(digest(data))
    print(table)


if __name__ == "__main__":
    main()
