"""Export consent prompts and score one combined or two role-specific JSONL files."""

import argparse
import json
from pathlib import Path

from pactloop import consent
from pactloop.data import digest, require

from . import consent_study as study
from .reliance_entry import read_answers

PACK = study.ROOT / "data" / "consent"
RESULTS = study.ROOT / "results" / "consent"


def prompts(lang, *, private_only=False):
    """Keep the same opaque ID when an export is split by role or visibility."""
    lock = study.check(PACK, RESULTS)
    jobs = study.plan(study.bank(PACK), lang)
    indexed = {digest([lock, lang, q]): (q, group) for q, group in jobs}
    require(len(indexed) == len(jobs), "Duplicate prompt ID")
    return lock, {
        key: (q, group)
        for key, (q, group) in sorted(indexed.items())
        if not private_only or group[0][0] == "private"
    }


def _role(jobs, role):
    require(role in consent.ROLES, "Unknown role")
    return {key: job for key, job in jobs.items() if job[1][0][-1] == role}


def export(lang, path, *, role=None, private_only=False):
    lock, jobs = prompts(lang, private_only=private_only)
    if role is not None:
        jobs = _role(jobs, role)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for key, ((prompt, _), _) in jobs.items():
            row = {"id": key, "prompt": prompt}
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(lang, len(jobs), "prompts, lock", lock)


def _private(jobs, answers):
    """Apply the frozen per-arm counters without constructing shared votes."""
    tape = {}
    for key, (_, group) in jobs.items():
        vote = study.model.decode(answers[key], 1, group[0][-2])[0]
        for position in group:
            tape[position] = vote
    require(
        tape.keys() == {k for k in consent.KEYS if k[0] == "private"},
        "Unexpected private mapping",
    )
    counts = consent._arm(tape, "private", consent.IDS)
    counts["opposite_layouts"] = consent._arm(tape, "private", consent.IDS, split=True)
    axes = ("owner", "recipient", "mood", "layout")
    counts["changes"] = {
        role: {
            axis: consent._switch(tape, "private", i, role) for i, axis in enumerate(axes)
        }
        for role in consent.ROLES
    }
    return tape, {"private": counts}


def score(lang, path, *, recipient=None, private_only=False):
    lock, jobs = prompts(lang, private_only=private_only)
    roles = {role: _role(jobs, role) for role in consent.ROLES}
    if recipient is None:
        answers = read_answers(path, jobs)
    else:
        answers = read_answers(path, roles["owner"])
        answers.update(read_answers(recipient, roles["recipient"]))
    if private_only:
        tape, scores = _private(jobs, answers)
    else:
        tape = study.decode(jobs.values(), [answers[key] for key in jobs])
        scores = consent.score(tape)
    breakdown = {}
    for role, subset in roles.items():
        raw = {key: answers[key] for key in subset}
        breakdown[role] = {
            "responses": len(raw),
            "invalid_responses": sum(
                tape[group[0]] is None for _, group in subset.values()
            ),
            "answers_sha256": digest(raw),
        }
    return {
        "lock": lock,
        "language": lang,
        "private_only": private_only,
        "responses": len(answers),
        "invalid_responses": sum(r["invalid_responses"] for r in breakdown.values()),
        "roles": breakdown,
        "answers_sha256": digest(answers),
        "scores_sha256": digest(scores),
        "scores": scores,
    }


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    for mode in ("export", "score"):
        parser = sub.add_parser(mode)
        parser.add_argument("language", choices=study.model.LANGS)
        parser.add_argument("--private-only", action="store_true", help="omit shared cases")
        if mode == "export":
            parser.add_argument("--role", choices=consent.ROLES, help="export one role")
        else:
            parser.add_argument("answers", type=Path, help="combined or owner-only JSONL")
            parser.add_argument("--recipient", type=Path, help="separate recipient JSONL")
        parser.add_argument("output", type=Path, help="new file to create")
    args = cli.parse_args(argv)
    try:
        if args.mode == "export":
            export(
                args.language, args.output, role=args.role, private_only=args.private_only
            )
        else:
            report = score(
                args.language,
                args.answers,
                recipient=args.recipient,
                private_only=args.private_only,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(report, indent=2) + "\n")
            print(args.language, "report", digest(report))
    except (ValueError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
