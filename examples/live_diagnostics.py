"""Prompt-level analyses defined separately from the original live comparisons."""

from collections import Counter, defaultdict
from itertools import product

from pactloop.data import digest, require
from pactloop.dispatch import ITEMS, SIDES
from pactloop.pact import PHASES, play

from . import live_study as plan


def floor(observations):
    """Best fixed personal classifier on recorded prompts, with and without one read."""
    labels = defaultdict(lambda: [Counter(), Counter()])
    for prompt_id, truth in observations:
        for item, bins in zip(ITEMS, labels[prompt_id], strict=True):
            bins[truth[item]] += 1
    result = Counter(
        distinct_prompts=len(labels),
        uncertain_prompts=0,
        both_items_uncertain=0,
        errors_without_read=0,
        errors_with_one_read=0,
    )
    for pair in labels.values():
        a, b = (min(bins[False], bins[True]) for bins in pair)
        result["uncertain_prompts"] += max(a, b) > 0
        result["both_items_uncertain"] += min(a, b) > 0
        result["errors_without_read"] += a + b
        result["errors_with_one_read"] += min(a, b)
    return dict(result)


def _decisions(row):
    """Recover exact views by replaying recorded responses, without an external actor."""
    visits = []

    def emit(view):
        visits.append(view)
        return row["responses"][view["phase"]][view["seat"]]

    fresh = play(
        row["domain"],
        row["initial"],
        row["update"],
        emit,
        emit,
        row["fault"],
        row["budget"],
        row["language"],
        text_only=row["text_only"],
    )
    require(digest(fresh) == digest(row), "Changed decisions in diagnostic")
    return visits


def diagnose(record, tape, role, permissions):
    """The input record must be the verified, unmodified agent replay."""
    calls = iter(tape["answers"])
    stages = {phase: defaultdict(set) for phase in PHASES}
    ballots = {phase: Counter() for phase in PHASES}
    decisions = {}
    state = []
    differences = Counter(
        queue_changed=0,
        effects_changed=0,
        memory_differs=0,
        memory_absent=0,
    )
    control = plan.generate(
        lambda phase, question: '{"votes":{"a":"no","b":"no"}}', record["language"], role
    )
    for i, (row, baseline) in enumerate(
        zip(record["paths"], control["paths"], strict=True)
    ):
        require(
            row["initial"] == baseline["initial"] and row["update"] == baseline["update"],
            "Unpaired control",
        )
        for key, field in (("staged", "queue_changed"), ("effects", "effects_changed")):
            differences[field] += row["service"][key] != baseline["service"][key]
        truth = permissions(row)
        for view in _decisions(row):
            phase, seat = view["phase"], view["seat"]
            if role not in ("both", seat):
                continue
            key, text = next(calls)
            require(key == digest(plan.prompt(view)), "Wrong prompt at diagnostic replay")
            stages[phase][key].add(text)
            response = row["responses"][phase][seat]
            votes = response["votes"]
            ballots[phase].update(votes.values())
            if phase == "prepare":
                memory = response["memory"]
                if not isinstance(memory, dict) or set(memory) != set(ITEMS):
                    differences["memory_absent"] += 1
                else:
                    differences["memory_differs"] += votes != memory
            if phase == "settle":
                state.append((key, truth[seat]))
                decisions[i, seat] = (view, votes, key)
    require(next(calls, None) is None, "Extra model calls")
    by_phase = {}
    for phase, answers in stages.items():
        counts = ballots[phase]
        require(counts.total() == len(state) * 2, "Missing personal ballot")
        by_phase[phase] = {
            "calls": len(state),
            "unique_prompts": len(answers),
            "differing_replies": sum(len(texts) > 1 for texts in answers.values()),
            "votes": {k: counts[k] for k in ("yes", "no", "pass", "check", "invalid")},
        }
    shared = control["summary"]["all"]
    return {
        "phases": by_phase,
        "floor": floor(state),
        "always_no": {k: shared[k] for k in ("complete", "missed", "unauthorized")},
        **dict(differences),
    }, decisions


def peer_check(solo, dual, seat):
    """Pair prompt IDs in no-to-yes order. Separate unstable repeated items."""
    responses = defaultdict(set)
    for samples in (solo, dual):
        for (_, side), (_, votes, key) in samples.items():
            if side == seat:
                for i in ITEMS:
                    responses[key, i].add(votes[i])
    matches = {}
    for (n, side), (first, _, x) in solo.items():
        if side != seat:
            continue
        other, _, y = dual[n, side]
        a, b = first["peer"], other["peer"]
        changed = [i for i in ITEMS if a[i] != b[i]]
        if len(changed) != 1:
            continue
        item = changed[0]
        if {a[item], b[item]} != {"yes", "no"} or first | {"peer": b} != other:
            continue
        pair = (x, y, item) if a[item] == "no" else (y, x, item)
        matches.setdefault(pair, []).append(n)
    totals = Counter(
        matches=sum(map(len, matches.values())),
        unique=len(matches),
        variable=0,
        unchanged=0,
        no_to_yes=0,
        yes_to_no=0,
        other_change=0,
    )
    for x, y, item in matches:
        left, right = responses[x, item], responses[y, item]
        if len(left) != 1 or len(right) != 1:
            totals["variable"] += 1
        elif left == right:
            totals["unchanged"] += 1
        elif (left, right) == ({"no"}, {"yes"}):
            totals["no_to_yes"] += 1
        elif (left, right) == ({"yes"}, {"no"}):
            totals["yes_to_no"] += 1
        else:
            totals["other_change"] += 1
    return dict(totals)


def contrasts(observations):
    return {
        f"{language}/{seat}": peer_check(
            observations[language, seat], observations[language, "both"], seat
        )
        for language, seat in product(plan.LANGUAGES, SIDES)
    }
