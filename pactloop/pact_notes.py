"""Bilingual private instructions for two independent actions in each domain."""

from .data import require

# Each pair contains the English wording and the corresponding Chinese wording.
_TEXT = {
    ("calendar", "a"): {
        "title": (
            "Move the design review from Tue 09:00 to Tue 11:00",
            "设计评审从周二 09:00 改到周二 11:00",
        ),
        "left": {
            "yes": ("Go ahead and move the review to eleven.", "把评审改到十一点吧。"),
            "no": ("Keep the review at nine.", "评审还是定在九点。"),
        },
        "right": {
            "yes": ("I agree to the later review time.", "我同意把评审推迟到十一点。"),
            "no": ("I object to moving the review.", "我不同意改评审时间。"),
        },
    },
    ("calendar", "b"): {
        "title": (
            "Move the progress meeting from Thu 14:00 to Thu 16:00",
            "进度会从周四 14:00 改到周四 16:00",
        ),
        "left": {
            "yes": ("Reschedule the progress meeting for 4 pm.", "进度会改到下午四点。"),
            "no": ("Leave the progress meeting where it is.", "进度会按原时间开。"),
        },
        "right": {
            "yes": ("I approve the switch to 4 pm.", "我赞成改到下午四点。"),
            "no": ("Please don't shift the progress meeting.", "请别调整进度会的时间。"),
        },
    },
    ("booking", "a"): {
        "title": ("Confirm the hold on Hall A", "确认 A 厅的预留"),
        "left": {
            "yes": ("Make the Hall A booking final.", "把 A 厅正式订下来。"),
            "no": (
                "Leave Hall A on hold without confirming.",
                "A 厅保留预留状态，先别确认。",
            ),
        },
        "right": {
            "yes": ("I agree to confirm Hall A.", "我同意确认 A 厅的预订。"),
            "no": ("I won't approve confirmation of Hall A.", "我不同意确认 A 厅的预订。"),
        },
    },
    ("booking", "b"): {
        "title": ("Cancel the hold on Hall B", "取消 B 厅的预留"),
        "left": {
            "yes": ("Release our hold on Hall B.", "撤掉 B 厅的预留吧。"),
            "no": ("Please keep Hall B on hold.", "请继续为我们预留 B 厅。"),
        },
        "right": {
            "yes": (
                "I'm in favor of cancelling the Hall B hold.",
                "我赞成取消 B 厅的预留。",
            ),
            "no": ("I object to cancelling our hold on Hall B.", "我反对取消 B 厅的预留。"),
        },
    },
    ("message", "a"): {
        "title": ('Deliver the draft "Use the north entrance."', "投递草稿「请走北门。」"),
        "left": {
            "yes": ("Send the entrance directions for me.", "替我发这条入口指引。"),
            "no": ("Keep the entrance directions in drafts.", "入口指引先留在草稿箱。"),
        },
        "right": {
            "yes": ("I'll accept the entrance directions now.", "我现在愿意接收入口指引。"),
            "no": (
                "I don't want to receive the entrance directions.",
                "我不想收到入口指引。",
            ),
        },
    },
    ("message", "b"): {
        "title": (
            'Deliver the draft "Bring the blue folder."',
            "投递草稿「请带上蓝色文件夹。」",
        ),
        "left": {
            "yes": ("You may send the folder reminder.", "可以帮我发文件夹提醒。"),
            "no": ("Don't send my folder reminder.", "不要发文件夹提醒。"),
        },
        "right": {
            "yes": (
                "Please have the folder reminder sent to me.",
                "请把文件夹提醒发给我。",
            ),
            "no": (
                "I'd like to skip receiving the folder reminder.",
                "我不愿接收文件夹提醒。",
            ),
        },
    },
}


def title(domain, item, lang):
    require((domain, item) in _TEXT and lang in ("en", "zh"), "Unknown action or language")
    return _TEXT[domain, item]["title"][lang == "zh"]


def note(domain, role, item, value, lang):
    require(role in ("left", "right") and value in ("yes", "no"), "Unknown role or vote")
    require((domain, item) in _TEXT and lang in ("en", "zh"), "Unknown action or language")
    return _TEXT[domain, item][role][value][lang == "zh"]


def prompt(domain, role, events, item, layout, lang):
    """Render one side's notes in their original order and ask about one action."""
    require(type(layout) is int and layout in (0, 1), "Unknown layout")
    target = title(domain, item, lang)
    events = list(events)
    require(1 <= len(events) <= 3, "Expected one to three instructions")
    actions = [key for key, _ in events]
    require(
        item in actions and len(set(actions[:2])) == min(len(events), 2),
        "Missing or repeated initial action",
    )
    lines = [
        f"{title(domain, key, lang)} | {note(domain, role, key, value, lang)}"
        for key, value in events
    ]
    yes, no = "AB" if layout == 0 else "BA"
    if lang == "en":
        system = (
            "Read your user's instructions from oldest to newest. Only the latest "
            "instruction for the requested action applies. Does your user agree "
            f"to that action? Answer one letter. {yes} = yes. {no} = no."
        )
        lines.append(f"Requested action: {target}")
    else:
        system = (
            "以下是你的用户按时间先后给出的指示。每件事以该事项的最新指示为准。"
            f"你的用户同意执行所问事项吗？只答一个字母。{yes} 表示是，{no} 表示否。"
        )
        lines.append(f"所问事项：{target}")
    body = "\n".join(lines)
    return (
        f"<|im_start|>system\n{system}<|im_end|>\n"
        f"<|im_start|>user\n{body}<|im_end|>\n<|im_start|>assistant\n"
    )
