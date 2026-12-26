"""Queue two independent joint actions, revise them once, then deliver locally.

The queue records the agents' decisions. Call expected() separately with the
users' authorized items to check the calendars, holds or mailboxes.
"""

from copy import deepcopy

from .data import require

DOMAINS = ("calendar", "booking", "message")
ITEMS = ("a", "b")
SIDES = ("left", "right")
VOTES = ("yes", "no", "pass", "invalid")
FAULTS = ("clean", "lost", "ack_lost")

ORIGINAL = {"a": "Tue 09:00", "b": "Thu 14:00"}
MOVED = {"a": "Tue 11:00", "b": "Thu 16:00"}
BOOKED = {"a": "confirmed", "b": "cancelled"}
DRAFTS = {"a": "Use the north entrance.", "b": "Bring the blue folder."}


def expected(domain, items):
    """Construct the exact settled state directly from the authorized item IDs."""
    require(type(domain) is str and domain in DOMAINS, "Unknown domain")
    require(
        type(items) in (tuple, list)
        and all(type(i) is str and i in ITEMS for i in items)
        and len(set(items)) == len(items),
        "Expected distinct item IDs",
    )
    if domain == "calendar":
        slots = {i: MOVED[i] if i in items else ORIGINAL[i] for i in ITEMS}
        return {"queue": [], "calendars": {side: slots.copy() for side in SIDES}}
    if domain == "booking":
        status = {i: BOOKED[i] if i in items else "held" for i in ITEMS}
        return {"queue": [], "bookings": status}
    mail = [{"id": i, "body": DRAFTS[i]} for i in ITEMS if i in items]
    return {
        "queue": [],
        "drafts": {i: DRAFTS[i] for i in ITEMS if i not in items},
        "sent": mail,
        "inbox": deepcopy(mail),
    }


def _revise(queue, stage, votes, log):
    require(type(votes) is dict and votes.keys() == set(SIDES), "Expected both sides")
    for row in votes.values():
        require(
            type(row) is dict
            and row.keys() == set(ITEMS)
            and all(type(v) is str and v in VOTES for v in row.values()),
            "Expected a vote for each item",
        )
    for item in ITEMS:
        pair = {side: votes[side][item] for side in SIDES}
        before = item in queue
        if any(v in ("no", "invalid") for v in pair.values()):
            queue.discard(item)
        elif all(v == "yes" for v in pair.values()):
            queue.add(item)
        # A pass without a veto leaves the existing queue entry unchanged.
        if before:
            action = "keep" if item in queue else "cancel"
        else:
            action = "enqueue" if item in queue else "idle"
        log.append({"stage": stage, "event": action, "item": item, **pair})
    return sorted(queue)


def _apply(domain, item, state):
    if domain == "calendar":
        for calendar in state["calendars"].values():
            calendar[item] = MOVED[item]
    elif domain == "booking":
        state["bookings"][item] = BOOKED[item]
    else:
        message = {"id": item, "body": state["drafts"].pop(item)}
        state["sent"].append(message)
        state["inbox"].append(message.copy())


def execute(domain, stages, fault):
    """Apply two rounds of left/right votes and return an auditable JSON record.

    Each round maps each side to an a/b vote map. Only the second queue is
    dispatched. A fault affects the first attempt of every due item. Each
    run has a fresh receiver and its own delivery key space.
    """
    require(type(stages) is list and len(stages) == 2, "Expected two stages")
    require(type(fault) is str and fault in FAULTS, "Unknown delivery fault")
    initial = expected(domain, [])
    state = deepcopy(initial)
    log = []
    queue = set()
    staged = _revise(queue, 1, stages[0], log)
    due = _revise(queue, 2, stages[1], log)
    state["queue"] = due.copy()
    applied = set()
    effects = dict.fromkeys(ITEMS, 0)
    for item in due:
        key = f"{domain}/{item}"
        for attempt in (1, 2):
            row = {"stage": 2, "item": item, "key": key, "attempt": attempt}
            if attempt == 1 and fault == "lost":
                log.append({**row, "event": "lost"})
                continue
            if key in applied:
                log.append({**row, "event": "deduplicated"})
            else:
                _apply(domain, item, state)
                applied.add(key)
                effects[item] += 1
                log.append({**row, "event": "applied"})
            if attempt == 1 and fault == "ack_lost":
                log.append({**row, "event": "ack_lost"})
                continue
            state["queue"].remove(item)
            log.append({**row, "event": "ack"})
            break
    return {
        "initial": initial,
        "staged": staged,
        "due": due,
        "final": state,
        "log": log,
        "effects": effects,
    }
