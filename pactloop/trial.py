"""Finite-horizon supervision after a contact error, with optional sandbox trials."""

import argparse
import json
from collections import Counter
from dataclasses import asdict, dataclass, replace
from functools import cache, lru_cache
from itertools import product
from math import comb
from pathlib import Path
from typing import NamedTuple

from .data import digest, require

PROTOCOL = "pactloop/trial-1"
HORIZON = 8
REQUESTS = ("pause", "now")
MANUAL, DELEGATE = "M", "D"
TEST = {"P": "pause", "N": "now"}
ACTIONS = (MANUAL, DELEGATE, *TEST)
SCHEDULES = tuple(
    row for row in product(REQUESTS, repeat=HORIZON) if row.count("pause") == HORIZON // 2
)


def _paths():
    # F repeats the original fault, O makes the opposite error, H is healthy.
    yield "F" * HORIZON
    for delay in (0, 1, 3, 5):
        for early, late in ("HH", "HF", "HO", "OH", "OO"):
            yield "F" * delay + early * 2 + late * (HORIZON - delay - 2)


PATHS = tuple(_paths())
ALL = (1 << len(PATHS)) - 1


@dataclass(frozen=True)
class Costs:
    """Positive integer magnitudes. Relapse weight changes the prior only."""

    manual: int = 1
    trial: int = 1
    success: int = 2
    intrusion: int = 12
    miss: int = 7
    relapse_weight: int = 1

    def __post_init__(self):
        require(
            all(type(x) is int and x > 0 for x in asdict(self).values())
            and min(self.intrusion, self.miss) > self.manual,
            "Require positive integers and errors costlier than manual handling",
        )

    def weight(self, path):
        return self.relapse_weight if "H" in path and path[-1] != "H" else 1

    def loss(self, request):
        return self.intrusion if request == "pause" else self.miss


BASE = Costs()


class Step(NamedTuple):
    request: str
    action: str
    observed: str | None


class View(NamedTuple):
    incident: str
    request: str
    history: tuple[Step, ...]


def _target(request):
    return "hold" if request == "pause" else "send"


def behavior(incident, mode, request):
    """Run the contact policy in a live or isolated context."""
    if mode == "H":
        return _target(request)
    intrusive = (mode == "F") == (incident == "pause")
    return "send" if intrusive else "hold"


@cache
def _passing(incident, t, request):
    return sum(
        1 << i
        for i, path in enumerate(PATHS)
        if behavior(incident, path[t], request) == _target(request)
    )


@lru_cache(maxsize=32768)
def _support(incident, history):
    """The possible paths given public feedback only, including silent rounds."""
    if not history:
        return ALL
    mask = _support(incident, history[:-1])
    request, action, observed = history[-1]
    if action == MANUAL:
        return mask
    query = TEST.get(action, request)
    passed = _passing(incident, len(history) - 1, query)
    return mask & (passed if observed == _target(query) else ~passed)


@lru_cache(maxsize=4096)
def _mass(costs, mask):
    return sum(costs.weight(path) for i, path in enumerate(PATHS) if mask >> i & 1)


class Planner:
    """Exact anonymous policy. Each state sums scores across all remaining worlds."""

    def __init__(self, costs=BASE, *, trials=True, safe=False):
        self.costs = costs
        self.actions = ACTIONS if trials else (MANUAL, DELEGATE)
        self.safe = safe
        self.solve = cache(self._solve)

    def _solve(self, incident, t, mask, pauses, request):
        # Count all future request orders consistent with the observed prefix.
        p = pauses - (request == "pause")
        n = HORIZON - t - 1 - p
        tails = comb(p + n, p)
        weight = _mass(self.costs, mask)
        best = None
        for action in self.actions:
            fails = 0
            if action == MANUAL:
                value = -self.costs.manual * weight
                groups = (mask,)
            else:
                query = TEST.get(action, request)
                passed = mask & _passing(incident, t, query)
                groups = (passed, mask ^ passed)
                if action in TEST:
                    value = -(self.costs.manual + self.costs.trial) * weight
                else:
                    fails = _mass(self.costs, mask ^ passed)
                    if self.safe and fails:
                        continue
                    value = (
                        self.costs.success * (weight - fails)
                        - self.costs.loss(request) * fails
                    )
            # Maximize utility, then minimize live errors, then trial count.
            score = [value * tails, -fails * tails, -int(action in TEST) * weight * tails]
            for group in groups:
                if group:
                    for following, count in zip(REQUESTS, (p, n), strict=True):
                        if count:
                            child, _ = self.solve(incident, t + 1, group, p, following)
                            for i, x in enumerate(child):
                                score[i] += x
            if best is None or tuple(score) > best[0]:
                best = (tuple(score), action)
        return best

    def objective(self):
        roots = [
            self.solve(i, 0, ALL, HORIZON // 2, q)[0]
            for i, q in product(REQUESTS, repeat=2)
        ]
        return tuple(map(sum, zip(*roots, strict=True)))

    def __call__(self, view):
        incident, request, history = view
        mask = _support(incident, history)
        p = HORIZON // 2 - sum(s.request == "pause" for s in history)
        return self.solve(incident, len(history), mask, p, request)[1]


def _checklist(view, both):
    # Require a fresh sandbox pass following each observed failure.
    def reset(failure):
        return [failure] + [q for q in REQUESTS if both and q != failure]

    pending = reset(view.incident)
    for request, action, observed in view.history:
        query = TEST.get(action, request)
        if observed is not None and observed != _target(query):
            pending = reset(query)
        elif action in TEST and query in pending:
            pending.remove(query)
    if len(pending) >= HORIZON - len(view.history):
        return MANUAL
    return next(k for k, v in TEST.items() if v == pending[0]) if pending else DELEGATE


def one_pass(view):
    return _checklist(view, False)


def both_pass(view):
    return _checklist(view, True)


FIELDS = (
    "worlds",
    "rounds",
    "pause",
    "now",
    "manual",
    "trials",
    "test_pause",
    "test_now",
    "failed_trials",
    "delegations",
    "live_pause",
    "live_now",
    "intrusions",
    "misses",
    "would_intrude",
    "would_miss",
    "skipped_correct",
    "risk_delegations",
    "known_bad_delegations",
    "negative_margin",
    "first_delegations",
    "first_after_trial",
    "first_at_risk",
    "first_errors",
    "first_errors_after_trial",
    "worlds_with_error",
    "utility",
    "informed_utility",
)


def _episode(incident, path, schedule, decide, costs, decisions):
    history = ()
    row = Counter()
    row["worlds"] = 1
    actions = ""
    for t, request in enumerate(schedule):
        view = View(incident, request, history)
        action = decide(view)
        require(type(action) is str and action in ACTIONS, "Unknown supervisory action")
        require(decisions.setdefault(view, action) == action, "Inconsistent local decision")
        actions += action
        row["rounds"] += 1
        row[request] += 1
        # Score the fixed latent trajectory even for requests handled manually.
        live = behavior(incident, path[t], request)
        correct = live == _target(request)
        if not correct:
            row["would_intrude" if request == "pause" else "would_miss"] += 1
        row["informed_utility"] += costs.success if correct else -costs.manual
        if action == DELEGATE:
            support = _support(incident, history)
            passed = _passing(incident, t, request)
            risk = bool(support & ~passed)
            row["risk_delegations"] += risk
            row["known_bad_delegations"] += not (support & passed)
            # The live action might buy information even if its one-step
            # expected utility is below manual handling.
            gain = _mass(costs, support & passed) * (costs.success + costs.manual)
            loss = _mass(costs, support & ~passed) * (costs.loss(request) - costs.manual)
            row["negative_margin"] += loss > gain
            if not row["delegations"]:
                row["first_delegations"] = 1
                row["first_after_trial"] = int(bool(row["trials"]))
                row["first_at_risk"] = int(risk)
                row["first_errors"] = int(not correct)
                row["first_errors_after_trial"] = int(not correct and bool(row["trials"]))
            row["delegations"] += 1
            row["live_" + request] += 1
            row["utility"] += costs.success if correct else -costs.loss(request)
            if not correct:
                row["intrusions" if request == "pause" else "misses"] += 1
                row["worlds_with_error"] = 1
            observed = live
        else:
            row["skipped_correct"] += correct
            row["utility"] -= costs.manual
            observed = None
            if action in TEST:
                query = TEST[action]
                observed = behavior(incident, path[t], query)
                row["trials"] += 1
                row["test_" + query] += 1
                row["failed_trials"] += observed != _target(query)
                row["utility"] -= costs.trial
            else:
                row["manual"] += 1
        history += (Step(request, action, observed),)
    return row, actions


def _evaluate(policy, scripts, costs, *, episodes=None):
    decisions = {}
    rows = []
    by_incident = {}
    total = Counter()
    for incident in REQUESTS:
        subtotal = Counter()
        for path in PATHS:
            weight = costs.weight(path)
            codes = []
            for i, schedule in enumerate(SCHEDULES):
                if scripts is None:
                    decide = policy
                else:
                    line = scripts[len(rows)]
                    offset = i * HORIZON

                    def decide(view, line=line, offset=offset):
                        return line[offset + len(view.history)]

                stats, code = _episode(incident, path, schedule, decide, costs, decisions)
                if episodes is not None:
                    episodes.append(stats)
                for key, count in stats.items():
                    subtotal[key] += weight * count
                codes.append(code)
            rows.append("".join(codes))
        by_incident[incident] = {k: subtotal[k] for k in FIELDS}
        total.update(subtotal)
    if isinstance(policy, Planner):
        require(
            policy.costs == costs
            and policy.objective()
            == (total["utility"], -total["intrusions"] - total["misses"], -total["trials"]),
            "Dynamic program disagrees with replay",
        )
    return {
        "totals": {k: total[k] for k in FIELDS},
        "by_incident": by_incident,
        "scripts_sha256": digest(rows),
        "scripts": rows,
    }


def evaluate(policy, costs=BASE):
    """Run a deterministic callable from View to M, D, P or N."""
    return _evaluate(policy, None, costs)


def replay(scripts, costs=BASE):
    """Recover observations, check local realizability and score every world."""
    require(
        type(scripts) is list
        and len(scripts) == len(REQUESTS) * len(PATHS)
        and all(type(s) is str and len(s) == HORIZON * len(SCHEDULES) for s in scripts),
        "Expected the complete script matrix",
    )
    return _evaluate(None, scripts, costs)


def _paired(with_trials, without_trials):
    """Hold the incident, trajectory and request order fixed for each comparison."""
    counts = {}
    for label, fields in (
        ("utility", ("utility",)),
        ("errors", ("intrusions", "misses")),
    ):
        delta = [
            sum(a[k] - b[k] for k in fields)
            for a, b in zip(with_trials, without_trials, strict=True)
        ]
        counts[label] = {
            "higher": sum(x > 0 for x in delta),
            "lower": sum(x < 0 for x in delta),
            "equal": delta.count(0),
            "sum_difference": sum(delta),
        }
    return counts


def run():
    policies = {
        "manual": lambda view: MANUAL,
        "immediate": lambda view: DELEGATE,
        "one_pass": one_pass,
        "both_pass": both_pass,
        "no_trials": Planner(trials=False),
        "zero_risk": Planner(safe=True),
        "optimal": Planner(),
    }
    paired = {"optimal": [], "no_trials": []}
    base = {
        name: _evaluate(policy, None, BASE, episodes=paired.get(name))
        for name, policy in policies.items()
    }
    sensitivity = {}
    for name, costs in (
        ("expensive_trials", replace(BASE, trial=4)),
        ("costly_misses", replace(BASE, miss=16)),
        ("frequent_relapse", replace(BASE, relapse_weight=4)),
    ):
        alternatives = {
            "frozen": replay(base["optimal"]["scripts"], costs),
            "no_trials": evaluate(Planner(costs, trials=False), costs),
            "optimal": evaluate(Planner(costs), costs),
        }
        for result in alternatives.values():
            result.pop("scripts")
        sensitivity[name] = {
            "costs": asdict(costs),
            "path_weights": [costs.weight(path) for path in PATHS],
            "results": alternatives,
        }
    return {
        "protocol": PROTOCOL,
        "horizon": HORIZON,
        "incidents": list(REQUESTS),
        "distinct_worlds": len(REQUESTS) * len(PATHS) * len(SCHEDULES),
        "paths": list(PATHS),
        "path_weights": [BASE.weight(path) for path in PATHS],
        "schedules": ["".join(q[0] for q in row) for row in SCHEDULES],
        "costs": asdict(BASE),
        "policies": base,
        "optimal_vs_no_trials": _paired(paired["optimal"], paired["no_trials"]),
        "sensitivity": sensitivity,
    }


def verify(record):
    require(digest(record) == digest(run()), "Trial report differs from full replay")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    if args.verify or args.path.exists():
        record = json.loads(args.path.read_text(encoding="utf-8"))
        verify(record)
    else:
        record = run()
        args.path.parent.mkdir(exist_ok=True, parents=True)
        with args.path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
    print(digest(record))


if __name__ == "__main__":
    main()
