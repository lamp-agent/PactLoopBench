"""Read-only progress across two blinded panels and the independent team trial."""

from hashlib import sha256
from pathlib import Path

from . import __version__, acceptance, bench, panel
from .data import digest, require

VERSION = "pactloop/fieldwork-1"
LANGUAGES = ("zh", "en")
WHEEL = f"pactloopbench-{__version__}-py3-none-any.whl"


def _attachments(root, group):
    """Read the three original packets and wheel as bytes, without extracting anything."""
    packets = root / "packets"
    names = {f"{group['mode']}-team-{code}.zip" for code in group["teams"]}
    require(
        packets.is_dir() and {p.name for p in packets.glob("*.zip")} == names,
        "Keep all three original team ZIPs under packets",
    )
    files = [root / WHEEL, *(packets / name for name in sorted(names))]
    require(all(f.is_file() for f in files), "Missing team packet or organizer wheel")
    return digest([sha256(f.read_bytes()).hexdigest() for f in files])


def _issued(root, registration):
    trial = root / "trial"
    registry = bench.read(trial / "registry.json")
    require(
        registry.pop("sha256") == registration["registry"],
        "Trial differs from registration",
    )
    for code in registry["teams"]:
        issued = trial / "teams" / code
        assigned = acceptance._assignment(registry, code)
        require(
            digest(bench.read(issued / "assignment.json"))
            == digest(acceptance._seal(assigned))
            and digest(bench.read(issued / "reference.json")) == registry["reference"]
            and (issued / "START.txt").read_text(encoding="utf8")
            == acceptance._guide(assigned),
            "Keep the original team assignments, instructions and reference replays",
        )
    if "distribution" in registration:
        require(
            _attachments(root, registry) == registration["distribution"],
            "The original team ZIPs or wheel changed after registration",
        )
        return "verified"
    return "unsealed"


def prepare(folder, *, practice=False, distribute=None):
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
    if distribute is not None:
        distribute(root)
        registration["distribution"] = _attachments(
            root, bench.read(root / "trial/registry.json")
        )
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
        set(reg) - {"distribution"}
        == {"protocol", "version", "mode", "studies", "registry"}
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
        teams["mode"] == reg["mode"] and teams["invited_slots"] == 3,
        "Trial differs from registration",
    )
    distribution = _issued(root, reg)
    panels_complete = all(s["verified"] for s in studies.values())
    field = reg["mode"] == "field"
    counts_met = field and panels_complete and teams["field_counts_met"]
    return {
        "mode": reg["mode"],
        "registration_sha256": reference,
        "distribution": distribution,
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
