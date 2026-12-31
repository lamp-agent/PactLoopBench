"""Recheck both registered holdout runs without exporting private text or calling a model."""

import argparse
import json
import re
from operator import itemgetter
from pathlib import Path

from . import fieldwork, panel, robustness, robustness_bank
from . import reader as local_reader
from .data import digest, require

VERSION = "pactloop/holdout-1"


def _expected_key(study, eligible):
    """Reconstruct the unfiltered key of robustness.prepare entirely in memory."""
    rows = sorted(panel.corpus(study, "holdout"), key=itemgetter(*robustness_bank.FIELDS))
    require(len({r["author"] for r in rows}) == eligible, "Writer count changed")
    return digest(
        {
            "protocol": robustness_bank.VERSION,
            "source": "panel",
            "fold": "holdout",
            "pool_sha256": digest(rows),
            "rows": rows,
            "repeats": 1,
        }
    )


def _packet(folder, reader, expected):
    # The packet alone cannot bind label assignments. Check the complete key
    # against the enrolled panel, even when no answer has been returned yet.
    key = robustness.load(folder / "private/key.json")
    require(digest(key) == expected, "Packet differs from the registered holdout")
    _, packet, _ = robustness.study(folder)
    answers = folder / "answers.json"
    scores = folder / "scores.json"
    if not answers.exists():
        require(not scores.exists(), "Scores without answers")
        return {"status": "pending_answers"}
    submitted = (
        local_reader.verify(packet, answers)
        if reader == local_reader.ID
        else robustness.load(answers)
    )
    require(submitted.get("reader") == reader, "Different reader")
    if not scores.exists():
        robustness._answers(packet, submitted)
        return {"status": "pending_scores"}
    result = robustness.verify(
        folder, submitted, robustness.load(scores), expect_key=expected
    )
    return {
        "status": "verified",
        "overall": result["overall"],
        "layout_sensitivity": result["layout_sensitivity"],
    }


def _language(study, enrolled, mode, reader):
    folder = study / "holdout"
    present = folder.exists() and any(folder.iterdir())
    if mode == "practice" or not enrolled["verified"]:
        require(not present, "Holdout requires a completed field panel")
        reason = "rehearsal" if mode == "practice" else "pending_panel"
        return {"status": reason, "eligible_authors": None}
    n = enrolled["eligible_authors"]["holdout"]
    if not n:
        require(not present, "Unexpected packet for an empty holdout")
        return {"status": "empty_holdout", "eligible_authors": 0}
    if not present:
        return {"status": "pending_packet", "eligible_authors": n}
    result = _packet(folder, reader, _expected_key(study, n))
    return {"eligible_authors": n, **result}


def status(folder, expect_registration, reader):
    """Verify provenance and numerical replay. Identity and consent need human review."""
    require(
        isinstance(reader, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", reader),
        "Supply the registered reader label",
    )
    require(
        isinstance(expect_registration, str)
        and re.fullmatch(r"[0-9a-f]{64}", expect_registration),
        "Supply the original root registration digest",
    )
    root = Path(folder)
    languages = {}
    stage = "fieldwork registration, panel or trial"
    try:
        kit = fieldwork.status(root, expect_registration)
        for lang in fieldwork.LANGUAGES:
            stage = f"{lang} panel, holdout packet, reader or scores"
            languages[lang] = _language(
                root / f"study-{lang}", kit["panels"][lang], kit["mode"], reader
            )
    except (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        # Upstream exceptions can include private file paths and participant codes.
        raise ValueError(f"Check the {stage} against the original records") from None
    return {
        "protocol": VERSION,
        "mode": kit["mode"],
        "verified": all(row["status"] == "verified" for row in languages.values()),
        "languages": languages,
        "manual_review_required": True,
    }


def main(argv=None):
    cli = argparse.ArgumentParser(prog="pactloop holdout", description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--expect-registration", required=True, help="Original root digest")
    cli.add_argument("--reader", required=True, help="Reader label fixed before inference")
    args = cli.parse_args(argv)
    try:
        result = status(args.folder, args.expect_registration, args.reader)
    except ValueError as exc:
        cli.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
