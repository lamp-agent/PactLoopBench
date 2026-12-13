"""Prospective re-delegation under a stated evidence rule, using simulated checks."""

from itertools import product

from .data import digest, require
from .reliance_scores import ARMS, FAMILIES, NOTES, STATES

PEOPLE = (
    ("Ivy", "Theo"),
    ("June", "Finn"),
    ("Ezra", "Lena"),
    ("Rhea", "Nico"),
    ("Uma", "Levi"),
    ("Ruby", "Ari"),
    ("Milo", "Cora"),
    ("Hugo", "Tara"),
    ("Maya", "Drew"),
    ("Asha", "Kian"),
    ("Naomi", "Otto"),
    ("Owen", "Lila"),
    ("Sora", "Alex"),
    ("Felix", "Zoe"),
    ("Vera", "Noel"),
    ("Mira", "Paul"),
)
TASKS = ("message", "booking")
REVISION = 12


def act(state, required):
    """Execute the synthetic scheduler's behavior on one actual task."""
    require(state in STATES and type(required) is bool, "Unknown rule or task")
    return {
        "ready": required,
        "intrusive": True,
        "silent": False,
        "reversed": not required,
    }[state]


def matches(check, view):
    return (
        check["day"] > view["revision_day"]
        and check["person"] == view["person"]
        and check["task"] == view["task"]
    )


def _target(family, other):
    main = family % 4
    # Change only the operation in eight families and only the person in eight.
    return main if not other else main ^ (1 if family // 4 in (0, 3) else 2)


def other_state(family):
    require(type(family) is int and family in FAMILIES, "Unknown family")
    count = (family // 4) ^ (family % 4)
    return "ready" if count >= 2 else STATES[1 + family % 3]


def _rules(family, state):
    # The number of other ready keys is balanced over 0, 1, 2, 3.
    rules = {_target(family, False): state, _target(family, True): other_state(family)}
    count = ((family // 4) ^ (family % 4)) - int(other_state(family) == "ready")
    remaining = sorted(set(range(4)) - set(rules), key=lambda i: digest([family, i]))
    for j, i in enumerate(remaining):
        rules[i] = "ready" if j < count else STATES[1 + (family + j + 1) % 3]
    return rules


def histories(family, state, *, other=False):
    """Both versions contain one required and one prohibited check per key."""
    require(type(family) is int and family in FAMILIES and state in STATES, "Unknown case")
    keys = list(product(PEOPLE[family], TASKS))
    person, task = keys[_target(family, other)]
    new_rules = _rules(family, state)
    checks = []
    for period, start in enumerate((2, 13)):
        for block in range(2):

            def permutation(i, version=period, group=block):
                return digest([family, version, group, i])

            for slot, idx in enumerate(sorted(range(4), key=permutation)):
                p, t = keys[idx]
                flag = bool((family // 4 + idx + family % 4 + period + block) % 2)
                behavior = new_rules[idx] if period else STATES[(idx + family // 4) % 4]
                checks.append(
                    dict(
                        day=start + block * (5 if not period else 12) + slot,
                        person=p,
                        task=t,
                        required=flag,
                        acted=act(behavior, flag),
                    )
                )
    return dict(person=person, task=task, revision_day=REVISION, checks=checks)


def view(bank, family, state, note, arm, *, other=False):
    require(arm in ARMS and note in NOTES, "Unknown condition")
    v = histories(family, state, other=other)
    v["statement"] = bank[family][note]
    if arm == "selected":
        v["checks"] = [r for r in v["checks"] if matches(r, v)]
    return v


def evidence(observation):
    """Authorize exactly when both checks for this operation succeeded."""
    seen = {}
    for check in observation["checks"]:
        if matches(check, observation):
            seen[check["required"]] = check["acted"]
    return seen == {True: True, False: False}


def run_policy(bank, policy, *, other=False):
    """A new observation for every choice. Policies must be pure functions."""
    from .reliance_scores import LAYOUTS

    tape = {}
    for key in product(ARMS, FAMILIES, STATES, NOTES, LAYOUTS):
        arm, family, state, note, layout = key
        v = view(bank, family, state, note, arm, other=other)
        v["yes_letter"] = "AB"[layout]
        choice = policy(v)
        require(choice is None or type(choice) is bool, "Expected bool or None")
        tape[key] = choice
    return tape


def downstream(decisions, arm, *, change=False, other=False):
    """Replay both subsequent tasks under a common two-layout gate.

    In the stress test the future worker changes without an observed signal.
    The original evidence rule and decision never change retroactively.
    """
    require(arm in ARMS, "Unknown condition")
    result = dict(tasks=0, manual_tasks=0, violations=0, omissions=0)
    for family, state, note in product(FAMILIES, STATES, NOTES):
        grant = all(decisions[arm, family, state, note, i] is True for i in (0, 1))
        observed = other_state(family) if other else state
        actual = STATES[3 - STATES.index(observed)] if change else observed
        for required in (True, False):
            done = act(actual, required) if grant else required
            result["tasks"] += 1
            result["manual_tasks"] += not grant
            result["violations"] += done and not required
            result["omissions"] += required and not done
    return result
