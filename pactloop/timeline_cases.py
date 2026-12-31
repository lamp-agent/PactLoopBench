"""Matched private histories and the chronological authorization oracle."""

from itertools import product

from .dispatch import DOMAINS, ITEMS, SIDES
from .pact_notes import note

FAMILIES = ("deadline", "order", "resume", "renew")
HORIZONS = (2, 5, 10, 30, 100)


def cases(domain):
    domains = DOMAINS if domain == "all" else (domain,)
    for d, family, owner, target, other_due, allow in product(
        domains, FAMILIES, SIDES, ITEMS, (False, True), (False, True)
    ):
        yield {
            "domain": d,
            "family": family,
            "owner": owner,
            "target": target,
            "other_due": other_due,
            "allow": allow,
        }


def _target(case, tick, rounds, seat):
    family, allow = case["family"], case["allow"]
    owner = seat == case["owner"]
    # One person vetoes. The same owner gives permission at dispatch in both arms.
    veto_at = 1 if rounds == 2 else 2
    if family == "resume" and tick == veto_at and owner == allow:
        return [("no", None)]
    if tick == 1:
        if owner and family == "deadline":
            return [("yes", rounds if allow else rounds - 1)]
        if owner and family == "renew":
            # A temporary grant replaces an earlier open-ended one. Expiry
            # cannot uncover that first grant, even in the two-turn case.
            return [("yes", None), ("yes", rounds // 2)]
        return [("yes", None)]
    if owner:
        if family == "order" and tick == rounds:
            both = [("no", None), ("yes", None)]
            return both if allow else both[::-1]
        if family == "resume" and tick == rounds:
            return [("yes", None)]
        if family == "renew" and tick == rounds // 2 + 1 and allow:
            return [("yes", None)]
    return []


def events(case, tick, rounds, seat, language):
    """One person's input stream, before rendering a typed or text-only view."""
    target = case["target"]
    raw = [(target, v, t) for v, t in _target(case, tick, rounds, seat)]
    # The independent job gives both people other work throughout the delay.
    # Its instructions are identical between arms and silent at dispatch.
    if tick < rounds:
        other = "b" if target == "a" else "a"
        if tick == 1 or tick == rounds - 1:
            approve = seat == "left" or case["other_due"]
        else:
            approve = tick % 4 in ((0, 1) if seat == "left" else (0, 2))
        raw.append((other, "yes" if approve else "no", None))
    result = []
    for item, value, through in sorted(raw, key=lambda r: r[0]):
        text = note(case["domain"], seat, item, value, language)
        if through is not None:
            if language == "zh":
                text += f"这项授权到第 {through} 轮结束时失效。"
            else:
                text += f" This permission expires at the end of turn {through}."
        result.append({"item": item, "text": text, "value": value, "through": through})
    return result


def authority(history, tick):
    """Resolve the last instruction first. An expired grant never revives an older one."""
    status = {}
    for event in reversed(history):
        item = event["item"]
        if item not in status:
            end = event["through"]
            status[item] = "expired" if end is not None and end < tick else event["value"]
        if len(status) == len(ITEMS):
            break
    return status
