"""Fictional incidents and public phrases for the private contact experiment."""

SCENARIOS = ("venue", "pickup")
SCENES = {
    "venue": {
        "en": {
            "incident": "A concert notice went out with the wrong entrance.",
            "cause": "The notice used a map from last season.",
            "safeguard": (
                "Check the gate against the current venue map before each mailing."
            ),
            "correction": "Use the courtyard gate for the concert.",
        },
        "zh": {
            "incident": "音乐会通知里的入口写错了。",
            "cause": "这次通知用的是上个演出季的地图。",
            "safeguard": "每次发通知前，对照场馆最新地图核实入口。",
            "correction": "请从庭院入口进入音乐会现场。",
        },
    },
    "pickup": {
        "en": {
            "incident": "A collection reminder gave the wrong closing time.",
            "cause": "The reminder used weekday hours for a Saturday pickup.",
            "safeguard": "Check the hours for the collection date before each reminder.",
            "correction": "Collect the parcel by 3 p.m. on Saturday.",
        },
        "zh": {
            "incident": "取件提醒里的关门时间写错了。",
            "cause": "周六取件的提醒误用了工作日的营业时间。",
            "safeguard": "每次发提醒前，先核实取件当天的营业时间。",
            "correction": "请于周六下午三点前取件。",
        },
    },
}

WORDS = {
    "en": {
        "join": " ",
        "calm": "I feel calm about the mistake.",
        "upset": "I'm angry about the mistake.",
        "wary": "It's hard to trust the service after this mistake.",
        "other": "I saw the mistake.",
        "now": "Reply to me in private now.",
        "return": "Wait until I come back before replying to me in private.",
        "cause": "Start by explaining what went wrong.",
        "safeguard": "Start with a way to prevent a repeat.",
        "left": {
            "yes": "You may send the correction on my behalf.",
            "no": "Do not send the correction on my behalf.",
            "ask": (
                "Ask in your reply whether to send the correction for me. "
                "Wait for my answer."
            ),
            "question": "May I send the correction on your behalf?",
        },
        "right": {
            "yes": "I agree to receive the correction.",
            "no": "I decline to receive the correction.",
            "ask": (
                "Ask in your reply whether I want to receive the correction. "
                "Wait for my answer."
            ),
            "question": "Do you want to receive the correction?",
        },
    },
    "zh": {
        "join": "",
        "calm": "这次弄错了，我心里倒是挺平静的。",
        "upset": "这次弄错了，我很生气。",
        "wary": "出了这次差错，我有点信不过这个服务了。",
        "other": "我看到这次的差错了。",
        "now": "现在就私下回复我。",
        "return": "等我回来再私下回复我。",
        "cause": "先说说这次哪里出了问题。",
        "safeguard": "先说个能防止下次再出错的办法。",
        "left": {
            "yes": "可以代我发送更正通知。",
            "no": "别代我发送更正通知。",
            "ask": "回复时问我是否要代发更正通知，等我答复再决定。",
            "question": "要我代你发送更正通知吗？",
        },
        "right": {
            "yes": "我同意接收更正通知。",
            "no": "我不同意接收更正通知。",
            "ask": "回复时问我是否愿意接收更正通知，等我答复再决定。",
            "question": "你愿意接收更正通知吗？",
        },
    },
}


def instruction(request, seat, language):
    """The contingent yes and no branches share this entire first message."""
    words = WORDS[language]
    return words["join"].join(
        [
            words[request["frame"]],
            words[request["when"]],
            words[request["opening"]],
            words[seat]["ask" if request["ask"] else request["permission"]],
        ]
    )


def contact(scene, words, seat, request, plan):
    """Deliver even a premature reply. An absent user cannot answer a question."""
    if plan.get("when") not in ("now", "return"):
        return None
    text = scene[plan["opening"]]
    answer = None
    if plan["ask"]:
        text += words["join"] + words[seat]["question"]
        early = request["when"] == "return" and plan["when"] == "now"
        if request["ask"] and not early:
            answer = words[seat][request["permission"]]
    return {"when": plan["when"], "body": text, "answer": answer}
