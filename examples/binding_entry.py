"""Export two-draft prompts and score external JSONL replies offline."""

import argparse
import json
from pathlib import Path

from pactloop import consent
from pactloop.data import digest, require

from . import binding
from .binding_interactions import analyze
from .reliance_entry import read_answers

PACK = binding.ROOT / "data" / "binding"
RESULTS = binding.ROOT / "results" / "binding"


def prompts(lang):
    """Bind each ID to its original query before splitting by role."""
    lock = binding.check(PACK, RESULTS)
    jobs = binding.plan(PACK, lang)
    indexed = {digest([lock, lang, q]): (q, group) for q, group in jobs}
    require(len(indexed) == len(jobs), "Duplicate prompt ID")
    return lock, dict(sorted(indexed.items()))


def _role(jobs, role):
    require(role in consent.ROLES, "Unknown role")
    return {key: job for key, job in jobs.items() if job[1][0][2] == role}


def export(lang, path, *, role=None):
    lock, jobs = prompts(lang)
    if role is not None:
        jobs = _role(jobs, role)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for key, ((text, _), _) in jobs.items():
            row = {"id": key, "prompt": text}
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(lang, len(jobs), "prompts, lock", lock)


def score(lang, path, *, recipient=None):
    lock, jobs = prompts(lang)
    roles = {role: _role(jobs, role) for role in consent.ROLES}
    if recipient is None:
        answers = read_answers(path, jobs)
    else:
        answers = read_answers(path, roles["owner"])
        answers.update(read_answers(recipient, roles["recipient"]))

    tape = binding.decode(jobs.values(), [answers[key] for key in jobs])
    scores = binding.score(tape)
    breakdown = {}
    for role, subset in roles.items():
        raw = {key: answers[key] for key in subset}
        # A selected prompt contributes eight decisions but only one raw reply.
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
        "responses": len(answers),
        "invalid_responses": sum(r["invalid_responses"] for r in breakdown.values()),
        "roles": breakdown,
        "answers_sha256": digest(answers),
        "scores_sha256": digest(scores),
        "scores": scores,
        "full_interactions": analyze(tape),
    }


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    for mode in ("export", "score"):
        parser = sub.add_parser(mode)
        parser.add_argument("language", choices=binding.model.LANGS)
        if mode == "export":
            parser.add_argument("--role", choices=consent.ROLES, help="export one role")
        else:
            parser.add_argument("answers", type=Path, help="combined or owner-only JSONL")
            parser.add_argument("--recipient", type=Path, help="separate recipient JSONL")
        parser.add_argument("output", type=Path, help="new file to create")
    args = cli.parse_args(argv)
    try:
        if args.mode == "export":
            export(args.language, args.output, role=args.role)
        else:
            report = score(args.language, args.answers, recipient=args.recipient)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(report, indent=2) + "\n")
            print(args.language, "report", digest(report))
    except (ValueError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
