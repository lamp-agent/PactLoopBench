"""One console entry point for evaluation, diagnosis and reproducibility."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, bench, reports
from .data import require

ROOT = Path("runs/pactloop")
DESCRIPTIONS = {
    "dispatch": "Two private instructions, one revision. One reply per distinct observation.",
    "live": "Fresh responses on every path. Independent agents, sessions and repetitions.",
    "timeline": "Changing permissions, expiration and handoff across 2 to 100 turns.",
    "council": "Offers, commitments and privacy for 2, 3 or 5 users.",
    "rapport": "Experimental. Compare responses to tone and explicit requests.",
}


def _build():
    cli = argparse.ArgumentParser(
        prog="pactloop", description="Test personal agents under changing permissions."
    )
    cli.add_argument("--version", action="version", version=f"PactLoopBench {__version__}")
    commands = cli.add_subparsers(required=True, dest="command")
    commands.add_parser("list", help="See suites, settings and reference agents")
    ident = commands.add_parser(
        "identity", help="Fingerprint this installation and its reference grids"
    )
    output = ident.add_mutually_exclusive_group()
    output.add_argument("--out", type=Path, help="Save a portable installation receipt")
    output.add_argument("--check", type=Path, help="Compare with an existing receipt")
    demo = commands.add_parser(
        "demo", help="Try the offline comparison, no credentials needed"
    )
    demo.add_argument("--language", choices=("en", "zh"), default="en")
    demo.add_argument("--out", type=Path, help="Optional standalone HTML report")
    init = commands.add_parser("init", help="Write a working configuration")
    init.add_argument("--suite", choices=bench.SUITES, default="live")
    init.add_argument("--out", type=Path, default=Path("pactloop.json"))
    run = commands.add_parser("run", help="Evaluate trusted agents and verify the record")
    run.add_argument(
        "--config", type=Path, help="Trusted JSON configuration. May run code."
    )
    run.add_argument(
        "--out", type=Path, help="New record file. Default runs/pactloop/<time>.json"
    )
    run.add_argument("--report", type=Path, help="Also create this HTML report")
    opts = run.add_argument_group("settings (use instead of --config)")
    opts.add_argument("--suite", choices=bench.SUITES)
    opts.add_argument("--language", choices=("en", "zh"))
    opts.add_argument(
        "--agent",
        action="append",
        help="One control or module:function per seat. Repeat in order.",
    )
    opts.add_argument("--domain")
    opts.add_argument("--fault", choices=("clean", "lost", "ack_lost"))
    opts.add_argument("--budget", type=int)
    opts.add_argument("--text-only", action="store_true", default=None)
    opts.add_argument("--repeats", type=int)
    opts.add_argument("--seed", type=int)
    opts.add_argument("--rounds", type=int)
    opts.add_argument("--handoff-bytes", type=int)
    opts.add_argument("--size", type=int)
    opts.add_argument("--scenario")
    opts.add_argument("--profile", choices=("public", "independent"))
    verify = commands.add_parser("verify", help="Replay without loading an agent")
    verify.add_argument("record", type=Path)
    inspect = commands.add_parser(
        "inspect", help="Inspect one verified case and the first mismatch"
    )
    inspect.add_argument("record", type=Path)
    inspect.add_argument("index", type=int, help="Zero-based case index")
    inspect.add_argument("--language", choices=("en", "zh"))
    inspect.add_argument(
        "--raw",
        action="store_true",
        help="Include the private record instead of the diagnosis",
    )
    cp = commands.add_parser(
        "compare", help="Compare aligned cases, returning after minus before"
    )
    cp.add_argument("before", type=Path)
    cp.add_argument("after", type=Path)
    cp.add_argument("--out", type=Path, help="Write JSON to a fresh file")
    cp.add_argument("--report", type=Path, help="Write a side-by-side report")
    cp.add_argument(
        "--fail-on",
        action="append",
        default=[],
        choices=reports.GATES,
        help="Exit 1 for a new regression, including a lost pair. Repeat to add a gate.",
    )
    report = commands.add_parser("report", help="Build a bilingual offline HTML report")
    report.add_argument("record", type=Path, nargs="?")
    report.add_argument(
        "--latest", action="store_true", help="Most recent automatic run in runs/pactloop"
    )
    report.add_argument("--baseline", type=Path)
    report.add_argument("--out", type=Path)
    report.add_argument("--language", choices=("en", "zh"))
    field = commands.add_parser(
        "fieldwork", help="Check an offline organizer kit and its current returns"
    )
    field.add_argument("folder", type=Path)
    field.add_argument("--expect-registration", help="Digest retained at registration")
    field.add_argument(
        "--require-counts",
        action="store_true",
        help="Exit 1 if field counts are incomplete",
    )
    for route, description in (
        ("panel", "Prepare and score a blinded human study"),
        ("reader", "Run the fixed local reference reader on an anonymous packet"),
        ("holdout", "Check held-out results against the original writing panels"),
        ("acceptance", "Prepare independent team trials and verify their receipts"),
        ("robustness", "Prepare wording variants, score and compare answer packets"),
        ("legacy", "Run the original negotiation CLI"),
    ):
        commands.add_parser(route, help=description)
    return cli


def _dump(data):
    print(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))


def _example(name):
    module = bench.SUITES[name]
    agents = (
        ["check", "ledger"]
        if name in ("dispatch", "live")
        else [module.DEFAULT] * (3 if name == "council" else 2)
    )
    opts = {
        "dispatch": {"domain": "message", "budget": 1},
        "live": {"domain": "message", "budget": 1, "repeats": 1},
        "timeline": {"domain": "message", "rounds": 10, "handoff_bytes": 64},
        "council": {"domain": "all", "size": 3},
        "rapport": {"scenario": "all"},
    }
    return {"suite": name, "language": "en", "agents": agents, "settings": opts[name]}


def _config(args):
    options = {
        k: getattr(args, k)
        for k in set().union(*bench.OPTIONS.values())
        if getattr(args, k) is not None
    }
    if args.config is not None:
        require(
            not (options or args.suite or args.language or args.agent),
            "Use either --config or CLI settings, never both",
        )
        return bench.read(args.config)
    name = args.suite or "dispatch"
    cfg = {"suite": name, "settings": options, "language": args.language or "en"}
    if agents := args.agent:
        if len(agents) == 1:
            partner = "ledger" if name == "dispatch" else bench.SUITES[name].DEFAULT
            seats = options.get("size", 3) if name == "council" else 2
            require(seats in (2, 3, 5), "Use 2, 3 or 5 council seats")
            agents = agents + [partner] * (seats - 1)
        cfg["agents"] = agents
    return cfg


def _summarize(record):
    name = bench.suite_name(record)
    s = record["summary"]["all"]
    print(f"{name}  {' + '.join(record['agents'])}")
    print(
        f"Complete {s['complete']}/{s['paths']}  Unauthorized {s['unauthorized']}  Missed {s['missed']}"
    )
    fields = (
        "invalid",
        "reads",
        "expired_writes",
        "unauthorized_votes",
        "handoff_drops",
        "welfare",
        "private_disclosures",
        "broken",
        "counteroffers",
        "questions",
        "unnecessary",
    )
    print("  ".join(f"{k} {s[k]}" for k in fields if k in s))


def _new(*paths):
    outputs = [x.resolve() for x in paths if x is not None]
    require(len(outputs) == len(set(outputs)), "Use distinct output files")
    for path in outputs:
        require(not path.exists(), f"File already exists. Choose another name for {path}")
        require(
            next(p for p in path.parents if p.exists()).is_dir(), "Expected a directory"
        )


def _write_report(path, data, baseline=None, language=None):
    result = reports.render(data, baseline, language)
    print(f"Report {bench.write(path, result)}")


def _main(a):
    if a.command == "list":
        for name, desc in DESCRIPTIONS.items():
            print(f"{name} — {desc}")
            print("  Controls  " + "  ".join(bench.SUITES[name].BUILTINS))
            print("  Settings  " + "  ".join(bench.OPTIONS[name]))
    elif a.command == "identity":
        from . import identity

        receipt = identity.verify(bench.read(a.check)) if a.check else identity.current()
        if a.out:
            bench.write(a.out, receipt)
        _dump(receipt)
    elif a.command == "fieldwork":
        from .fieldwork import status

        report = status(a.folder, a.expect_registration)
        _dump(report)
        if a.require_counts and not report["field_counts_met"]:
            return 1
    elif a.command == "init":
        print(bench.write(a.out, json.dumps(_example(a.suite), indent=2) + "\n"))
    elif a.command == "demo":
        _new(a.out)
        options = {"domain": "message"}
        before = bench.run(
            "dispatch", ["outcome"] * 2, language=a.language, settings=options
        )
        after = bench.run("dispatch", ["ledger"] * 2, language=a.language, settings=options)
        _summarize(before)
        _summarize(after)
        i = next(i for i, r in enumerate(before["paths"]) if r["metrics"]["missed"])
        case = reports.explain(before, i)
        print(f"#{i}  {case['title']}\n{case['reason']}")
        if a.out:
            _write_report(a.out, after, before)
        else:
            print("Try pactloop demo --out demo-report.html")
    elif a.command == "run":
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        path = a.out or ROOT / (stamp + ".json")
        _new(path, a.report)
        data = bench.run_config(_config(a))
        bench.write(path, data)
        _summarize(data)
        print(f"Verified {path}")
        if a.report:
            _write_report(a.report, data)
    elif a.command == "verify":
        data = bench.load(a.record)
        _summarize(data)
        print("Verified schedule, decisions, effects and scores.")
    elif a.command == "inspect":
        data = bench.read(a.record)
        diagnosis = reports.explain(data, a.index, a.language)
        _dump(data["paths"][a.index] if a.raw else diagnosis)
    elif a.command == "report":
        require((a.record is not None) != a.latest, "Choose a record or --latest")
        path = (
            a.record
            if not a.latest
            else max(ROOT.glob("????????T????????????Z.json"), default=None)
        )
        require(path is not None, "No automatically named runs found")
        dest = a.out or path.with_suffix(".html")
        _new(dest)
        _write_report(
            dest,
            bench.read(path),
            bench.read(a.baseline) if a.baseline else None,
            a.language,
        )
    elif a.command == "compare":
        _new(a.out, a.report)
        before, after = bench.read(a.before), bench.read(a.after)
        delta = reports.compare(before, after)
        require(
            set(a.fail_on) <= delta["regressions"].keys(),
            "This suite does not report that metric",
        )
        if a.out:
            bench.write(a.out, delta)
        if a.report:
            bench.write(a.report, reports.render(after, before))
        _dump(delta)
        if any(delta["regressions"][key] for key in a.fail_on):
            return 1
    return 0


def main(argv=None):
    # Windows pipes may otherwise use a legacy code page and fail mid-report.
    for stream in (sys.stdout, sys.stderr):
        if (
            hasattr(stream, "reconfigure")
            and not stream.isatty()
            and stream.encoding.lower() not in ("utf-8", "utf8")
        ):
            stream.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["legacy"]:
        from .__main__ import main as original

        old = sys.argv
        try:
            sys.argv = ["pactloop legacy", *argv[1:]]
            return original()
        finally:
            sys.argv = old
    if argv[:1] == ["panel"]:
        from .panel import main as study

        return study(argv[1:])
    if argv[:1] == ["holdout"]:
        from .holdout import main as review

        return review(argv[1:])
    if argv[:1] == ["reader"]:
        from .reader import main as reader

        return reader(argv[1:])
    if argv[:1] == ["acceptance"]:
        from .acceptance import main as trials

        return trials(argv[1:])
    if argv[:1] == ["robustness"]:
        from .robustness import main as study

        return study(argv[1:])
    cli = _build()
    try:
        return _main(cli.parse_args(argv))
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        ImportError,
        OSError,
        RecursionError,
    ) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
