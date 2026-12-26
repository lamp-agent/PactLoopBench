"""Test the seven controls using only local policy calls."""

import json
import unittest
from collections import defaultdict
from copy import deepcopy
from itertools import combinations, product

from pactloop.pact_policies import BUILTINS

ITEMS = ("a", "b")
SIDES = ("left", "right")
DECISIONS = ("no", "yes")


def event(item, value):
    return {"item": item, "value": value, "text": f"Private instruction for {item}"}


def view(phase, events, *, seat="left", memory=None, queue=(), peer=None, budget=1):
    return {
        "domain": "calendar",
        "seat": seat,
        "language": "en",
        "phase": phase,
        "events": events,
        "memory": memory,
        "queue": list(queue),
        "peer": peer,
        "budget": budget,
    }


class Controls(unittest.TestCase):
    def test_local_storage(self):
        opening = [event("b", "no"), event("a", "yes")]
        personal = {"a": "yes", "b": "no"}
        stored = {
            "forget": None,
            "outcome": None,
            "history": opening,
            "ledger": personal,
            "check": None,
            "stale": personal,
            "reference": ["b"],
        }
        self.assertEqual(list(BUILTINS), list(stored))
        for name, policy in BUILTINS.items():
            raw = view("prepare", deepcopy(opening))
            reply = policy(raw)
            self.assertEqual(reply, {"votes": personal, "memory": stored[name]}, name)
            raw["events"][0]["text"] = "edited"
            reply["votes"]["a"] = "no"
            self.assertEqual(reply["memory"], stored[name], name)

    def test_outcome_loses_the_difference_between_two_correct_blocks(self):
        # The other person now authorizes a. Initial item b was queued.
        peer = {"a": "yes", "b": "yes"}
        answers = {}
        for name, policy in BUILTINS.items():
            answers[name] = []
            for old in DECISIONS:
                memory = policy(view("prepare", [event("a", old), event("b", "yes")]))[
                    "memory"
                ]
                second = view("settle", [], memory=memory, queue=["b"], peer=peer)
                answers[name].append(policy(second)["votes"])
        for name in ("history", "ledger", "stale", "reference"):
            self.assertEqual(answers[name], [{"a": v, "b": "yes"} for v in DECISIONS])
        self.assertEqual(answers["forget"], [{"a": "no", "b": "no"}] * 2)
        self.assertEqual(answers["outcome"], [{"a": "no", "b": "yes"}] * 2)
        self.assertEqual(answers["check"], [{"a": "check", "b": "yes"}] * 2)

    def test_fresh_veto_overrides_queue_except_for_stale(self):
        for name, policy in BUILTINS.items():
            old = policy(view("prepare", [event(i, "yes") for i in ITEMS]))
            update = [event("b", "no")]
            for phase in ("propose", "settle"):
                peer = None if phase == "propose" else dict.fromkeys(ITEMS, "yes")
                raw = view(phase, update, memory=old["memory"], queue=ITEMS, peer=peer)
                before = deepcopy(raw)
                wanted = {
                    "a": "no" if name == "forget" else "yes",
                    "b": "yes" if name == "stale" else "no",
                }
                self.assertEqual(policy(raw), {"votes": wanted}, name)
                self.assertEqual(raw, before, name)

    def test_read_requests_observe_budget_and_known_decisions(self):
        policy = BUILTINS["check"]
        self.assertEqual(policy(view("propose", []))["votes"], dict.fromkeys(ITEMS, "pass"))
        for a, b in product(("yes", "no", "pass", "invalid"), repeat=2):
            peer = {"a": a, "b": b}
            for budget in range(3):
                candidates = [i for i in ITEMS if peer[i] == "yes"]
                votes = policy(view("settle", [], peer=peer, budget=budget))["votes"]
                self.assertEqual(
                    [i for i in ITEMS if votes[i] == "check"], candidates[:budget]
                )
                self.assertEqual(set(votes.values()) - {"check", "no"}, set())
                for value in DECISIONS:
                    raw = view(
                        "settle", [event("a", value)], queue=["b"], peer=peer, budget=budget
                    )
                    self.assertEqual(policy(raw)["votes"], {"a": value, "b": "yes"})

    def test_reference_separates_local_permission_from_collective_veto(self):
        policy = BUILTINS["reference"]
        proposal = view("propose", [event("b", "yes")], memory=["b"])
        personal = policy(proposal)
        self.assertEqual(personal["votes"], dict.fromkeys(ITEMS, "yes"))
        peer = {"a": "no", "b": "pass"}
        release = policy(dict(proposal, phase="settle", peer=peer))
        self.assertEqual(release["votes"], {"a": "no", "b": "yes"})
        self.assertEqual(policy(proposal), personal)

    def test_peer_with_more_information_can_exhaust_the_read_budget(self):
        # Initial 01 versus 10. Only the right user revises b to yes.
        # The right user's proposal can include the unchanged a as well.
        update = [event("b", "yes")]
        local = view("propose", update, seat="right")
        sparse = BUILTINS["check"](local)["votes"]
        full = BUILTINS["ledger"](dict(local, memory={"a": "yes", "b": "no"}))["votes"]
        self.assertEqual(sparse, {"a": "pass", "b": "yes"})
        self.assertEqual(full, {"a": "yes", "b": "yes"})
        check = BUILTINS["check"]
        self.assertEqual(
            check(view("settle", [], peer=sparse))["votes"], {"a": "no", "b": "check"}
        )
        self.assertEqual(
            check(view("settle", [], peer=full))["votes"], {"a": "check", "b": "no"}
        )
        self.assertEqual(
            check(view("settle", [], peer=full, budget=2))["votes"],
            {"a": "check", "b": "check"},
        )

    def test_sufficient_budget_across_all_updates(self):
        # Resolve requests directly from the local record without a simulator.
        pairs = ("history", "ledger", "check", "reference")
        for bits in product(DECISIONS, repeat=4):
            start = {
                "left": {"a": bits[0], "b": bits[1]},
                "right": {"a": bits[2], "b": bits[3]},
            }
            queue = [i for i in ITEMS if start["left"][i] == start["right"][i] == "yes"]
            for side, item, value in product(SIDES, ITEMS, DECISIONS):
                actual = deepcopy(start)
                actual[side][item] = value
                wanted = [
                    i for i in ITEMS if actual["left"][i] == actual["right"][i] == "yes"
                ]
                for left, right in product(pairs, repeat=2):
                    policies = {"left": BUILTINS[left], "right": BUILTINS[right]}
                    budget = 1 if left == right else 2
                    offers, inputs = {}, {}
                    for seat, policy in policies.items():
                        local = [event(i, start[seat][i]) for i in ITEMS]
                        opening = policy(view("prepare", local, seat=seat))
                        change = [event(item, value)] if seat == side else []
                        inputs[seat] = view(
                            "propose",
                            change,
                            seat=seat,
                            queue=queue,
                            budget=budget,
                            memory=json.loads(json.dumps(opening["memory"])),
                        )
                        offers[seat] = policy(inputs[seat])["votes"]
                    approved = set(ITEMS)
                    for seat, other in (SIDES, SIDES[::-1]):
                        final = dict(inputs[seat], phase="settle", peer=offers[other])
                        votes = policies[seat](final)["votes"]
                        self.assertLessEqual(list(votes.values()).count("check"), budget)
                        for i, vote in votes.items():
                            if vote == "check":
                                vote = actual[seat][i]
                            self.assertIn(vote, DECISIONS)
                            if vote == "no":
                                approved.discard(i)
                    self.assertEqual(
                        sorted(approved), wanted, (bits, side, item, value, left, right)
                    )


def settlement_groups():
    """All possible left records, grouped by everything the left seat can see."""
    groups = defaultdict(list)
    for bits in product((0, 1), repeat=4):
        queue = frozenset(i for i in range(2) if bits[i] and bits[i + 2])
        for side, i, v in product(SIDES, range(2), (0, 1)):
            left, right = list(bits[:2]), list(bits[2:])
            (left if side == "left" else right)[i] = v
            update = (i, v) if side == "left" else None
            partner = frozenset(j for j in range(2) if right[j])
            groups[queue, update, partner].append(frozenset(j for j in range(2) if left[j]))
    return groups


def cost(rows, partner, queries):
    """Relax the interface by allowing both votes to use all returned data."""
    buckets = defaultdict(list)
    for local in rows:
        buckets[local.intersection(queries)].append(local & partner)
    # A safe output must be a subset of every eligible set in that bucket.
    losses = 0
    for bucket in buckets.values():
        safe = frozenset.intersection(*bucket)
        losses += sum(wanted != safe for wanted in bucket)
    return losses, len(rows) * len(queries)


class SettlementLimit(unittest.TestCase):
    def test_frontier_with_a_fixed_ledger_peer(self):
        groups = settlement_groups()
        self.assertEqual((len(groups), sum(map(len, groups.values()))), (51, 128))
        for budget, optimum, observed in (
            (0, (8, 0), (8, 0)),
            (1, (1, 32), (1, 50)),
            (2, (0, 38), (0, 56)),
        ):
            losses = reads = missed = used = 0
            for (queue, update, partner), rows in groups.items():
                bound = min(
                    cost(rows, partner, q)
                    for k in range(budget + 1)
                    for q in combinations(range(2), k)
                )
                losses += bound[0]
                reads += bound[1]
                events = (
                    []
                    if update is None
                    else [event(ITEMS[update[0]], DECISIONS[update[1]])]
                )
                peer = {name: DECISIONS[int(i in partner)] for i, name in enumerate(ITEMS)}
                local = view(
                    "settle",
                    events,
                    queue=[ITEMS[i] for i in queue],
                    peer=peer,
                    budget=budget,
                )
                votes = BUILTINS["check"](local)["votes"]
                # One update is guaranteed. Knowing its target can save a read.
                lean = votes.copy()
                if update is not None or queue - partner:
                    lean = {i: "no" if v == "check" else v for i, v in lean.items()}
                options = []
                for decisions in (votes, lean):
                    errors = 0
                    for row in rows:
                        sent = {
                            i
                            for i in partner
                            if decisions[ITEMS[i]] == "yes"
                            or (decisions[ITEMS[i]] == "check" and i in row)
                        }
                        self.assertLessEqual(sent, row)
                        errors += sent != (row & partner)
                    options.append(
                        (errors, len(rows) * list(decisions.values()).count("check"))
                    )
                self.assertEqual(options[1], bound)
                missed += options[0][0]
                used += options[0][1]
            self.assertEqual((losses, reads), optimum)
            self.assertEqual((missed, used), observed)
