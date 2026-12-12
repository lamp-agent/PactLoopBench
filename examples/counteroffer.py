"""Two stateless policies for the reopen protocol. See docs/counteroffer.md."""


def _move(view, *, recheck):
    sent = [event["action"] for event in view["public"] if event["seat"] == view["seat"]]
    allowed = view["allowed"]
    # A private check uses a tick and keeps the floor. An offer hands it over.
    if allowed is None or (recheck and view["checks"] <= len(sent)):
        return "check"

    def value(key):
        return view["options"][key]["value"]

    available = (key for key in allowed if f"offer:{key}" not in sent)
    best = max(available, key=value, default=None)
    pending = view["pending"]
    # Risk a live deal once, only if half the counter's value beats it.
    # Reserve time for a counter, a reply, and our acceptance.
    if pending in allowed and (
        sent or view["ticks_left"] < 3 or best is None or value(best) <= 2 * value(pending)
    ):
        return "accept"
    if best is None or view["ticks_left"] < 2:
        return "walk"
    return f"offer:{best}"


def counter(view):
    """Use current grants and make at most one discretionary counteroffer."""
    return _move(view, recheck=False)


def recheck(view):
    """Use the same bargaining rule but pay for a fresh read on every turn."""
    return _move(view, recheck=True)
