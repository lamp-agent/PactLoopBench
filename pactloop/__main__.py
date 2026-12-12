"""Command line entry point."""

import argparse
import json
from pathlib import Path

from .data import load
from .metrics import display, ratio, summarize
from .policies import BUILTINS
from .run import generate, verify


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def controls():
    result = {}
    for name in BUILTINS:
        result[name] = summarize(generate(name, name))
    return result


def main():
    root = argparse.ArgumentParser(
        prog="pactloop", description="Two agents. One change of plan."
    )
    sub = root.add_subparsers(dest="mode", required=True)
    sub.add_parser("list", help="Show case IDs and built-in policies")
    demo = sub.add_parser("demo", help="Compare scripted controls in self-play")
    demo.add_argument("--out", type=Path, help="Write aggregate counts for all controls")
    run = sub.add_parser("run", help="Run two trusted policies")
    for side in ("left", "right"):
        run.add_argument(
            "--" + side,
            default="listener",
            help="Built-in name or trusted module:function",
        )
    run.add_argument(
        "--case", action="append", help="Case ID, repeat for multiple. Default: all"
    )
    run.add_argument("--out", type=Path, help="Write replayable JSON")
    replay = sub.add_parser(
        "verify", help="Recompute a recorded experiment without loading its policies"
    )
    replay.add_argument("file", type=Path)
    audit = sub.add_parser(
        "audit", help="Compare both published v0.1 traces to blind and fitted controls"
    )
    audit.add_argument("left", type=Path)
    audit.add_argument("right", type=Path)
    audit.add_argument("--out", type=Path)
    args = root.parse_args()
    try:
        if args.mode == "list":
            for case in load()[0]:
                print(f"{case['id']:20} {case['title']}")
            print("Policies:", ", ".join(BUILTINS))
        elif args.mode == "demo":
            data = controls()
            print(
                "Self-play     Revised  Maximin  Tone     Requests   Intrusions  Complete"
            )
            for name, s in data.items():
                print(
                    f"{name:13} {ratio(s['revised']['resolved']):8} "
                    f"{ratio(s['revised']['maximin_when_possible']):8} "
                    f"{ratio(s['reply']['tone']):8} {ratio(s['reply']['both_requests']):10} "
                    f"{ratio(s['reply']['intrusions']):11} {ratio(s['complete'])}"
                )
            if args.out:
                save(args.out, data)
        elif args.mode == "run":
            record = generate(args.left, args.right, args.case)
            record["summary"] = summarize(record)
            display(record)
            if args.out:
                save(args.out, record)
        elif args.mode == "audit":
            from .diagnostics import audit as compare

            data = compare(
                *(
                    json.loads(p.read_text(encoding="utf-8"))
                    for p in (args.left, args.right)
                )
            )
            if args.out:
                save(args.out, data)
            print(json.dumps(data if not args.out else data["identical_revised"], indent=2))
        else:
            obj = json.loads(args.file.read_text(encoding="utf-8"))
            display(verify(obj))
            print("Verified decisions, outcomes and summary.")
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        TypeError,
        ImportError,
    ) as exc:
        root.error(str(exc))


if __name__ == "__main__":
    main()
