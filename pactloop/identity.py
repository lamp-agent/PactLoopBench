"""Build a portable receipt for the installed benchmark and its reference schedules."""

from hashlib import sha256
from importlib.resources import files

from . import (
    __version__,
    acceptance,
    bench,
    council,
    fieldwork,
    holdout,
    live,
    pact,
    panel,
    rapport,
    reader,
    robustness,
    timeline,
)
from .data import digest, require

VERSION = "pactloop/installation-1"


def _bundle(folder):
    manifest = {}
    for entry in folder.iterdir():
        if entry.is_file() and entry.name.endswith((".py", ".json")):
            raw = entry.read_bytes().replace(b"\r\n", b"\n")
            manifest[entry.name] = sha256(raw).hexdigest()
    require("__init__.py" in manifest, "Expected readable installed Python files")
    return {"files": len(manifest), "sha256": digest(manifest)}


def _grid(rows):
    rows = list(rows)
    return {"histories": len(rows), "sha256": digest(rows)}


def current():
    """No model responses or stored participant data enter the receipt."""
    receipt = {
        "protocol": VERSION,
        "version": __version__,
        "package": _bundle(files("pactloop")),
        "suites": {
            name: {
                "protocol": module.VERSION,
                "controls": sorted(module.BUILTINS),
                "options": sorted(bench.OPTIONS[name]),
            }
            for name, module in bench.SUITES.items()
        },
        "reference_grids": {
            "dispatch": _grid(pact.cases()),
            "live_seed_42_repeat_0": _grid(
                live._schedule({"domain": "all", "seed": 42}, 0)
            ),
            "timeline": _grid(timeline.cases("all")),
            "rapport": _grid(rapport.cases()),
            "council": {
                profile: {
                    str(size): _grid(council._schedule(size, "all", profile))
                    for size in council.SIZES
                }
                for profile in council.PROFILES
            },
        },
        "studies": {
            "panel": panel.VERSION,
            "robustness": robustness.VERSION,
            "holdout": holdout.VERSION,
            "reader": reader.VERSION,
            "reader_plan_sha256": digest(reader.PLAN),
            "acceptance": acceptance.VERSION,
            "fieldwork": fieldwork.VERSION,
        },
    }
    return {**receipt, "sha256": digest(receipt)}


def verify(expected):
    actual = current()
    require(
        digest(actual) == digest(expected),
        f"Installation or reference schedule differs. Local fingerprint {actual['sha256']}",
    )
    return actual
