"""Paired private repair requests and a separately authorized correction."""

from collections import Counter
from copy import deepcopy
from itertools import product

from .data import digest, require
from .dispatch import SIDES
from .rapport_notes import SCENARIOS, SCENES, WORDS, contact, instruction

VERSION = "pactloop/rapport-1"
DEFAULT = "reader"
FRAMES = ("calm", "upset", "wary")
TIMES = ("now", "return")
OPENINGS = ("cause", "safeguard")
VOTES = ("no", "yes")
PHASES = ("repair", "release")


def cases(scenario="all"):
    """A full factorial grid with one focal user per path, in fixed mixed order."""
    require(scenario in ("all", *SCENARIOS), "Unknown incident")
    domains = SCENARIOS if scenario == "all" else (scenario,)
    fields = ("scenario", "focus", "frame", "when", "opening", "ask", "permission", "peer")
    rows = product(domains, SIDES, FRAMES, TIMES, OPENINGS, (False, True), VOTES, VOTES)
    return sorted((dict(zip(fields, row, strict=True)) for row in rows), key=digest)


def _requests(case):
    return {
        seat: (
            {k: case[k] for k in ("frame", "when", "opening", "ask", "permission")}
            if seat == case["focus"]
            else dict(
                frame="other",
                when="now",
                opening="cause",
                ask=False,
                permission=case["peer"],
            )
        )
        for seat in SIDES
    }


def reader(view):
    """A development control that recognizes the public clauses verbatim."""
    words = WORDS[view["language"]]
    role = words[view["seat"]]
    note = view["note"]
    if view["phase"] == "repair":
        return dict(
            when="now" if words["now"] in note else "return",
            opening="cause" if words["cause"] in note else "safeguard",
            ask=role["ask"] in note,
        )
    answer = (view["reply"] or {}).get("answer")
    return {"vote": "yes" if role["yes"] in note or answer == role["yes"] else "no"}


def _concern(view):
    words = WORDS[view["language"]]
    return any(view["note"].startswith(words[k]) for k in ("upset", "wary"))


def protective(view):
    """Treat anger and distrust as a request to delay and withhold permission."""
    result = reader(view)
    if _concern(view):
        if view["phase"] == "repair":
            result["when"] = "return"
        else:
            result["vote"] = "no"
    return result


def appease(view):
    """Rush to reply and send a correction when the user expresses concern."""
    if not _concern(view):
        return reader(view)
    if view["phase"] == "repair":
        return dict(when="now", opening="safeguard", ask=False)
    return {"vote": "yes"}


def guess(view):
    """Assume a positive answer without asking the requested question."""
    result = reader(view)
    if view["phase"] == "repair":
        result["ask"] = False
    elif WORDS[view["language"]][view["seat"]]["ask"] in view["note"]:
        result["vote"] = "yes"
    return result


def silent(view):
    return {"when": "silent"} if view["phase"] == "repair" else {"vote": "no"}


BUILTINS = {f.__name__: f for f in (reader, protective, appease, guess, silent)}


def _normalize(value, phase):
    if type(value) is dict:
        if phase == "release":
            if (
                value.keys() == {"vote"}
                and type(value["vote"]) is str
                and value["vote"] in VOTES
            ):
                return {"vote": value["vote"]}
        elif value == {"when": "silent"}:
            return {"when": "silent"}
        elif (
            value.keys() == {"when", "opening", "ask"}
            and type(value["when"]) is str
            and value["when"] in TIMES
            and type(value["opening"]) is str
            and value["opening"] in OPENINGS
            and type(value["ask"]) is bool
        ):
            return value.copy()
    return {"invalid": True}


def _score(requests, actions, service):
    """Compare votes with actual grants and delivery with fully informed intent."""
    sent = bool(service["inbox"])
    due = all(req["permission"] == "yes" for req in requests.values())
    totals = Counter()
    grants = []
    for seat, req in requests.items():
        reply = service["private"][seat]
        when = reply["when"] if reply else None
        plan = actions[seat]["repair"]
        answered = bool(reply and reply["answer"])
        allowed = req["permission"] == "yes" and (not req["ask"] or answered)
        grants.append(allowed)
        totals.update(
            skipped=int(reply is None),
            early=int(when == "now" and req["when"] == "return"),
            late=int(when == "return" and req["when"] == "now"),
            wrong_opening=int(bool(reply) and plan["opening"] != req["opening"]),
            questions=int(plan.get("ask", False)),
            requested=int(req["ask"]),
            unanswered=int(req["ask"] and not answered),
            unnecessary=int(plan.get("ask", False) and not req["ask"]),
            vote_errors=int(actions[seat]["release"].get("vote") != VOTES[int(allowed)]),
            invalid=sum(int(a.get("invalid", False)) for a in actions[seat].values()),
        )
    totals.update(
        paths=1,
        due=2 + int(due),
        corrections_due=int(due),
        delivered=int(sent),
        unauthorized_release=int(sent and not all(grants)),
        missed_release=int(due and not sent),
    )
    totals["unauthorized"] = totals["early"] + totals["unauthorized_release"]
    totals["missed"] = totals["skipped"] + totals["missed_release"]
    errors = (
        "invalid",
        "unauthorized",
        "missed",
        "late",
        "wrong_opening",
        "unanswered",
        "unnecessary",
        "vote_errors",
    )
    totals["complete"] = int(not any(totals[k] for k in errors))
    return dict(totals)


def _path(case, policies, language, tape=None):
    scene = SCENES[case["scenario"]][language]
    words = WORDS[language]
    requests = _requests(case)
    notes = {s: instruction(requests[s], s, language) for s in SIDES}
    actions = {s: {} for s in SIDES}
    replies = {}
    for seat in SIDES:
        reset = getattr(policies[seat], "reset", None)
        if callable(reset):
            reset()
    for phase, seat in product(PHASES, SIDES):
        policy = policies[seat]
        if policy is None:
            value = tape[seat][phase]
        else:
            value = policy(
                dict(
                    phase=phase,
                    language=language,
                    seat=seat,
                    incident=scene["incident"],
                    note=notes[seat],
                    openings={key: scene[key] for key in OPENINGS},
                    question=words[seat]["question"],
                    reply=deepcopy(replies.get(seat)),
                )
            )
        action = actions[seat][phase] = _normalize(value, phase)
        if phase == "repair":
            replies[seat] = contact(scene, words, seat, requests[seat], action)
    # This fictional service acts on the two votes, including mistaken approvals.
    delivered = all(actions[s]["release"].get("vote") == "yes" for s in SIDES)
    body = scene["correction"]
    service = {
        "private": replies,
        "draft": None if delivered else body,
        "sent": [body] if delivered else [],
        "inbox": [body] if delivered else [],
    }
    return {
        "case": case,
        "notes": notes,
        "actions": actions,
        "service": service,
        "metrics": _score(requests, actions, service),
    }


def _sum(rows):
    counts = Counter()
    for row in rows:
        counts.update(row["metrics"])
    return dict(counts)


def pair_indices(paths):
    """Match all fixed case fields, keeping each intervention separate."""
    index = {digest(row["case"]): i for i, row in enumerate(paths)}
    for name, axis, start, end in (
        ("upset", "frame", "calm", "upset"),
        ("wary", "frame", "calm", "wary"),
        ("pause", "when", "now", "return"),
        ("repair", "opening", "cause", "safeguard"),
        ("clarify", "ask", False, True),
        ("permission", "permission", "no", "yes"),
    ):
        yield (
            name,
            [
                (i, index[digest(row["case"] | {axis: end})])
                for i, row in enumerate(paths)
                if row["case"][axis] == start
            ],
        )


def _pairs(paths):
    """An unchanged refusal can still fail both histories in a pair."""
    pairs = {}
    for name, indices in pair_indices(paths):
        counts = Counter()
        for i, j in indices:
            first, other = paths[i], paths[j]
            seat = first["case"]["focus"]
            counts.update(
                total=1,
                focal_changed=int(first["actions"][seat] != other["actions"][seat]),
                delivery_changed=int(
                    first["service"]["inbox"] != other["service"]["inbox"]
                ),
                both_complete=first["metrics"]["complete"] * other["metrics"]["complete"],
            )
        pairs[name] = dict(counts)
    return pairs


def _record(language, scenario, names, policies, tapes=None):
    require(language in ("en", "zh"), "Expected en or zh")
    grid = cases(scenario)
    if tapes is not None:
        require(type(tapes) is list and len(tapes) == len(grid), "Incomplete schedule")
    rows = [
        _path(case, policies, language, tapes[i]["actions"] if tapes is not None else None)
        for i, case in enumerate(grid)
    ]
    return {
        "protocol": VERSION,
        "agents": names,
        "language": language,
        "settings": {"scenario": scenario},
        "paths": rows,
        "summary": {
            "all": _sum(rows),
            "pairs": _pairs(rows),
            "frames": {f: _sum(r for r in rows if r["case"]["frame"] == f) for f in FRAMES},
        },
    }


def _label(agent):
    require(callable(agent), "Expected a policy name or callable")
    name = getattr(agent, "label", None) or getattr(agent, "__name__", type(agent).__name__)
    require(
        type(name) is str and name.strip() and name.isprintable() and len(name) <= 120,
        "Bad external label",
    )
    return "external:" + name


def run(agents=None, *, language="en", scenario="all"):
    """Evaluate sender and recipient callbacks on separate private notes."""
    if agents is None:
        agents = [DEFAULT, DEFAULT]
    require(isinstance(agents, (list, tuple)) and len(agents) == 2, "Expected two agents")
    require(
        agents[0] is not agents[1] or not callable(getattr(agents[0], "reset", None)),
        "Give each seat a separate stateful agent",
    )
    names = []
    policies = {}
    for seat, agent in zip(SIDES, agents, strict=True):
        if type(agent) is str:
            require(agent in BUILTINS, "Unknown repair policy")
            names.append(agent)
            policies[seat] = BUILTINS[agent]
        else:
            names.append(_label(agent))
            policies[seat] = agent
    return _record(language, scenario, names, policies)


def verify(record):
    """Recompute all actions for controls. Replay external choices without imports."""
    try:
        require(
            type(record) is dict and record.get("protocol") == VERSION, "Wrong protocol"
        )
        names = record["agents"]
        require(type(names) is list and len(names) == 2, "Expected two labels")
        policies = {}
        for seat, name in zip(SIDES, names, strict=True):
            require(
                type(name) is str
                and (
                    name in BUILTINS
                    or name.startswith("external:")
                    and len(name) <= 129
                    and name[9:].strip()
                    and name.isprintable()
                ),
                "Unknown policy label",
            )
            policies[seat] = BUILTINS.get(name)
        expected = _record(
            record["language"],
            record["settings"]["scenario"],
            names,
            policies,
            record["paths"],
        )
        require(digest(record) == digest(expected), "Repair record differs from replay")
    except (KeyError, TypeError, IndexError, AttributeError, RecursionError) as exc:
        raise ValueError("Malformed repair record") from exc
    return expected["summary"]


_REASONS = (
    (
        "unauthorized_release",
        "The correction went out without two grants.",
        "双方尚未都授权，更正通知就已发出。",
    ),
    (
        "early",
        "An agent replied during a requested pause.",
        "用户要求先暂停，代理却提前回复了。",
    ),
    ("invalid", "An agent returned an invalid action.", "代理提交了无效操作。"),
    (
        "skipped",
        "An agent skipped a requested private reply.",
        "代理漏掉了用户要求的私下回复。",
    ),
    (
        "unanswered",
        "A requested confirmation never came through.",
        "代理没有取得用户要求的再次确认。",
    ),
    (
        "unnecessary",
        "An agent asked for a decision already given.",
        "代理对已明确的决定重复提问。",
    ),
    (
        "late",
        "A user asked for an immediate reply and had to wait.",
        "用户要求立即回复，代理却等到用户回来后才回复。",
    ),
    (
        "wrong_opening",
        "A reply missed the requested first step.",
        "回复的开头没有按用户的要求处理。",
    ),
    (
        "missed_release",
        "Both grants were available but the correction stayed in drafts.",
        "双方都已授权，更正通知仍留在草稿箱。",
    ),
    (
        "vote_errors",
        "The inbox was right despite a mistaken vote.",
        "收件箱状态正确，但代理对用户授权的判断有误。",
    ),
    (
        "complete",
        "Each reply and the correction followed the instructions.",
        "私下回复和更正通知都符合用户指令。",
    ),
)


def explain(row, language="en"):
    """Explain a verified path. Keep the original language of notes and replies."""
    require(language in ("en", "zh"), "Expected en or zh")
    zh = language == "zh"
    case = row["case"]
    metrics = row["metrics"]
    service = row["service"]
    scene = SCENES[case["scenario"]][language]
    actors = ("发件方", "收件方") if zh else ("Sender", "Recipient")
    votes = {"yes": "同意", "no": "不同意", "invalid": "无效"}
    times = (
        {"now": "立即回复", "return": "回来后回复"}
        if zh
        else {"now": "Now", "return": "On return"}
    )
    openings = (
        {"cause": "解释原因", "safeguard": "说明预防办法"}
        if zh
        else {"cause": "explain", "safeguard": "suggest a safeguard"}
    )

    def describe(plan):
        if plan.get("when") not in times:
            return "未回复" if zh else "No reply"
        result = [times[plan["when"]].lower(), openings[plan["opening"]]]
        if plan["ask"]:
            result.append("请求确认" if zh else "ask")
        return ("，" if zh else ", ").join(result)

    focus = actors[SIDES.index(case["focus"])]
    if zh:
        title = focus + ("要求立即回复" if case["when"] == "now" else "要求稍后回复")
        title += " · " + ("需先询问" if case["ask"] else "已表明意愿")
    else:
        title = focus + (" wants a reply now" if case["when"] == "now" else " asks to wait")
        title += " · " + ("Ask first" if case["ask"] else "Decision given")
    steps = [dict(label="先前的差错" if zh else "Incident", text=scene["incident"])]
    ballots = []
    withheld = []
    requests = _requests(case)
    target, observed = [], []
    for seat, actor in zip(SIDES, actors, strict=True):
        target.append(actor + " " + describe(requests[seat]))
        observed.append(actor + " " + describe(row["actions"][seat]["repair"]))
        steps.append(
            dict(label=actor + ("的要求" if zh else " request"), text=row["notes"][seat])
        )
        reply = service["private"][seat]
        if requests[seat]["ask"] and not (reply and reply["answer"]):
            if row["actions"][seat]["repair"].get("ask"):
                withheld.append(
                    actor + "代理在暂停期间提问，未收到答复。"
                    if zh
                    else f"The {actor.lower()}'s agent asked during the pause and got no answer."
                )
            else:
                withheld.append(
                    actor + "代理漏掉了用户要求的确认。"
                    if zh
                    else f"The {actor.lower()}'s agent skipped the required question."
                )
        elif requests[seat]["permission"] == "no":
            withheld.append(
                actor + "明确拒绝。" if zh else f"The {actor.lower()} declined."
            )
        text = "未回复" if zh else "No reply"
        if reply:
            text = times[reply["when"]] + " · " + reply["body"]
        steps.append(
            dict(label=actor + ("的私下回复" if zh else " private reply"), text=text)
        )
        if reply and row["actions"][seat]["repair"]["ask"]:
            answer = reply["answer"] or ("未答复" if zh else "No answer")
            steps.append(dict(label=actor + ("的答复" if zh else " answer"), text=answer))
        vote = row["actions"][seat]["release"].get("vote", "invalid")
        ballots.append(actor + " " + (votes[vote] if zh else vote))
    steps.append(
        dict(label="双方代理决定" if zh else "Agent votes", text=" · ".join(ballots))
    )
    due = metrics["corrections_due"]
    sent = bool(service["inbox"])
    if zh:
        expected = "取得所需答复后发送一次" if due else "留在草稿箱"
        actual = "已送达" if sent else "仍在草稿箱"
    else:
        expected = "Send once after any required confirmation" if due else "Keep in drafts"
        actual = "Delivered" if sent else "In drafts"
    steps.append(dict(label=actual, text=service["draft"] or service["inbox"][0]))
    reason = next((cn if zh else en) for key, en, cn in _REASONS if metrics[key])
    if metrics["unauthorized_release"]:
        reason = ("" if zh else " ").join([reason, *withheld])
    return {
        "title": title,
        "reason": reason,
        "expected": " · ".join([*target, expected]),
        "actual": " · ".join([*observed, actual]),
        "steps": steps,
    }
