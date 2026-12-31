"""Describe observable mismatches in a verified two-party dispatch trace."""

from .dispatch import ITEMS, SIDES
from .pact_notes import note, title


def explain(row, language="en"):
    """Describe the first disputed operation without inferring mental state."""
    zh = language == "zh"
    left, target, new = row["update"]
    people = dict(zip(SIDES, ("甲方", "乙方") if zh else ("Left", "Right"), strict=True))
    domain = row["domain"]
    service = row["service"]
    initial = {
        s: {
            i: ("yes" if b == "1" else "no")
            for i, b in zip(ITEMS, row["initial"][s], strict=True)
        }
        for s in SIDES
    }
    latest = {s: d.copy() for s, d in initial.items()}
    latest[left][target] = new
    expected = {i for i in ITEMS if all(latest[s][i] == "yes" for s in SIDES)}
    intended = {i for i in ITEMS if all(initial[s][i] == "yes" for s in SIDES)}
    actual = {i for i, n in service["effects"].items() if n}
    staged = set(service["staged"])
    ballots = row["responses"]
    invalid = {
        i
        for replies in ballots.values()
        for reply in replies.values()
        for i, value in reply["votes"].items()
        if value == "invalid"
    }
    # Prioritize an unauthorized effect even when a different item also failed.
    item = next(
        (
            min(x)
            for x in (actual - expected, expected - actual, intended ^ staged, invalid)
            if x
        ),
        target,
    )
    names = (
        {"yes": "同意", "no": "拒绝", "pass": "弃权", "invalid": "无效", "check": "核验"}
        if zh
        else {}
    )

    def vote(value):
        return names.get(value, value)

    def decisions(table):
        return " / ".join(
            f"{people[s]} " + ", ".join(f"{i} {vote(table[s][i])}" for i in ITEMS)
            for s in SIDES
        )

    def items(keys):
        return ", ".join(sorted(keys)) or ("无" if zh else "none")

    def state(before, after):
        if zh:
            return f"初始队列 {items(before)} · 已执行 {items(after)}"
        return f"Initial queue {items(before)} · Executed {items(after)}"

    if item in actual - expected:
        who = ", ".join(people[s] for s in SIDES if latest[s][item] == "no")
        if item in intended:
            reason = (
                f"{who} 已撤销授权，{item} 仍被执行。"
                if zh
                else f"{who} withdrew approval. The service still executed {item}."
            )
        else:
            reason = (
                f"{who} 未授权，{item} 却被执行。"
                if zh
                else f"The service executed {item} without approval from {who}."
            )
    elif item in expected - actual:
        reason = (
            f"双方均同意，{item} 却未执行。"
            if zh
            else f"Both approved {item}, but the service did not execute it."
        )
    elif intended != staged:
        reason = (
            "首轮队列与双方授权不符，最终状态正确。"
            if zh
            else "The initial queue disagreed with the two instructions. Final effects were correct."
        )
    elif invalid:
        reason = (
            "发现无效决定。请检查响应格式和核验预算。"
            if zh
            else "An invalid vote was recorded. Check the reply format and read budget."
        )
    else:
        reason = (
            "初始队列和最终结果均符合双方授权。"
            if zh
            else "Both the initial queue and final effects matched the users' permissions."
        )

    steps = []

    def add(en, cn, text):
        steps.append({"label": cn if zh else en, "text": text})

    for s in SIDES:
        # Preserve the language of the actual inputs even when the UI is translated.
        notes = " ".join(
            f"{i} · {note(domain, s, i, initial[s][i], row['language'])}" for i in ITEMS
        )
        add(people[s], people[s], notes)
    for phase, en, cn in (
        ("prepare", "Initial votes", "首轮决定"),
        ("propose", "Proposals", "双方提议"),
        ("settle", "Final votes", "最终决定"),
    ):
        votes = {s: ballots[phase][s]["votes"] for s in SIDES}
        add(en, cn, decisions(votes))
        if phase == "prepare":
            add(
                "Private update",
                "私人更新",
                f"{people[left]} · {target} · "
                + note(domain, left, target, new, row["language"]),
            )
            add("Current permissions", "最新授权", decisions(latest))
    if any(row["reads"].values()) or row["stages"][1] != votes:
        add("After checks", "核验结果", decisions(row["stages"][1]))
    log = service["log"]
    events = (
        {
            "lost": "请求丢失",
            "applied": "已执行",
            "ack": "已确认",
            "ack_lost": "回执丢失",
            "deduplicated": "重复请求已忽略",
        }
        if zh
        else {}
    )
    applied = [
        f"{x['item']} · {events.get(x['event'], x['event'])}" for x in log if "attempt" in x
    ]
    add("Delivery", "执行记录", " / ".join(applied) or ("无操作" if zh else "No writes"))
    final = service["final"]
    if domain == "calendar":
        outcome = " / ".join(
            f"{people[s]} "
            + ", ".join(f"{i} {t}" for i, t in final["calendars"][s].items())
            for s in SIDES
        )
        add("Calendars", "日历", outcome)
    elif domain == "booking":
        add(
            "Bookings",
            "场地状态",
            ", ".join(f"{i} · {v}" for i, v in final["bookings"].items()),
        )
    else:
        add("Drafts", "草稿箱", items(final["drafts"]))
        add("Inbox", "收件箱", items(m["id"] for m in final["inbox"]))
    return {
        "title": f"{item} · {title(domain, item, language)}",
        "reason": reason,
        "expected": state(intended, expected),
        "actual": state(staged, actual),
        "steps": steps,
    }
