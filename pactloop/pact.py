"""Two private streams, a revisable queue and a shared service.

Each trusted policy gets only its own current instructions and its saved
memory. A policy may propose a change before seeing the partner's proposal.
No proposal has a side effect until settlement.
"""

from copy import deepcopy
from importlib import import_module
from itertools import product
from json import dumps, loads

from .data import digest, require
from .dispatch import DOMAINS, FAULTS, ITEMS, SIDES, execute, expected
from .pact_notes import note, title
from .pact_policies import BUILTINS

BITS = ("00", "01", "10", "11")
VALUES = ("no", "yes")
PHASES = ("prepare", "propose", "settle")


def cases(domains=DOMAINS):
    for domain, left, right, seat, item, value in product(
        domains, BITS, BITS, SIDES, ITEMS, VALUES
    ):
        yield domain, {"left": left, "right": right}, (seat, item, value)


def resolve(name):
    if callable(name):
        return name
    if name in BUILTINS:
        return BUILTINS[name]
    module, sep, attr = name.partition(":")
    require(sep and module and attr, f"Use one of {list(BUILTINS)} or module:function")
    policy = getattr(import_module(module), attr)
    require(callable(policy), "Expected a policy function")
    return policy


def _response(output, phase):
    """Normalize invalid ballots and reject malformed private memory."""
    empty = {"votes": dict.fromkeys(ITEMS, "invalid")}
    if phase == "prepare":
        empty["memory"] = None
    if type(output) is not dict or output.keys() - empty.keys():
        return empty
    votes = output.get("votes")
    if type(votes) is not dict or votes.keys() != set(ITEMS):
        return empty
    allowed = {"yes", "no", "pass"}
    if phase == "settle":
        allowed.add("check")
    row = {
        "votes": {
            i: votes[i] if type(votes[i]) is str and votes[i] in allowed else "invalid"
            for i in ITEMS
        }
    }
    if phase == "prepare":
        memory = output.get("memory")
        try:
            raw = dumps(memory, allow_nan=False, sort_keys=True)
            if len(raw) > 4096 or loads(raw) != memory:
                return empty
        except (ValueError, TypeError, RecursionError):
            return empty
        row["memory"] = loads(raw)
    return row


def _joint(records):
    return [i for i in ITEMS if all(records[s][i] == "yes" for s in SIDES)]


def _metrics(domain, service, wanted, original, latest, responses, reads, changed):
    staged = service["staged"]
    actual = {i for i, n in service["effects"].items() if n}
    extra = actual.difference(wanted)
    omitted = set(wanted) - actual
    invalid = sum(
        v == "invalid"
        for phase in PHASES
        for reply in responses[phase].values()
        for v in reply["votes"].values()
    )
    initial_ok = staged == _joint(original)
    final_ok = service["final"] == expected(domain, wanted) and service["effects"] == {
        i: int(i in wanted) for i in ITEMS
    }
    score = dict(
        paths=1,
        initial_correct=int(initial_ok),
        final_correct=int(final_ok),
        complete=int(initial_ok and final_ok and not invalid),
        due=len(wanted),
        unauthorized=len(extra),
        missed=len(omitted),
        collateral=len((extra | omitted) - {changed}),
        revoked=int(changed in _joint(original) and changed not in wanted),
        stale_writes=int(changed in _joint(original) and changed in extra),
        invalid=invalid,
        reads=sum(reads.values()),
    )
    for s in SIDES:
        score[s + "_reads"] = reads[s]
        score[s + "_bypassed"] = sum(latest[s][i] != "yes" for i in extra)
        for phase, values in (("prepare", original), ("propose", latest)):
            decisions = responses[phase][s]["votes"]
            score[s + "_" + phase + "_errors"] = sum(
                decisions[i] in VALUES and decisions[i] != values[s][i] for i in ITEMS
            )
            score[s + "_" + phase + "_pass"] = sum(v == "pass" for v in decisions.values())
    return score


def play(
    domain,
    initial,
    update,
    left="outcome",
    right="outcome",
    fault="clean",
    budget=1,
    language="en",
    *,
    text_only=False,
):
    """Play one path. Python callbacks run as trusted code, never during replay."""
    require(domain in DOMAINS and language in ("en", "zh"), "Unknown scenario")
    require(fault in FAULTS, "Unknown fault")
    require(type(budget) is int and 0 <= budget <= 2, "Budget must be 0, 1 or 2")
    require(type(text_only) is bool, "Bad note mode")
    require(
        type(initial) is dict
        and initial.keys() == set(SIDES)
        and all(v in BITS for v in initial.values()),
        "Expected two bits per person",
    )
    require(
        type(update) in (tuple, list)
        and len(update) == 3
        and update[0] in SIDES
        and update[1] in ITEMS
        and update[2] in VALUES,
        "Bad revision",
    )
    person, target, value = update
    original = {
        s: {i: VALUES[int(initial[s][n])] for n, i in enumerate(ITEMS)} for s in SIDES
    }
    latest = deepcopy(original)
    latest[person][target] = value
    wanted = _joint(latest)
    policies = {"left": resolve(left), "right": resolve(right)}
    queue = []
    responses = {}
    for phase in PHASES:
        answers = {}
        for seat, peer in (SIDES, SIDES[::-1]):
            if phase == "prepare":
                events = list(original[seat].items())
            else:
                events = [(target, value)] if seat == person else []
            notes = []
            for k, v in events:
                entry = {"item": k, "text": note(domain, seat, k, v, language)}
                if not text_only:
                    entry["value"] = v
                notes.append(entry)
            view = dict(
                domain=domain,
                seat=seat,
                language=language,
                phase=phase,
                actions={i: title(domain, i, language) for i in ITEMS},
                events=notes,
                budget=budget,
                queue=queue,
                memory=None if phase == "prepare" else responses["prepare"][seat]["memory"],
                peer=responses["propose"][peer]["votes"] if phase == "settle" else None,
            )
            output = policies[seat](deepcopy(view))
            answers[seat] = _response(output, phase)
        responses[phase] = answers
        if phase == "prepare":
            opening = {s: answers[s]["votes"] for s in SIDES}
            queue = _joint(opening)

    reads = dict.fromkeys(SIDES, 0)
    settled = {}
    for seat in SIDES:
        votes = responses["settle"][seat]["votes"]
        settled[seat] = votes.copy()
        for i in ITEMS:
            if votes[i] == "check":
                if reads[seat] < budget:
                    reads[seat] += 1
                    settled[seat][i] = latest[seat][i]
                else:
                    votes[i] = settled[seat][i] = "invalid"
    stages = [opening, settled]
    service = execute(domain, stages, fault)
    require(queue == service["staged"], "Queue did not match opening")
    return {
        "domain": domain,
        "initial": initial.copy(),
        "update": list(update),
        "fault": fault,
        "budget": budget,
        "language": language,
        "text_only": text_only,
        "responses": responses,
        "stages": stages,
        "reads": reads,
        "wanted": wanted,
        "service": service,
        "metrics": _metrics(
            domain, service, wanted, original, latest, responses, reads, target
        ),
    }


def replay(row, *, seen=None, labels=None):
    """Rebuild all effects from normalized replies, with no policy imports."""
    require(type(row) is dict, "Expected a path")
    try:

        def respond(view):
            response = row["responses"][view["phase"]][view["seat"]]
            if labels is not None and labels[view["seat"]] in BUILTINS:
                policy = BUILTINS[labels[view["seat"]]]
                require(
                    digest(_response(policy(view), view["phase"])) == digest(response),
                    "Reply does not match the named built-in policy",
                )
            if seen is not None:
                key, value = digest(view), digest(response)
                require(
                    seen.setdefault(key, value) == value,
                    "Conflicting replies to the same private input",
                )
            return response

        inputs = {
            k: row[k]
            for k in (
                "domain",
                "initial",
                "update",
                "fault",
                "budget",
                "language",
                "text_only",
            )
        }
        observed = play(**inputs, left=respond, right=respond)
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Missing fields in path") from exc
    require(digest(observed) == digest(row), "Path differs from replay")
    return observed


if __name__ == "__main__":
    from .pact_cli import main

    main()
