"""Replay the published rule-based controls and rebuild the offline handoff example."""

import argparse
from pathlib import Path

from pactloop import bench, reports
from pactloop.data import digest, require

ROOT = Path(__file__).resolve().parents[1]
SCORES = ROOT / "results/suite-controls.json"
PAGE = ROOT / "report.html"
NOTES = ROOT / "results/controls.md"

GROUPS = (
    ("dispatch", {"domain": "message"}, ("outcome", "check+ledger", "ledger")),
    ("live", {"domain": "message", "budget": 0}, ("stale+ledger", "ledger")),
    (
        "timeline",
        {"rounds": 10, "domain": "message", "budget": 0, "handoff_bytes": 1},
        ("bits", "proxy", "window+proxy", "window"),
    ),
    ("council", {"size": 3, "profile": "public"}, ("lookup",)),
    (
        "council",
        {"size": 3, "profile": "independent"},
        ("lookup", "negotiate", "disclose", "expose"),
    ),
    ("rapport", {}, ("reader", "protective", "guess", "appease", "silent")),
)


def evaluate(suite, settings, pair):
    names = pair.split("+") if "+" in pair else [pair] * settings.get("size", 2)
    evidence = {}
    for language in ("en", "zh"):
        record = bench.run(suite, names, language=language, settings=settings)
        counts = bench.verify(record)["all"].copy()
        if suite in ("live", "dispatch"):
            counts[reports.SETTLEMENT] = sum(
                len(reports._settlement_votes(r)) for r in record["paths"]
            )
        if language == "en":
            result = {
                "suite": suite,
                "settings": bench.settings(record),
                "agents": list(record["agents"]),
                "pair": pair,
                "counts": counts,
                "digest": evidence,
            }
        else:
            require(counts == result["counts"], f"Different counts in {suite} {pair}")
        evidence[language] = digest(record)
    return result


def collect():
    return [
        evaluate(suite, opts, pair) for suite, opts, policies in GROUPS for pair in policies
    ]


def table(rows):
    lines = []
    for row in rows:
        suite, pair, c = row["suite"], row["pair"], row["counts"]
        if suite == "council":
            suite += " " + row["settings"].get("profile", "public")
        values = [
            suite,
            pair,
            f"{c['complete']}/{c['paths']}",
            c["unauthorized"],
            c["missed"],
            c.get("reads", "n/a"),
            c.get("unauthorized_votes", c.get(reports.SETTLEMENT, "n/a")),
            c.get("private_disclosures", "n/a"),
            c.get("unanswered", "n/a"),
        ]
        lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def example(language="en"):
    _, settings, _ = GROUPS[2]
    before, after = [
        bench.run("timeline", [a] * 2, language=language, settings=settings)
        for a in ("bits", "window")
    ]
    return reports.render(after, before)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = p.parse_args()
    scores = {"controls": collect()}
    text = table(scores["controls"])
    print(text, flush=True)
    if args.check:
        require(digest(scores) == digest(bench.read(SCORES)), "Control scores changed")
        require(NOTES.read_text(encoding="utf8").count(text) == 1, "Control table changed")
        require(PAGE.read_bytes() == example().encode("utf8"), "Handoff report changed")
    elif args.write:
        require(not PAGE.exists() and not SCORES.exists(), "Use a fresh output")
        bench.write(SCORES, scores)
        bench.write(PAGE, example())


if __name__ == "__main__":
    main()
