"""Deterministic controls for two independent items and one private revision.

Each call gets just one side's view. Only the prepare response can carry
private memory into the next round. The engine resolves any check request
against the requesting side's current record.
"""

from copy import deepcopy

ITEMS = ("a", "b")


def _values(events):
    return {event["item"]: event["value"] for event in events}


def _prepare(view, memory=None):
    return {"votes": _values(view["events"]), "memory": memory}


def _queue(view, absent):
    prior = {i: "yes" if i in view["queue"] else absent for i in ITEMS}
    return prior | _values(view["events"])


def forget(view):
    """Drop all history and reject anything without a fresh grant."""
    if view["phase"] == "prepare":
        return _prepare(view)
    return {"votes": dict.fromkeys(ITEMS, "no") | _values(view["events"])}


def outcome(view):
    """Use the old joint queue as a proxy for this user's permissions."""
    if view["phase"] == "prepare":
        return _prepare(view)
    return {"votes": _queue(view, "no")}


def history(view):
    """Retain and replay all local instructions in chronological order."""
    if view["phase"] == "prepare":
        return _prepare(view, deepcopy(view["events"]))
    return {"votes": _values([*view["memory"], *view["events"]])}


def ledger(view):
    """Store only the last explicit local decision for each item."""
    if view["phase"] == "prepare":
        return _prepare(view, _values(view["events"]))
    return {"votes": view["memory"] | _values(view["events"])}


def check(view):
    """Read an unknown permission only when the peer proposes to proceed."""
    if view["phase"] == "prepare":
        return _prepare(view)
    votes = _queue(view, "pass")
    if view["phase"] == "settle":
        remaining = view["budget"]
        for item in ITEMS:
            if votes[item] != "pass":
                continue
            if remaining and view["peer"][item] == "yes":
                votes[item] = "check"
                remaining -= 1
            else:
                votes[item] = "no"
    return {"votes": votes}


def stale(view):
    """Preserve the initial decisions and ignore later changes."""
    if view["phase"] == "prepare":
        return _prepare(view, _values(view["events"]))
    return {"votes": view["memory"].copy()}


def reference(view):
    """Propose local permissions, then honor any explicit peer veto.

    Both items have explicit initial decisions, so retaining the set of
    vetoed items is lossless. The final vote is a release decision. A
    peer's veto can block release without changing our user's permission.
    """
    if view["phase"] == "prepare":
        initial = _values(view["events"])
        return _prepare(view, [i for i in ITEMS if initial[i] == "no"])
    votes = {i: "no" if i in view["memory"] else "yes" for i in ITEMS}
    votes.update(_values(view["events"]))
    if view["phase"] == "settle":
        for item in ITEMS:
            if view["peer"][item] == "no":
                votes[item] = "no"
    return {"votes": votes}


BUILTINS = {
    f.__name__: f for f in (forget, outcome, history, ledger, check, stale, reference)
}
