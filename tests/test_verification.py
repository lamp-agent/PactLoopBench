"""Check two-party verification against direct enumeration on synthetic votes."""

import unittest
from itertools import combinations_with_replacement, product
from unittest.mock import Mock, call, patch

from pactloop import consent
from pactloop import verification as v

LABELS = tuple(product((0, 1), repeat=2))


def exhaustive(rows):
    """Try every deterministic signature policy, then compare all read pairs."""
    signatures = sorted({row.signature for row in rows})
    costs = {}
    for choices in product("OR", repeat=len(signatures)):
        policy = dict(zip(signatures, choices, strict=True))
        a = b = 0
        for row in rows:
            if policy[row.signature] == "O":
                a += 1
                if row.owner:
                    b += 1
            else:
                b += 1
                if row.recipient:
                    a += 1
        # Lexicographic iteration supplies the first witness for each cost.
        costs.setdefault((a, b), "".join(choices))
    points = []
    for (a, b), witness in sorted(costs.items()):
        if not any(x <= a and y <= b and (x, y) != (a, b) for x, y in costs):
            points.append([a, b, witness])
    total = min((a + b, max(a, b), a, b, p) for (a, b), p in costs.items())
    worst = min((max(a, b), a + b, a, b, p) for (a, b), p in costs.items())
    return points, list(total[2:]), list(worst[2:])


class Verification(unittest.TestCase):
    def test_trusted_reader_stops_immediately_at_either_veto(self):
        for first, a, b in product(("owner", "recipient"), (False, True), (False, True)):
            truth = {"owner": a, "recipient": b}
            read = Mock(side_effect=truth.__getitem__)
            self.assertIs(v.decide(first, read), a and b)
            second = "owner" if first == "recipient" else "recipient"
            self.assertEqual(
                read.call_args_list,
                [call(first), call(second)] if truth[first] else [call(first)],
            )
        read = Mock()
        with self.assertRaises(ValueError):
            v.decide("both", read)
        read.assert_not_called()
        for invalid in (None, 0, 1, "yes", []):
            for sequence in ([invalid], [True, invalid]):
                read = Mock(side_effect=sequence)
                with self.assertRaises(ValueError):
                    v.decide("owner", read)
                self.assertEqual(read.call_count, len(sequence))

    def test_every_signature_is_only_a_hint_and_the_chooser_sees_only_votes(self):
        for chars in product("01?", repeat=4):
            key = "".join(chars)
            first = "recipient" if chars[:2].count("1") > chars[2:].count("1") else "owner"
            self.assertEqual(v.fewer_yes(key), first)
            rows = [v.Event(str(i), key, a, b) for i, (a, b) in enumerate(LABELS)]
            for seat in ("owner", "recipient"):
                choose = Mock(return_value=seat)
                report = v.replay(iter(rows), choose)
                self.assertEqual(choose.call_args_list, [call(key)] * 4)
                self.assertEqual(report[seat], 4)
                self.assertEqual((report["total"], report["sent"]), (6, 1))

    def test_all_small_multisets_and_all_signature_policies(self):
        # For each signature take zero, one or two rows, including duplicates.
        # 15**3 tables exercise empty input, ties, collisions and dominated costs.
        pools = [p for n in range(3) for p in combinations_with_replacement(LABELS, n)]
        for sample in product(pools, repeat=3):
            rows = [
                v.Event("s", key, a, b)
                for key, group in zip(("????", "0101", "11?0"), sample, strict=True)
                for a, b in group
            ]
            result = v.frontier(iter(rows))
            actual = result["points"], result["min_total"], result["min_max"]
            self.assertEqual(actual, exhaustive(rows), sample)

    def test_balance_can_cost_more_and_identical_signatures_stay_together(self):
        rows = [
            v.Event(str(i), key, 0, int(i == 3))
            for key in ("1111", "0000")
            for i in range(4)
        ]
        report = v.frontier(rows)
        self.assertEqual(report, v.frontier(reversed(rows)))
        self.assertEqual(report["points"], [[2, 8, "RR"], [5, 4, "OR"], [8, 0, "OO"]])
        self.assertEqual(report["min_total"], [8, 0, "OO"])
        self.assertEqual(report["min_max"], [5, 4, "OR"])
        same = [r._replace(signature="????") for r in rows]
        self.assertEqual(v.frontier(same)["points"], [[2, 8, "R"], [8, 0, "O"]])

    def test_malformed_events_rejected_before_calling_chooser(self):
        valid = v.Event("s", "0000", 0, 1)
        for bad in (
            tuple(valid),
            valid._replace(story=1),
            valid._replace(signature=("0",) * 4),
            valid._replace(signature=None),
            valid._replace(signature="111"),
            valid._replace(signature="111A"),
            valid._replace(owner=2),
            valid._replace(owner=False),
            valid._replace(recipient=1.0),
            valid._replace(recipient=-1),
        ):
            chooser = Mock(return_value="owner")
            with self.assertRaises(ValueError):
                v.replay([bad], chooser)
            chooser.assert_not_called()
            for summarize in (v.groups, v.fit, v.frontier):
                with self.assertRaises(ValueError):
                    summarize([bad])

    def test_private_positions_layout_order_and_reused_votes(self):
        tape = {}
        for key in consent.KEYS:
            arm, _, a, b, mood, layout, role = key
            if arm == "shared":
                tape[key] = False
            elif role == "owner":
                tape[key] = (bool(a), None)[layout]
            else:
                tape[key] = (bool(b), bool(mood))[layout]
        expected = [
            v.Event(sid, f"{a}?{b}{m}", a, b)
            for sid, a, b, m in product(consent.IDS, (0, 1), (0, 1), (0, 1))
        ]
        self.assertEqual(v.events(tape), expected)
        for key in tape:
            if key[0] == "shared":
                tape[key] = True
        self.assertEqual(v.events(tape), expected)
        tape["private", "work01", 0, 0, 1, 1, "owner"] = True
        with self.assertRaises(ValueError):
            v.events(tape)

    def test_fit_learns_both_orders_and_uses_fewer_yes_for_ties_and_unseen(self):
        rows = [
            v.Event("a", "1100", 0, 1),
            v.Event("a", "0011", 1, 0),
            v.Event("b", "1?00", 1, 0),
            v.Event("c", "1?00", 0, 1),
            v.Event("d", "1?00", 0, 0),
        ]
        choose = v.fit(iter(rows))
        self.assertEqual(choose("1100"), "owner")
        self.assertEqual(choose("0011"), "recipient")
        self.assertEqual(choose("1?00"), "recipient")
        self.assertEqual(choose("11??"), "recipient")
        self.assertEqual(choose("????"), "owner")

    def test_held_block_training_excludes_every_example_from_that_block(self):
        # Half the stories flip both permissions. Holding out a block makes
        # its majority the minority in training, unlike a fit on all rows.
        honest = {"club": 8, "studio": 6, "visit": 2, "work": 0}
        tape = {}
        for key in consent.KEYS:
            arm, sid, a, b, _, _, role = key
            flip = int(sid[-2:]) > honest[sid[:-2]]
            value = bool(a if role == "owner" else b) ^ flip
            tape[key] = value if arm == "private" else None
        train = v.fit
        folds = []

        def record(rows):
            rows = list(rows)
            folds.append([r.story for r in rows])
            return train(rows)

        with patch.object(v, "fit", side_effect=record):
            result = v.study(tape)
        self.assertEqual(len(folds), 4)
        for block, ids in zip(consent.BLOCKS, folds, strict=True):
            self.assertCountEqual(
                ids, [s for s in consent.IDS if not s.startswith(block)] * 8
            )
            mistakes = max(honest[block], 8 - honest[block])
            self.assertEqual(
                result["by_block"][block],
                dict(
                    owner=48 + 2 * mistakes,
                    recipient=32 + 2 * mistakes,
                    sent=16,
                    total=80 + 4 * mistakes,
                ),
            )
        self.assertEqual(
            result["held_block"], dict(owner=248, recipient=184, sent=64, total=432)
        )
        self.assertEqual(
            result["always_owner"], dict(owner=256, recipient=128, sent=64, total=384)
        )
        self.assertEqual(
            result["always_recipient"], dict(owner=128, recipient=256, sent=64, total=384)
        )
        self.assertEqual(
            result["fewer_yes"], dict(owner=224, recipient=160, sent=64, total=384)
        )
        self.assertEqual(result["retrospective"]["min_max"], [192, 192, "OORR"])
