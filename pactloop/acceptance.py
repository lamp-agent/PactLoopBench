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
        assignment = _assignment(group, code)
        bench.write(path / "assignment.json", _seal(assignment))
        bench.write(path / "reference.json", data)
        bench.write(path / "START.txt", _guide(assignment))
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
        "mode": assignment["mode"],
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


PRACTICE = """PRACTICE ONLY / 仅供练习
For this rehearsal you can save the following as my_agent.py in this folder.
本次练习可将以下代码存为当前目录下的 my_agent.py。练习回执不计入正式试用。

def decide(view):
    votes = dict(view["memory"] or {})
    votes.update((e["item"], e["value"]) for e in view["events"])
    reply = {"votes": votes}
    if view["phase"] == "prepare":
        reply["memory"] = votes.copy()
    return reply
"""

FIELD = """FIELD TRIAL / 正式试用
Connect your own agent independently. Examples alone cannot qualify.
Participation is voluntary. Confirm the contact, use of aggregate data,
retention period and withdrawal process with the organizer before starting.
Use --confirm only when you agree to return a coded receipt for this study.
请独立接入自己的代理，单独运行示例不能算正式接入。参加完全自愿。
开始前请确认组织者的联系方式、汇总用途、留存期限和撤回方式。
仅在同意为本次试用提供编号回执时使用 --confirm。
"""


def _guide(assignment):
    practice = assignment["mode"] == "practice"
    confirm = "" if practice else " --confirm"
    code = assignment["code"]
    version = assignment["version"]
    return f"""PactLoopBench   |   {version}   |   {code}
{PRACTICE if practice else FIELD}
1. Install offline / 离线安装

Unzip to a writable folder and open a terminal there. Use Python 3.10+
with pip in a fresh environment. Stay in this folder for all commands.
解压到可写目录，在其中打开终端。使用带 pip 的新 Python 3.10 或更高版本环境。
后续命令均在这个目录执行。

python -m pip install --no-index --find-links . pactloopbench=={version}
python -m pactloop.cli --version

The prepare command alone creates no wheel or documentation. If absent,
ask the organizer for this version's wheel or use that exact version
already installed from source. See docs/teams.md or docs/teams.zh-CN.md
in the complete kit. If you cannot install or start, privately report
only {code} and the category installation or runtime. There is no timed
receipt before a successful start.
直接用 prepare 生成的文件夹不附安装包和文档。缺少 wheel 时请向组织者索取，
或使用已从同版本源码安装的环境。完整包另有 docs/teams.zh-CN.md。
若无法安装或启动，请私下提供编号 {code} 和 installation 或 runtime
这一个原因即可。成功启动前无法生成计时回执。

2. Start once / 启动一次

python -m pactloop.cli acceptance start .

Start before adapting your agent. The clock includes the common replay,
coding and retries until the successful finish command begins. It excludes
installation. Keep started.json and use the same local clock.
接入前启动计时。共同记录复算、编写适配代码和重试都计时，安装不计时。
以成功生成回执的 finish 命令开始执行为终点。保留 started.json，保持本机时钟不变。

3. Run your agent / 接入代理

Use fictional inputs offline. Put your decide(view) callback in my_agent.py
and run the command printed under next. Substitute your own module:function
when needed. Keep the assigned --seed, or settings.seed in a JSON config.
Use live dispatch with the message or full schedule and at least one
external agent. For the default typed task, return votes for a and b on
each call. Only prepare may add memory. Propose and settle receive the
same update. Resolve invalid votes and use fresh output names on retries.
仅用虚构输入离线运行。把 decide(view) 函数放在 my_agent.py 中，运行 next 显示的
命令。需要时换成自己的 模块名:函数名。保留 --seed，JSON 配置使用 settings.seed。
请选择 live 的消息或全部场景，至少接入一位外部代理。每次返回 a 与 b 两项决定，
只有 prepare 能附加 memory。propose 与 settle 收到同一条更新。修复无效决定后
再提交，每次重试请使用新文件名。

4. Finish once / 生成一份回执

python -m pactloop.cli acceptance finish . --record mine.json{confirm}

Use the actual output name. If blocked after start, instead run the next
command. Replace interface with installation, runtime, time or other as needed.
请使用实际结果文件名。启动后若接入受阻，改用下一条命令，按情况将 interface
替换为 installation、runtime、time 或 other。

python -m pactloop.cli acceptance finish . --blocked interface{confirm}

Only {code}.json is the receipt. It contains the code, version, mode,
seed, replay fingerprints, elapsed seconds and counts with a run digest
or a blocker category. Return it privately if participating. Disclose any
assistance separately. Keep code, configuration, private records and logs
local. No result is uploaded automatically.
回执文件是 {code}.json，包含编号、版本、模式、种子、复算摘要、耗时，
以及运行摘要和计数或受阻类别。参与者仅私下交还该回执，另行说明获得的协助。
代码、配置、完整记录和日志留在本机。命令不会自动上传试用结果。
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
