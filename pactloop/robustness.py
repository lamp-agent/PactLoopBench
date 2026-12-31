"""Blind wording checks with matched authorization replay and writer-level comparisons."""

import argparse
import json
import re
from pathlib import Path

from .data import digest, require
from .dispatch import DOMAINS
from .robustness_bank import (
    LANGS,
    VERSION,
    load,
    prepare,
    save,
    study,
    validate_questions,
)
from .robustness_stats import evaluate

__all__ = ["answer_packet", "prepare", "save", "score", "verify"]


def answer_packet(questions, reader, letters):
    """Bind ordered letters (A/B or None for invalid) to a particular packet."""
    validate_questions(questions)
    rows = [
        {"id": q["id"], "letter": letter}
        for q, letter in zip(questions["questions"], letters, strict=True)
    ]
    data = {
        "protocol": VERSION + "/answers",
        "reader": reader,
        "packet_sha256": questions["sha256"],
        "answers": rows,
    }
    _answers(questions, data)
    return data


def _answers(questions, data):
    require(
        type(data) is dict
        and data.keys() == {"protocol", "reader", "packet_sha256", "answers"}
        and data["protocol"] == VERSION + "/answers"
        and type(data["reader"]) is str
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", data["reader"])
        and data["packet_sha256"] == questions["sha256"]
        and type(data["answers"]) is list,
        "Wrong packet, reader label or answer schema",
    )
    answers = {}
    for row in data["answers"]:
        require(
            type(row) is dict
            and row.keys() == {"id", "letter"}
            and type(row["id"]) is str
            and row["id"] not in answers
            and row["letter"] in ("A", "B", None),
            "Expected distinct IDs with A, B or null",
        )
        answers[row["id"]] = row["letter"]
    require(
        answers.keys() == {q["id"] for q in questions["questions"]},
        "Missing or unexpected answer IDs",
    )
    return answers


def score(folder, responses, baseline=None, *, expect_key=None):
    """Replay without calling the model, optionally comparing a second reader."""
    manifest, packet, jobs = study(folder)
    if expect_key is not None:
        require(manifest["key_sha256"] == expect_key, "Different study key than expected")
    values = _answers(packet, responses)
    other = _answers(packet, baseline) if baseline is not None else None
    result = {
        "protocol": VERSION + "/scores",
        "study": manifest,
        "reader": responses["reader"],
        "answers_sha256": digest(values),
    }
    if baseline is not None:
        result.update(baseline=baseline["reader"], baseline_sha256=digest(other))
    return {**result, **evaluate(manifest, jobs, values, other)}


def verify(folder, responses, record, baseline=None, *, expect_key=None):
    result = score(folder, responses, baseline, expect_key=expect_key)
    require(digest(result) == digest(record), "Report differs from replay")
    return result


def _respond(packet, rule):
    validate_questions(packet)
    letters = [
        "A" if rule == "first" else "AB"[int(q["id"][-1], 16) % 2]
        for q in packet["questions"]
    ]
    return answer_packet(packet, "control-" + rule, letters)


def main(argv=None):
    cli = argparse.ArgumentParser(prog="pactloop robustness", description=__doc__)
    modes = cli.add_subparsers(dest="mode", required=True)
    p = modes.add_parser("prepare", help="Freeze the packet and local answer key")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Original public statements")
    source.add_argument(
        "--public", type=Path, metavar="DIR", help="Published data/pact directory"
    )
    source.add_argument(
        "--bank", type=Path, metavar="JSONL", help="Local grouped statements"
    )
    source.add_argument("--panel", type=Path, metavar="STUDY", help="Approved panel corpus")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--fold", choices=("dev", "holdout"))
    p.add_argument("--domain", choices=("all", *DOMAINS), default="all")
    p.add_argument("--language", choices=("all", *LANGS), default="all")
    p.add_argument(
        "--repeats", type=int, default=1, help="Seeds start at 42 (1 to 100 repetitions)"
    )
    p = modes.add_parser("respond", help="Exercise a blind packet with a no-model control")
    p.add_argument("questions", type=Path)
    p.add_argument("--rule", choices=("first", "coin"), default="first")
    p.add_argument("--out", type=Path, required=True)
    for name, description in (
        ("score", "Replay local answers through both agents and the service"),
        ("verify", "Rebuild and check a frozen report"),
    ):
        p = modes.add_parser(name, help=description)
        p.add_argument("study", type=Path)
        p.add_argument("answers", type=Path)
        p.add_argument("--expect-key", help="Check the saved key_sha256 from preparation")
        p.add_argument(
            "--baseline", type=Path, help="Answers from a second reader on the same packet"
        )
        if name == "score":
            p.add_argument("--out", type=Path, required=True)
        else:
            p.add_argument("report", type=Path)
    args = vars(cli.parse_args(argv))
    mode = args.pop("mode")
    try:
        if mode == "prepare":
            print(json.dumps(prepare(**args), indent=2))
        elif mode == "respond":
            result = _respond(load(args["questions"]), args["rule"])
            save(args["out"], result)
            print(len(result["answers"]), "answers")
        else:
            baseline = load(args["baseline"]) if args["baseline"] else None
            data = load(args["answers"])
            if mode == "verify":
                result = verify(
                    args["study"],
                    data,
                    load(args["report"]),
                    baseline,
                    expect_key=args["expect_key"],
                )
                print("Verified", digest(result))
            else:
                result = score(args["study"], data, baseline, expect_key=args["expect_key"])
                save(args["out"], result)
            print(json.dumps(result["overall"], indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, RecursionError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
