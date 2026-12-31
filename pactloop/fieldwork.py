"""Read-only progress across two blinded panels and the independent team trial."""

from pathlib import Path

from . import __version__, acceptance, bench, panel
from .data import digest, require

VERSION = "pactloop/fieldwork-1"
LANGUAGES = ("zh", "en")


def prepare(folder, *, practice=False):
    """Issue new, disjoint packets in a fresh private folder for the organizer."""
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=False)
    studies = {}
    for language in LANGUAGES:
        study = root / f"study-{language}"
        panel.init(study, language, authors=4, readers=3, holdout=2, practice=practice)
        studies[language] = panel.status(study)["sha256"]
    trial = acceptance.prepare(root / "trial", teams=3, practice=practice)
    registration = {
        "protocol": VERSION,
        "version": __version__,
        "mode": trial["mode"],
        "studies": studies,
        "registry": trial["registry_sha256"],
    }
    fingerprint = digest(registration)
    bench.write(root / "registration.json", registration | {"sha256": fingerprint})
    return fingerprint


def _panel(study, language, mode, expected):
    summary = panel.status(study, expected)
    require(
        summary["mode"] == mode
        and summary["language"] == language
        and summary["authors_expected"] == 4
        and summary["readers_expected"] == 3
        and summary["holdout"] == 2,
        "Wrong panel configuration",
    )
    report = study / "report.json"
    summary.pop("sha256")
    verified = report.exists()
    require(
        verified == (summary["stage"] == "verify"),
        f"Keep the scored {language} report as study-{language}/report.json",
    )
    if verified:
        counts = panel.verify(study, report)
        summary["eligible_authors"] = {
            k: block["eligible_authors"] for k, block in counts["folds"].items()
        }
    return {**summary, "verified": verified}


def status(folder, expect_registration=None):
    """Recompute existing reports and receipts. Never infer independent participation."""
    root = Path(folder)
    reg = bench.read(root / "registration.json")
    reference = reg.pop("sha256", None)
    require(
        reg.keys() == {"protocol", "version", "mode", "studies", "registry"}
        and reference == digest(reg)
        and (expect_registration is None or reference == expect_registration)
        and reg["protocol"] == VERSION
        and reg["version"] == __version__
        and reg["mode"] in ("field", "practice")
        and type(reg["studies"]) is dict
        and set(reg["studies"]) == set(LANGUAGES)
        and all(type(x) is str and len(x) == 64 for x in reg["studies"].values()),
        "Expected the original fieldwork registration and matching package",
    )
    studies = {
        lang: _panel(root / f"study-{lang}", lang, reg["mode"], reg["studies"][lang])
        for lang in LANGUAGES
    }
    trial = root / "trial"
    teams = acceptance.collect(trial)
    require(
        teams["mode"] == reg["mode"]
        and teams["invited_slots"] == 3
        and bench.read(trial / "registry.json")["sha256"] == reg["registry"],
        "Trial differs from registration",
    )
    panels_complete = all(s["verified"] for s in studies.values())
    field = reg["mode"] == "field"
    counts_met = field and panels_complete and teams["field_counts_met"]
    return {
        "mode": reg["mode"],
        "registration_sha256": reference,
        "panels": studies,
        "teams": teams,
        "field_counts_met": counts_met,
        "holdout_available": {
            lang: field and s["verified"] and s["eligible_authors"]["holdout"] > 0
            for lang, s in studies.items()
        },
        "status": (
            "rehearsal"
            if not field
            else "needs_manual_review"
            if counts_met
            else "collecting"
        ),
        "review_required": [
            "Check consent, withdrawals, and independence of writers and readers.",
            "Review held-out results, including disagreement and empty folds.",
            "Confirm independent teams, their own agents, timing and reference replays.",
            "Check release data for private content and approve scientific claims.",
        ],
    }
