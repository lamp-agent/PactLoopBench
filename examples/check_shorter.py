"""Replay the three-pass compiler, including the two mismatched protocols."""

import argparse
import json
from pathlib import Path

from pactloop import certificate, contrast, disclosure, ordinal
from pactloop.data import digest, require

from . import protocols, shorter


def run(folder):
    """Check the target and reproduce all three-pass measurements."""
    rows = json.loads((folder / "choices.json").read_text(encoding="utf-8"))
    conflicts = json.loads((folder / "conflicts.json").read_text(encoding="utf-8"))
    domain = certificate.Domain()
    certificate_report = domain.verify(rows, conflicts)
    players = shorter.build(rows, passes=3)
    report = disclosure.audit(players)
    require(
        report["choice_sha256"] == certificate_report["choice_sha256"]
        and report["turns"]["max"] == 7,
        "The compiler failed to realize the specified selector within the action bound",
    )
    return {
        "passes": 3,
        "audit": report,
        "mixed": {
            "opener": protocols._mixed((players[0], ordinal.recall), domain),
            "responder": protocols._mixed((ordinal.recall, players[1]), domain),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("path", type=Path)
    a = parser.parse_args()
    result = run(a.folder)
    if a.path.is_file():
        require(digest(contrast._read(a.path)) == digest(result), "Inconsistent report")
    else:
        with a.path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print("Verified", digest(result))


if __name__ == "__main__":
    main()
