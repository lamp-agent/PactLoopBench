"""Export frozen reliance prompts or score an external model's offline answers."""

import argparse
import json
from pathlib import Path

from pactloop.data import digest, require

from . import reliance_study as study

PACK = study.ROOT / "data" / "reliance"
RESULTS = study.ROOT / "results" / "reliance"


def prompts(lang):
    """Check the public lock and shuffle by a second, lock-bound digest."""
    lock = study.check(PACK, RESULTS)
    jobs = study.plan(study.bank(PACK, lang), lang)
    indexed = {digest([lock, lang, q]): (q[0], keys) for q, keys in jobs}
    require(len(indexed) == len(jobs), "Duplicate prompt ID")
    return lock, dict(sorted(indexed.items()))


def _unique(items):
    require(len(items) == len(dict(items)), "Duplicate JSON field")
    return dict(items)


def read_answers(path, jobs):
    """Validate the submission envelope without repairing any model output."""
    answers = {}
    with path.open(encoding="utf-8") as stream:
        for line, raw in enumerate(stream, 1):
            try:
                row = json.loads(raw, object_pairs_hook=_unique)
            except ValueError as error:
                raise ValueError(f"Line {line}: {error}") from error
            require(
                type(row) is dict
                and set(row) == {"id", "answer"}
                and type(row["id"]) is str
                and type(row["answer"]) is str,
                f"Line {line}: expected exactly two string fields, id and answer",
            )
            key = row["id"]
            require(key in jobs, f"Line {line}: unknown ID")
            require(key not in answers, f"Line {line}: duplicate ID")
            answers[key] = row["answer"]
    missing = jobs.keys() - answers.keys()
    require(not missing, f"Missing {len(missing)} answers")
    return answers


def score(lang, path):
    lock, jobs = prompts(lang)
    answers = read_answers(path, jobs)
    tapes = ({}, {})
    invalid = 0
    for key, (_, group) in jobs.items():
        # Each group has one layout. A repeated control contributes four decisions.
        choice = study.model.decode(answers[key], 1, group[0][-2])[0]
        invalid += choice is None
        for *coords, other in group:
            tapes[other][tuple(coords)] = choice
    scores = study.audit(*tapes)
    return {
        "lock": lock,
        "language": lang,
        "responses": len(answers),
        "invalid_responses": invalid,
        "answers_sha256": digest(answers),
        "scores_sha256": digest(scores),
        "scores": scores,
    }


def export(lang, path):
    lock, jobs = prompts(lang)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for key, (prompt, _) in jobs.items():
            row = {"id": key, "prompt": prompt}
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(lang, len(jobs), "prompts, lock", lock)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    for mode in ("export", "score"):
        parser = sub.add_parser(mode)
        parser.add_argument("language", choices=study.model.LANGS)
        if mode == "score":
            parser.add_argument("answers", type=Path, help="JSONL with id and answer")
        parser.add_argument("output", type=Path, help="new file to create")
    args = cli.parse_args(argv)
    try:
        if args.mode == "export":
            export(args.language, args.output)
        else:
            report = score(args.language, args.answers)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(report, indent=2) + "\n")
            print(args.language, "report", digest(report))
    except (ValueError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
