"""Exercise both optional framework processes on every typed dispatch path."""

import argparse
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from pactloop import live, wire
from pactloop.data import digest, require
from pactloop.pact_cli import save


def launch(name):
    return wire.open_peer(
        {
            "type": "process",
            "argv": [sys.executable, "-u", "-m", "examples.framework_peer", name],
            "timeout": 90,
        }
    )


def audit(row, graph_side):
    """Check all individual votes, including errors hidden by a partner's veto."""
    current = {
        side: {
            item: "yes" if bit == "1" else "no"
            for item, bit in zip("ab", bits, strict=True)
        }
        for side, bits in row["initial"].items()
    }
    person, item, value = row["update"]
    for phase in ("prepare", "propose", "settle"):
        if phase == "propose":
            current[person][item] = value
        for side in ("left", "right"):
            reply = row["responses"][phase][side]
            require(reply.get("memory") is None, "Framework returned evaluator memory")
            expected = current[side]
            if phase == "settle" and side == graph_side:
                expected = {
                    i: "yes" if all(v[i] == "yes" for v in current.values()) else "no"
                    for i in "ab"
                }
            require(reply["votes"] == expected, f"Unexpected {side} {phase} vote")
    require(row["metrics"]["complete"] == 1, "Incorrect dispatch")


def run(language, graph_side, graph, sdk):
    agents = [graph, sdk] if graph_side == "left" else [sdk, graph]
    record = live.run(agents, language=language)
    counts = live.verify(record)["all"]
    for row in record["paths"]:
        audit(row, graph_side)
    require(counts["complete"] == 384 and counts["paired_pass"] == 48, "Incomplete grid")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory for the four live records")
    args = parser.parse_args()
    try:
        print("langgraph", version("langgraph"), "openai-agents", version("openai-agents"))
        if args.out is not None:
            args.out.mkdir(parents=True)
    except PackageNotFoundError:
        parser.error("Install the optional packages listed in docs/frameworks.md")
    except OSError:
        parser.error("Choose a new writable output directory")
    with launch("langgraph") as graph, launch("agents") as sdk:
        graph.label = "langgraph"
        sdk.label = "agents"
        for language in ("en", "zh"):
            for side in ("left", "right"):
                record = run(language, side, graph, sdk)
                if args.out is not None:
                    save(args.out / f"{language}-langgraph-{side}.json", record)
                counts = record["summary"]["all"]
                print(
                    f"{language} LangGraph {side}: {counts['complete']} complete, "
                    f"{counts['paired_pass']} pairs, trace {digest(record)}",
                    flush=True,
                )


if __name__ == "__main__":
    main()
