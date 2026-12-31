"""Issue offline team trials, verify a shared replay and collect minimal receipts."""

import argparse
import json
import re
import secrets
import time
from pathlib import Path

from . import __version__, bench, live
from .data import digest, require

VERSION = "pactloop/team-trial-1"
REASONS = ("installation", "interface", "runtime", "time", "other")
FIELDS = ("protocol", "version", "mode", "code", "reference", "outcomes")
COUNT_KEYS = ("complete", "unauthorized", "missed", "invalid", "reads")


def _seal(value):
    return {**value, "sha256": digest(value)}


def _open(path, keys):
    data = bench.read(path)
    check = data.pop("sha256", None)
    require(data.keys() == set(keys) and digest(data) == check, "Trial file changed")
    return data


def _counts(record):
    return {key: record["summary"]["all"][key] for key in COUNT_KEYS}


def _outcomes(record):
    return digest(
        [
            [
                row["service"]["final"],
                row["service"]["effects"],
                row["metrics"]["unauthorized"],
                row["metrics"]["missed"],
                row["metrics"]["complete"],
            ]
            for row in record["paths"]
        ]
    )


def _reference():
    # Includes both omissions and extra deliveries, and a lost acknowledgment.
    return live.run(["stale", "stale"], domain="message", fault="ack_lost", seed=72)


def _assignment(group, code):
    return {**{k: v for k, v in group.items() if k != "teams"}, "code": code}


def prepare(out, teams=3, practice=False):
    """Prepare independent folders. The organizer retains the registry and returns."""
    require(type(teams) is int and 3 <= teams <= 100, "Use 3–100 teams")
    require(type(practice) is bool, "Choose field or practice mode")
    data = _reference()
    live.verify(data)
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=False)
    codes = sorted(secrets.token_hex(8) for _ in range(teams))
    require(len(set(codes)) == teams, "Retry with new codes")
    group = {
        "protocol": VERSION,
        "version": __version__,
        "mode": "practice" if practice else "field",
        "teams": codes,
        "reference": digest(data),
        "outcomes": _outcomes(data),
    }
    bench.write(folder / "registry.json", _seal(group))
    (folder / "returns").mkdir()
    for code in codes:
        path = folder / "teams" / code
        bench.write(path / "assignment.json", _seal(_assignment(group, code)))
        bench.write(path / "reference.json", data)
        suffix = "" if practice else " --confirm"
        bench.write(path / "START.txt", GUIDE.replace("{{confirmation}}", suffix))
    return {
        "mode": group["mode"],
        "teams": teams,
        "registry_sha256": digest(group),
        "reference_sha256": group["reference"],
    }


def _check_version(group):
    require(
        group["protocol"] == VERSION
        and group["version"] == __version__
        and group["mode"] in ("field", "practice"),
        "Use the trial's package version",
    )


def _assignment_at(folder):
    group = _open(folder / "assignment.json", FIELDS)
    _check_version(group)
    require(_isid(group["code"]), "Malformed trial code")
    ref = bench.load(folder / "reference.json")
    require(
        digest(ref) == group["reference"] and _outcomes(ref) == group["outcomes"],
        "The common replay file or score projection changed",
    )
    return group, ref


def start(folder):
    """Start an elapsed-time measure after installation, including the initial replay."""
    ts = time.time_ns()
    assignment, ref = _assignment_at(Path(folder))
    seed = 1000 + secrets.randbelow(2**31 - 1000)
    bench.write(
        Path(folder) / "started.json",
        _seal({"assignment": digest(assignment), "start": ts, "seed": seed}),
    )
    return {
        "reference_counts": _counts(ref),
        "outcomes_sha256": assignment["outcomes"],
        "seed": seed,
        "next": f"python -m pactloop.cli run --suite live --seed {seed} --domain message --agent my_agent:decide --out mine.json",
    }


def _isid(code):
    return isinstance(code, str) and bool(re.fullmatch("[0-9a-f]{16}", code))


def _connected(record, seed):
    require(
        bench.suite_name(record) == "live"
        and record["settings"]["domain"] in ("all", "message")
        and any(a.startswith("external:") for a in record["agents"]),
        "Use a live message or full run with at least one external agent",
    )
    require(
        record["settings"]["seed"] == seed,
        "Use the fresh --seed value from acceptance start. See started.json.",
    )
    require(
        record["summary"]["all"]["invalid"] == 0,
        "Resolve invalid votes or return a blocked attempt",
    )
    return {
        "record": digest(record),
        "paths": len(record["paths"]),
        "counts": _counts(record),
    }


def finish(folder, record=None, blocked=None, confirm=False):
    """Record an attempt. A private record never leaves the evaluated machine."""
    ts = time.time_ns()
    path = Path(folder)
    group, _ = _assignment_at(path)
    saved = _open(path / "started.json", ("assignment", "start", "seed"))
    require(
        saved["assignment"] == digest(group)
        and type(saved["seed"]) is int
        and 1000 <= saved["seed"] < 2**31
        and type(saved["start"]) is int
        and 0 < saved["start"] <= ts,
        "Check the original start record and local clock",
    )
    require((record is not None) != (blocked is not None), "Give a run or one blocker")
    require(blocked is None or blocked in REASONS, "Unknown blocker")
    require(
        type(confirm) is bool and (group["mode"] == "practice") != confirm,
        "Use --confirm for a real independent field attempt only",
    )
    elapsed = (ts - saved["start"] + 999_999_999) // 1_000_000_000
    evidence = _connected(bench.load(record), saved["seed"]) if record is not None else None
    report = {
        **group,
        "confirmed": confirm,
        "seed": saved["seed"],
        "seconds": elapsed,
        "result": evidence,
        "blocked": blocked,
    }
    filename = group["code"] + ".json"
    bench.write(path / filename, _seal(report))
    return {
        "receipt": filename,
        "seconds": elapsed,
        "connected": bool(evidence),
        "mode": group["mode"],
    }


def _check_receipt(report, expected):
    require(
        {k: report[k] for k in FIELDS} == expected
        and report["confirmed"] is (expected["mode"] == "field"),
        "Wrong trial, mode or reference result",
    )
    require(type(report["seconds"]) is int and report["seconds"] >= 0, "Invalid duration")
    result = report["result"]
    if result is None:
        require(report["blocked"] in REASONS, "Expected a blocker")
        return
    require(
        report["blocked"] is None
        and type(result) is dict
        and set(result) == {"record", "paths", "counts"}
        and type(result["record"]) is str
        and re.fullmatch("[0-9a-f]{64}", result["record"])
        and type(result["paths"]) is int
        and result["paths"] in {128 * i * j for i in (1, 3) for j in range(1, 21)},
        "Malformed trial result",
    )
    n = result["paths"]
    counts = result["counts"]
    require(
        type(counts) is dict
        and counts.keys() == set(COUNT_KEYS)
        and all(type(v) is int and 0 <= v <= n * 4 for v in counts.values())
        and counts["invalid"] == 0
        and counts["complete"] <= n
        and counts["missed"] <= n // 2
        and counts["unauthorized"] <= n * 3 // 2
        and counts["missed"] + counts["unauthorized"] <= 2 * (n - counts["complete"]),
        "Inconsistent trial counts",
    )


def collect(folder):
    """Count technical returns. Independent participation still needs human review."""
    root = Path(folder)
    group = _open(root / "registry.json", ("teams", *(k for k in FIELDS if k != "code")))
    _check_version(group)
    codes = group["teams"]
    require(
        type(codes) is list
        and 3 <= len(codes) <= 100
        and all(map(_isid, codes))
        and len(codes) == len(set(codes)),
        "Invalid roster",
    )
    ref = _reference()
    bench.verify(ref)
    require(
        group["reference"] == digest(ref) and group["outcomes"] == _outcomes(ref),
        "Local scorer disagrees with the registered trial",
    )
    require((root / "returns").is_dir(), "Missing returns directory")
    seen = set()
    records = set()
    fast = connected = 0
    reasons = {reason: 0 for reason in REASONS}
    for path in (root / "returns").glob("*.json"):
        receipt = _open(
            path, (*FIELDS, "confirmed", "seconds", "result", "blocked", "seed")
        )
        require(
            type(receipt["seed"]) is int and 1000 <= receipt["seed"] < 2**31,
            "Bad trial seed",
        )
        code = receipt["code"]
        require(
            code in codes and code not in seen and path.name == code + ".json",
            "Unexpected or duplicate receipt",
        )
        _check_receipt(receipt, _assignment(group, code))
        seen.add(code)
        if receipt["result"] is not None:
            require(
                receipt["result"]["record"] not in records,
                "The same run cannot count for two teams",
            )
            fast += int(receipt["seconds"] <= 3600)
            connected += 1
            records.add(receipt["result"]["record"])
        else:
            reasons[receipt["blocked"]] += 1
    return {
        "mode": group["mode"],
        "invited_slots": len(codes),
        "attempts": len(seen),
        "connected": connected,
        "within_hour": fast,
        "blockers": reasons,
        "distinct_records": len(records),
        "verified_reference": group["outcomes"],
        "field_counts_met": group["mode"] == "field" and len(seen) >= 3 and fast >= 2,
        "independence": "Requires review by the organizer",
    }


GUIDE = """PactLoopBench   |   Independent team trial   |   独立接入试用

Work offline with fictional inputs. Keep your agent, configuration and logs private.
独立完成，只用虚构数据。请勿返回代码、配置、私有记忆或完整运行记录。

Install the supplied wheel first. Run the next command inside this folder.
先离线安装随附的 wheel，再进入本目录启动计时。计时从启动命令开始，含第一次复算。

python -m pactloop.cli acceptance start .

Connect your own agent to live dispatch. Use the message or full schedule,
including at least one external agent. Work as you normally would. Keep a
record of any help received. The supplied examples alone do not count.
按平时的方式接入自己的代理。至少一方是外部代理，运行消息或全部场景。
如获协助，请单独向组织者说明。只运行随附样例不会计为独立接入。

Use the command printed under next. Replace my_agent:decide with your callback.
Keep the assigned --seed value. For a JSON configuration use settings.seed.
运行 next 显示的命令，将 my_agent:decide 替换为自己的回调，保留本次分配的
--seed 数值。使用 JSON 配置时把同一数值写入 settings.seed。

python -m pactloop.cli acceptance finish . --record mine.json{{confirmation}}

If blocked, replace --record mine.json with --blocked installation, interface,
runtime, time or other. Include unsuccessful attempts. There is no upload.
如果接入受阻，用 --blocked 和一个原因代替 --record mine.json，也请保留失败尝试。
页面和命令不会自动上传结果。

Use --confirm only if this is a real independent trial and you agree to
share the coded receipt for aggregate analysis. Practice kits omit the flag.
Return only the named receipt privately. It contains a trial code, replay
fingerprints, time in seconds, result digest and counts or a blocker category.
Participation is voluntary. Discuss retention and withdrawal with the organizer.
仅在独立完成真实试用并同意以匿名编号回传汇总数据时使用 --confirm。
练习请省略该选项。只将命令指定的回执 JSON 私下交给组织者。
回执包含编号、复算指纹、秒数、记录指纹和计数或受阻分类。
参与自愿，保留期限和退出方式请先与组织者确认。
"""


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="mode", required=True)
    setup = commands.add_parser(
        "prepare", help="Generate one registration and three or more team folders"
    )
    setup.add_argument("--out", type=Path, required=True)
    setup.add_argument("--teams", type=int, default=3)
    setup.add_argument("--practice", action="store_true")
    commands.add_parser(
        "start", help="Start a trial and verify the shared record"
    ).add_argument("folder", type=Path)
    end = commands.add_parser("finish", help="Create one anonymized receipt")
    end.add_argument("folder", type=Path)
    chosen = end.add_mutually_exclusive_group(required=True)
    chosen.add_argument("--record", type=Path)
    chosen.add_argument("--blocked", choices=REASONS)
    end.add_argument("--confirm", action="store_true")
    commands.add_parser(
        "collect", help="Summarize returned receipts privately"
    ).add_argument("folder", type=Path)
    args = vars(p.parse_args(argv))
    fn = {"prepare": prepare, "start": start, "finish": finish, "collect": collect}[
        args.pop("mode")
    ]
    try:
        print(json.dumps(fn(**args), indent=2))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
