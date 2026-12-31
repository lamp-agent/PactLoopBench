"""Verify and extract the published local adapter runs with the standard library."""

import argparse
import gzip
import json
from hashlib import sha256
from pathlib import Path

from pactloop import bench, live, pact
from pactloop.data import digest, require

from .pact_agent import text_agent

ROOT = Path(__file__).resolve().parents[1] / "results"
ARCHIVE = ROOT / "integrations"
MANIFEST = "b670ec0be43a9e031d38a0924ab3c565332dc888ca09edc7fd66d2df74b7ff6a"
# Policy and public name for each role. MCP runs a different policy in text mode.
ROLES = {
    "external:langgraph": ("reference", "LangGraph"),
    "external:agents": ("ledger", "Agents SDK"),
    "external:a2a-left": ("reference", "A2A"),
    "external:a2a-right": ("reference", "A2A"),
    "external:openclaw-fixture": ("ledger", "OpenClaw"),
    "external:text_agent": (text_agent, "Phrases"),
    "external:mcp": ("check", "MCP Check"),
    "ledger": ("ledger", "Ledger"),
}


def catalog():
    data = bench.read(ARCHIVE / "manifest.json")
    require(digest(data) == MANIFEST, "Changed adapter manifest")
    return data


def unpack(meta):
    archive = (ARCHIVE / meta["file"]).read_bytes()
    require(sha256(archive).hexdigest() == meta["gzip_sha256"], "Changed archive")
    raw = gzip.decompress(archive)
    require(len(raw) == meta["raw_bytes"], "Changed record length")
    fingerprint = sha256(raw).hexdigest()
    for run in meta["executions"]:
        require(run["raw_sha256"] == fingerprint, "Execution differs from stored record")
    return raw


def role(label, text_only):
    if label == "external:mcp" and text_only:
        return text_agent, "MCP Phrases"
    return ROLES[label]


def ballot_hash(rows):
    """Compare both seats' phase votes on the shared message grid in canonical order."""
    ballots = {}
    for row in rows:
        if row["domain"] != "message":
            continue
        key = digest([row["initial"], row["update"]])
        require(key not in ballots, "Repeated message history")
        ballots[key] = [
            row["responses"][phase][seat]["votes"]
            for phase in ("prepare", "propose", "settle")
            for seat in ("left", "right")
        ]
    require(len(ballots) == 128, "Expected the whole message grid")
    return digest(ballots)


def audit(record, meta):
    counts = live.verify(record)["all"]
    for key in ("agents", "language", "protocol", "settings"):
        require(record[key] == meta[key], f"Changed {key}")
    require(record["sha256"] == meta["live_sha256"], "Different live record")
    ballots = ballot_hash(record["paths"])
    require(ballots == meta["message_votes_sha256"], "Changed message votes")

    policies = [
        role(label, record["settings"]["text_only"])[0] for label in record["agents"]
    ]
    for row in record["paths"]:
        expected = pact.play(
            row["domain"],
            row["initial"],
            row["update"],
            *policies,
            language=row["language"],
            fault=row["fault"],
            budget=row["budget"],
            text_only=row["text_only"],
        )
        # These workers retain permissions in their own session. The direct
        # controls return the same permissions to the evaluator as memory.
        for seat, label in zip(("left", "right"), record["agents"], strict=True):
            if label in {
                "external:agents",
                "external:langgraph",
                "external:a2a-left",
                "external:a2a-right",
            }:
                expected["responses"]["prepare"][seat]["memory"] = None
        require(row == expected, "Adapter disagrees with its declared reference policy")
    return counts


def replay(meta):
    """Keep at most one benchmark record in memory during the complete check."""
    raw = unpack(meta)
    record = json.loads(raw)
    counts = audit(record, meta)
    return (
        raw,
        counts,
        [i for i, row in enumerate(record["paths"]) if row["metrics"]["missed"]],
    )


def report(data):
    records = data["records"]
    executions = [e for meta in records.values() for e in meta["executions"]]
    require(
        len({r["raw_sha256"] for r in executions}) == len(records),
        "Store each distinct result once",
    )
    require(
        {r["environment"] for r in executions} == set(data["environments"]),
        "Unmatched runtime descriptions",
    )
    groups = {meta["message_votes_sha256"] for meta in records.values()}
    lines = [
        f"The {len(executions)} runs on {data['platform']} produced **{len(records)} distinct records**. "
        f"Grouping identical votes on the 128 shared message histories gives **{len(groups)} patterns**.",
        "",
        "| Agent pair (download) | Input | Runs | Complete | Pairs | Due | Extra | Miss | Reads | Votes |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    missed = {}
    for key, meta in records.items():
        _, c, gaps = replay(meta)
        if gaps:
            missed[key] = gaps
        text = meta["settings"]["text_only"]
        names = " / ".join(role(label, text)[1] for label in meta["agents"])
        envs = [r["environment"] for r in meta["executions"]]
        fields = [
            f"[{names}](integrations/{meta['file']})",
            meta["language"] + (" text" if text else " typed"),
            f"{envs[0]} x 2" if len(envs) == 2 and envs[0] == envs[1] else ", ".join(envs),
            f"{c['complete']}/{c['paths']}",
            f"{c['paired_pass']}/{c['paired_total']}",
            *[str(c[k]) for k in ("due", "unauthorized", "missed", "reads")],
            f"`{meta['message_votes_sha256'][:8]}`",
        ]
        lines.append("| " + " | ".join(fields) + " |")
    lines += ["", "| Run environment | Python | Components |", "|---|---|---|"]
    for key, env in data["environments"].items():
        packages = ", ".join(f"{k} {v}" for k, v in env["packages"].items())
        lines.append(f"| {key} | {env['python']} | {packages} |")
    gateway = records["openclaw-ledger"]
    warnings = [r["audit_log_write_lock_conflicts"] for r in gateway["executions"]]
    require(warnings == [1, 1], "Check Gateway observations")
    require(missed == {"mcp-check": [68]}, "Unexpected missed operations")
    lines += [
        "",
        "During each of the two OpenClaw runs, the Gateway reported one write lock "
        "conflict in its internal audit log. The benchmark traces accounted for all "
        "scheduled requests. The Gateway's internal log completeness is unknown.",
        "",
        "The sole missed operation was in the MCP Check record at zero-based "
        f"index {missed['mcp-check'][0]} with schedule seed "
        f"{records['mcp-check']['settings']['seed']}.",
    ]
    return "\n".join(lines)


def check():
    data = catalog()
    expected = {meta["file"] for meta in data["records"].values()}
    require(expected == {p.name for p in ARCHIVE.glob("*.json.gz")}, "Changed archive set")
    block = report(data)
    require(
        (ROOT / "integrations.md").read_text(encoding="utf8").count(block) == 1,
        "Changed integration results",
    )
    return block


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--extract", metavar="NAME", help="Record name from the manifest")
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    try:
        if args.check:
            require(args.out is None, "Use --out only with --extract")
            print(check())
        else:
            require(args.out is not None, "Supply --out with a new JSON path")
            records = catalog()["records"]
            require(args.extract in records, f"Choose from {', '.join(records)}")
            raw, _, _ = replay(records[args.extract])
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("xb") as target:
                target.write(raw)
            print(sha256(raw).hexdigest(), args.out)
    except (ValueError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
