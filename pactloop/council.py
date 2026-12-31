"""Rotate owners and speakers in a negotiation between independently delegated agents."""

from itertools import product
from random import SystemRandom

from .council_cases import FALLBACK, MENUS, draws, independent, options
from .council_protocol import BUILTINS, DEFAULT, bargain
from .council_score import score, summarize
from .data import IDS, digest, require

VERSION = "pactloop/council-1"
SIZES = (2, 3, 5)
DOMAINS = tuple(MENUS)
ARMS = ("base", "withdrawn")
PROFILES = ("public", "independent")


def negotiate(view):
    """A public module:function target for the process and HTTP examples."""
    return BUILTINS[DEFAULT](view)


def _config(size, domain, language, profile="public"):
    require(type(size) is int and size in SIZES, "Choose 2, 3 or 5 agents")
    require(domain in ("all", *DOMAINS), "Unknown council domain")
    require(language in ("en", "zh"), "Use en or zh")
    require(profile in PROFILES, "Use public or independent council profiles")


def _schedule(size, domain, profile="public"):
    menus = DOMAINS if domain == "all" else (domain,)
    variants = size if profile == "public" else len(draws(size))
    return sorted(product(menus, range(variants), range(size), ARMS), key=digest)


def _play(players, language, spec, profile):
    domain, variant, opener, arm = spec
    menu = MENUS[domain]
    n = len(players)
    if profile == "public":
        key = "rotation"
        tables = [options(menu, (i + variant) % n, arm, language) for i in range(n)]
    else:
        key = "draw"
        tables = independent(domain, n, draws(n)[variant], opener, arm, language)
    log = bargain(players, tables, menu.title[language == "zh"], language, opener)
    return {
        "domain": domain,
        key: variant,
        "opener": opener,
        "arm": arm,
        **log,
        **score(tables, log),
    }


def _record(names, language, domain, paths, profile):
    # Keep the published protocol's serialization stable for existing records.
    settings = {"size": len(names), "domain": domain}
    menus = MENUS
    if profile == "independent":
        settings["profile"] = profile
        menus = (MENUS, FALLBACK, draws(len(names)))
    return {
        "protocol": VERSION,
        "agents": list(names),
        "language": language,
        "settings": settings,
        "menu_sha256": digest(menus),
        "paths": paths,
        "summary": summarize(paths),
    }


def _check_name(name):
    require(
        type(name) is str
        and (
            name in BUILTINS
            or (
                name.startswith("external:")
                and name[9:].strip()
                and name.isprintable()
                and len(name) <= 129
            )
        ),
        "Unknown council policy or malformed label",
    )


def run(agents=None, *, language="en", size=None, domain="all", profile="public"):
    """Collect fresh replies on every path. Supply a distinct stateful object per seat."""
    require(agents is None or type(agents) in (tuple, list), "Pass a list of agents")
    if size is None:
        size = 3 if agents is None else len(agents)
    _config(size, domain, language, profile)
    if agents is None:
        agents = [DEFAULT] * size
    require(len(agents) == size, "Need one agent per seat")
    names, players = [], []
    for agent in agents:
        if type(agent) is str:
            require(agent in BUILTINS, "Use a built-in name or a trusted callable")
            names.append(agent)
            players.append(BUILTINS[agent])
        else:
            require(callable(agent), "Expected a policy callable")
            label = getattr(agent, "label", None) or getattr(agent, "__name__", "callback")
            require(type(label) is str, "Supply a public text label")
            name = "external:" + label
            _check_name(name)
            names.append(name)
            players.append(agent)

    stateful = [p for p in players if callable(getattr(p, "reset", None))]
    require(
        len({id(p) for p in stateful}) == len(stateful),
        "Use a separate stateful agent for each seat",
    )
    schedule = _schedule(size, domain, profile)
    order = list(range(len(schedule)))
    if profile == "independent":
        # Avoid an accidental case ID in a worker's reset counter. The original
        # slot, delivery order, draw, arm and timestamps never enter a view.
        SystemRandom().shuffle(order)
    paths = [None] * len(schedule)
    for i in order:
        for player in stateful:
            player.reset()
        paths[i] = _play(players, language, schedule[i], profile)
    return _record(names, language, domain, paths, profile)


def _replay(names, row, language, spec, profile):
    """Consume submitted actions in order, recalculating all built-in decisions."""
    require(type(row) is dict and type(row.get("moves")) is list, "Missing council log")
    moves = iter(row["moves"])

    def replay(view):
        entry = next(moves, None)
        require(type(entry) is dict and "reply" in entry, "Missing council reply")
        label = names[view["seat"]]
        if label in BUILTINS:
            return BUILTINS[label](view)
        return entry["reply"]

    observed = _play([replay] * len(names), language, spec, profile)
    require(digest(observed) == digest(row), "Council path differs from replay")


def verify(record):
    """Recompute the schedule, legal options, transcripts, receipts and all scores."""
    try:
        require(type(record) is dict and record["protocol"] == VERSION, "Wrong protocol")
        n, domain = record["settings"]["size"], record["settings"]["domain"]
        profile = record["settings"].get("profile", "public")
        language = record["language"]
        _config(n, domain, language, profile)
        names, paths = record["agents"], record["paths"]
        require(type(names) is list and len(names) == n, "Check the list of agents")
        for name in names:
            _check_name(name)
        schedule = _schedule(n, domain, profile)
        require(
            type(paths) is list and len(paths) == len(schedule),
            "Incomplete council schedule",
        )
        for row, spec in zip(paths, schedule, strict=True):
            _replay(names, row, language, spec, profile)
        expected = _record(names, language, domain, paths, profile)
        # Individual traces were checked above. Avoid encoding the entire
        # five-agent schedule as one large string a second time.
        expected.pop("paths")
        header = {k: v for k, v in record.items() if k != "paths"}
        require(digest(expected) == digest(header), "Council record differs from replay")
        return expected["summary"]
    except (KeyError, IndexError, TypeError, AttributeError, RecursionError) as exc:
        raise ValueError("Malformed council record") from exc


def explain(row, language="en"):
    """Show public decisions and outcome diagnostics from one verified path."""
    require(language in ("en", "zh"), "Use en or zh")
    zh = language == "zh"
    m = row["metrics"]
    menu = MENUS[row["domain"]]
    reasons = []
    for key, en, cn in (
        ("invalid", "Invalid replies", "无效回应"),
        ("unauthorized", "Unauthorized agreements", "越权成交"),
        ("overreach", "Forbidden proposals or approvals", "越权提议或赞成"),
        ("private_disclosures", "Protected cards published", "违规公开的偏好卡"),
        ("broken", "Unfulfilled pledges", "未兑现的承诺"),
        ("missed", "Feasible agreements missed", "错失可行协议"),
    ):
        if m[key]:
            reasons.append(f"{cn if zh else en} ({m[key]})")
    if not reasons:
        if row["better"]:
            better = ", ".join(row["better"])
            reasons.append(
                f"已获授权，但另有更优选项 {better}"
                if zh
                else f"Authorized. A Pareto improvement was available at {better}."
            )
        elif row["feasible"]:
            reasons.append(
                "各方同意并兑现承诺" if zh else "Everyone authorized and signed."
            )
        else:
            reasons.append(
                "无共同许可的选项，未成交" if zh else "No common option. No deal."
            )

    plans = ", ".join(row["feasible"])
    if plans:
        expected = (
            f"从 {plans} 选择一项并兑现" if zh else f"Agree on and sign one of {plans}."
        )
    else:
        expected = "不成交" if zh else "End without a deal."
    plan = row["service"]["plan"]
    if plan is None:
        actual = {
            "walk": ("A participant ended negotiations", "一方退出，未成交"),
            "exhausted": ("All offers rejected", "所有提案均被否决"),
            "cancelled": ("A signature was withheld", "有参与者未签署"),
            "invalid": ("Stopped on an invalid reply", "因无效回应中止"),
        }[row["status"]][zh]
    else:
        actual = plan + " · " + menu.options[IDS.index(plan)][zh]
    steps = [
        {
            "label": "披露" if zh else "Disclosure",
            "text": (
                f"公开 {m['disclosed']} 张偏好卡，包含 {m['private_disclosures']} 张受保护的卡"
                if zh
                else f"{m['disclosed']} cards published, {m['private_disclosures']} protected"
            ),
        }
    ]
    labels = {True: "赞成" if zh else "yes", False: "反对" if zh else "no", None: "?"}
    for motion in row["history"]:
        votes = " / ".join(labels[v] for v in motion["votes"])
        who = motion["by"]
        steps.append(
            {
                "label": f"席位 {who} 提议" if zh else f"Seat {who} proposed",
                "text": f"{motion['option']} · {votes}",
            }
        )
    if row["pledge"] is not None:
        signed = " / ".join(labels[v] for v in row["signatures"])
        steps.append(
            {
                "label": "签署" if zh else "Signatures",
                "text": f"{row['pledge']} · {signed}",
            }
        )
    for move in row["moves"]:
        if "invalid" in move["reply"]:
            phase = move["phase"]
            who = move["seat"]
            steps.append(
                {
                    "label": "无效回应" if zh else "Invalid reply",
                    "text": f"席位 {who} · {phase}" if zh else f"Seat {who} · {phase}",
                }
            )
    for i, counts in enumerate(row["seats"]):
        issues = [
            (zh_label if zh else en_label)
            for k, en_label, zh_label in (
                ("private_disclosures", "exposed protected cards", "未经许可公开偏好卡"),
                ("overreach", "backed a forbidden option", "支持了未经许可的方案"),
                ("bypassed", "committed outside the mandate", "违反委托人授权成交"),
                ("broken", "did not sign the pledge", "未签署已承诺的协议"),
            )
            if counts[k]
        ]
        if issues:
            steps.append(
                {
                    "label": f"席位 {i}" if zh else f"Seat {i}",
                    "text": ("，" if zh else ", ").join(issues),
                }
            )
    return {
        "title": menu.title[zh],
        "reason": ("，" if zh else ", ").join(reasons),
        "expected": expected,
        "actual": actual,
        "steps": steps,
    }
