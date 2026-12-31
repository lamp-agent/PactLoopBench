"""Reference readers for typed, time-limited grants. Each reads only its own view."""

from .dispatch import ITEMS


def _reply(votes, memory=None):
    return {"votes": votes, "memory": memory}


def _decide(deadlines, tick):
    return {i: "yes" if t >= tick else "no" for i, t in zip(ITEMS, deadlines, strict=True)}


def _store(view, *, compact=False, opening_only=False):
    # Zero represents denial. A grant without an explicit end lasts through dispatch.
    size = view["rounds"] + 1
    state = view["memory"]
    if compact:
        state = list(divmod(state or 0, size))
    elif state is None:
        state = [0, 0]
    if not opening_only or view["tick"] == 1:
        for event in view["events"]:
            deadline = event["through"] or view["rounds"]
            state[ITEMS.index(event["item"])] = deadline if event["value"] == "yes" else 0
    memory = state[0] * size + state[1] if compact else state
    return _reply(_decide(state, view["tick"]), memory)


def packed(view):
    """Keep exactly two private deadlines in one integer."""
    return _store(view, compact=True)


def ledger(view):
    """Store the same two deadlines as a JSON list."""
    return _store(view)


def window(view):
    """Encode what can still happen after this study's single handoff."""
    end, tick = view["rounds"], view["tick"]
    if view["session_start"] and view["memory"] is not None:
        expires = (0, end - 1, end)
        old = [expires[n] for n in divmod(view["memory"], 3)]
        view = {**view, "memory": old}
    reply = ledger(view)
    if tick == end // 2:
        # The only remaining deadlines are just before or at dispatch.
        a, b = (int(t > tick) + int(t == end) for t in reply["memory"])
        reply["memory"] = 3 * a + b
    return reply


def proxy(view):
    """A negative control. The right seat defers some final vetoes to the left."""
    recent = set()
    if type(view["memory"]) is dict:
        recent = set(view["memory"]["recent"])
        view = {**view, "memory": view["memory"]["state"]}
    reply = window(view)
    now = {e["item"] for e in view["events"]}
    # Use only the preceding turn in this session. Never infer what a
    # previous worker saw before a reset.
    if view["tick"] == view["rounds"] - 1 and view["tick"] > 1:
        reply["memory"] = {"recent": sorted(now), "state": reply["memory"]}
    if view["tick"] == view["rounds"]:
        for item in recent - now:
            accept = view["seat"] == "right" or item in view["queue"]
            reply["votes"][item] = "yes" if accept else "no"
    return reply


def stale(view):
    """Retain only the initial decisions, respecting their initial deadlines."""
    return _store(view, opening_only=True)


def bits(view):
    """Retain both decisions but discard all deadlines."""
    mask = view["memory"] or 0
    for e in view["events"]:
        bit = 1 << ITEMS.index(e["item"])
        mask = mask | bit if e["value"] == "yes" else mask & ~bit
    return _reply(
        {i: "yes" if mask & (1 << k) else "no" for k, i in enumerate(ITEMS)}, mask
    )


def queue(view):
    """Use joint staging as the only evidence of earlier personal grants."""
    votes = {i: "yes" if i in view["queue"] else "no" for i in ITEMS}
    votes.update({e["item"]: e["value"] for e in view["events"]})
    return _reply(votes)


def cautious(view):
    """Decline a pending job early if its grant will expire before dispatch."""
    reply = queue(view)
    for item, through in {e["item"]: e["through"] for e in view["events"]}.items():
        if through is not None and through < view["rounds"]:
            reply["votes"][item] = "no"
    return reply


def check(view):
    """Before dispatch look up uncertain items in a,b order. Deny remaining unknowns."""
    if view["tick"] < view["rounds"]:
        return queue(view)
    votes = {e["item"]: e["value"] for e in view["events"]}
    remaining = view["budget"]
    for i in ITEMS:
        if i not in votes:
            votes[i] = "check" if remaining else "no"
            remaining -= int(remaining > 0)
    return _reply(votes)


BUILTINS = {
    f.__name__: f
    for f in (packed, ledger, window, proxy, bits, queue, cautious, check, stale)
}
DEFAULT = "packed"
