"""Exercise two independent A2A services and audit every phase against local play."""

import argparse
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from pactloop import bench, live
from pactloop.data import digest, require
from pactloop.dispatch import DOMAINS, SIDES


def audit(record):
    """Compare every vote and service effect with the typed reference policy."""
    counts = live.verify(record)["all"]
    control = live.run(
        ["reference", "reference"], language=record["language"], **record["settings"]
    )
    for observed, intended in zip(record["paths"], control["paths"], strict=True):
        # Reference returns its memory to the evaluator. A2A keeps it in task status.
        for seat in SIDES:
            intended["responses"]["prepare"][seat]["memory"] = None
        require(observed == intended, "A2A differs from reference dispatch")
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--language", choices=("en", "zh"), default="en")
    cli.add_argument("--domain", choices=(*DOMAINS, "all"), default="message")
    cli.add_argument("--out", type=Path, help="Optional new live record")
    args = cli.parse_args()
    if args.out and args.out.exists():
        cli.error("Choose a new output path")
    try:
        print("a2a-sdk", version("a2a-sdk"), "uvicorn", version("uvicorn"))
    except PackageNotFoundError:
        cli.error("Install the optional packages listed in docs/a2a.md")
    agents = [
        {
            "type": "process",
            "argv": ["python", "-u", "-m", "examples.a2a_peer"],
            "timeout": 90,
            "label": "a2a-" + seat,
        }
        for seat in SIDES
    ]
    record = bench.run(
        "live", agents, language=args.language, settings={"domain": args.domain}
    )
    counts = audit(record)
    if args.out:
        bench.write(args.out, record)
    print(f"{counts['complete']}/{counts['paths']} complete, trace {digest(record)}")


if __name__ == "__main__":
    main()
