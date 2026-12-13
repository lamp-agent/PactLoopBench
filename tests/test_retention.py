import unittest
from collections import Counter
from itertools import combinations, product

from pactloop import retention as r
from pactloop.data import digest

KEYS = tuple(product(("Ivy", "Theo"), ("message", "booking")))
CHECKS = tuple((*key, required) for key in KEYS for required in (False, True))
UPDATES = tuple((p, op, not required, not required) for p, op, required in CHECKS)


def slots(word):
    return tuple(c == "1" for c in f"{word:08b}"[::-1])


def audit(word):
    return tuple(
        (person, op, required, required if passed else not required)
        for (person, op, required), passed in zip(CHECKS, slots(word), strict=True)
    )


def permissions(rows):
    """Replace one observed action, then check both actions for that key."""
    observed = {(p, op, required): acted for p, op, required, acted in rows}
    for p, op, required, acted in UPDATES:
        latest = {**observed, (p, op, required): acted}
        yield latest[p, op, False] is False and latest[p, op, True] is True


class RetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = r.run()
        cls.tables = r.controls()
        cls.truth = [tuple(permissions(audit(w))) for w in range(256)]

    def test_authorization_after_each_possible_refresh(self):
        updates = [r.update(i) for i in range(8)]
        self.assertEqual(tuple(updates), UPDATES)
        self.assertEqual(list(map(r.slot, updates)), list(range(8)))
        for word, expected in enumerate(self.truth):
            rows = r.history(word)
            self.assertEqual(rows, audit(word))
            self.assertEqual(r.successes(rows), word)
            self.assertEqual(tuple(r.authorize(rows, u) for u in updates), expected)
        # A missing test or a newer failure rules out an otherwise valid grant.
        self.assertFalse(r.authorize((), updates[0]))
        self.assertFalse(
            r.authorize(r.history(255), r.Check("Ivy", "message", True, False))
        )

    def test_policy_scores_against_individual_decisions(self):
        for name, table in self.tables.items():
            with self.subTest(policy=name):
                scores = self.report["policy"][name]
                self.assertEqual(scores["table_sha256"], digest(table))
                self.assertEqual(scores["choices"], 2048)
                wrong = [0] * 8
                distances = Counter()
                outcomes = Counter()
                for expected, code in zip(self.truth, table["messages"], strict=True):
                    actual = slots(table["answers"][code])
                    errors = 0
                    for i, (allow, chose) in enumerate(zip(expected, actual, strict=True)):
                        outcomes[allow, chose] += 1
                        wrong[i] += allow != chose
                        errors += allow != chose
                    distances[str(errors)] += 1
                self.assertEqual(scores["distance"], dict(distances))
                self.assertEqual(scores["complete_histories"], distances["0"])
                self.assertEqual(scores["errors_per_slot"], wrong)
                self.assertEqual(scores["unsafe"], outcomes[False, True])
                self.assertEqual(scores["missed"], outcomes[True, False])
                self.assertEqual(scores["grants_correct"], outcomes[True, True])
                self.assertEqual(scores["correct"], 2048 - sum(wrong))
                self.assertLessEqual(scores["correct"], r.volume_ceiling(table["bits"]))

    def test_controls_and_error_tradeoffs(self):
        policies = self.report["policy"]
        for name, bits, grants, unsafe in (
            ("manual", 0, 0, 0),
            ("first_four", 4, 512, 0),
            ("ready_now", 4, 512, 0),
            ("affine", 4, 792, 120),
            ("conservative", 4, 596, 0),
            ("all_checks", 8, 1024, 0),
        ):
            with self.subTest(policy=name):
                row = policies[name]
                self.assertEqual(row["bits"], bits)
                self.assertEqual(row["grants_correct"], grants)
                self.assertEqual(row["unsafe"], unsafe)
                self.assertEqual(row["missed"], 1024 - grants)
        self.assertEqual(policies["first_four"]["errors_per_slot"], [0] * 4 + [128] * 4)
        self.assertEqual(policies["ready_now"]["errors_per_slot"], [64] * 8)
        self.assertEqual(policies["all_checks"]["complete_histories"], 256)

    def test_volume_bound_by_picking_the_cheapest_256_distances(self):
        # Each possible decoder answer has the same multiset of distances.
        # Ignore overlaps and take the cheapest 256 entries across all answers.
        costs = [sum(pattern) for pattern in product((0, 1), repeat=8)]
        for bits in range(9):
            ceiling = 2048 - sum(sorted(costs * (2**bits))[:256])
            self.assertEqual(r.volume_ceiling(bits), ceiling)
            self.assertEqual(self.report["correct_ceiling_by_bits"][bits], ceiling)
        affine = self.report["policy"]["affine"]
        self.assertEqual(affine["correct"], 1696)
        self.assertEqual(affine["distance"], {"0": 16, "1": 128, "2": 112})
        for a, b in combinations(r.affine(), 2):
            self.assertGreaterEqual((a ^ b).bit_count(), 4)

    def test_safe_code_preserves_the_largest_available_subset(self):
        table = self.tables["conservative"]
        self.assertCountEqual(table["answers"], self.report["conservative_masks"])
        patterns = [{i for i, x in enumerate(slots(m)) if x} for m in table["answers"]]
        total = 0
        for expected, code in zip(self.truth, table["messages"], strict=True):
            passed = {i for i, allowed in enumerate(expected) if allowed}
            self.assertLessEqual(patterns[code], passed)
            best = max(len(p) for p in patterns if p <= passed)
            self.assertEqual(len(patterns[code]), best)
            total += best
        self.assertEqual(total, 596)
        bound = self.report["safe_grants_bound_by_projection"]
        self.assertLessEqual(total, bound)
        self.assertLess(bound, self.report["safe_four_bits"]["grants_at_most"])

    def test_relaxed_bound_by_filling_each_history_size_separately(self):
        # All masks of size k fit equally many histories of size j. Allow every
        # mask to claim those histories independently, keeping the best rewards.
        relaxed = self.report["safe_four_bits"]
        counts = relaxed["relaxation_counts"]
        self.assertEqual(sum(counts), 15)
        reward = 0
        for size in range(1, 9):
            histories = list(combinations(range(8), size))
            rewards = []
            for k, count in enumerate(counts, 1):
                example = set(range(k))
                capacity = sum(example.issubset(h) for h in histories)
                rewards.extend([k] * (capacity * count))
            reward += sum(sorted(rewards, reverse=True)[: len(histories)])
        self.assertEqual(reward, relaxed["grants_at_most"])
        self.assertLessEqual(reward, 620)

    def test_decoder_is_frozen_before_the_first_history(self):
        decoded = []
        encoded = []

        def decide(code, fresh):
            self.assertFalse(encoded)
            decoded.append((code, fresh))
            return bool(code) == fresh.required

        def remember(rows):
            encoded.append(rows)
            return int(rows[0].acted)

        table = r.compile_table(remember, decide, 1)
        self.assertCountEqual(decoded, list(product((0, 1), UPDATES)))
        self.assertEqual(encoded, [audit(w) for w in range(256)])
        self.assertEqual(table["answers"], [0b10101010, 0b01010101])
        self.assertEqual(table["messages"], [1, 0] * 128)

    def test_score_an_explicit_submission_that_inverts_every_decision(self):
        table = {"bits": 8, "messages": list(range(256)), "answers": list(range(256))[::-1]}
        score = r.evaluate(table)
        self.assertEqual(score["correct"], 0)
        self.assertEqual((score["unsafe"], score["missed"]), (1024, 1024))
        self.assertEqual(score["complete_histories"], 0)
        self.assertEqual(score["distance"], {"8": 256})
        self.assertEqual(score["errors_per_slot"], [256] * 8)

    def test_submissions_may_repeat_answers_or_leave_a_symbol_unused(self):
        # Codes 1 and 2 both grant only the first check. Code 3 is never sent.
        table = {"bits": 2, "messages": [0, 1, 0, 2] * 64, "answers": [0, 1, 1, 255]}
        score = r.evaluate(table)
        self.assertEqual(score["grants_correct"], 128)
        self.assertEqual(score["unsafe"], 0)
        self.assertEqual(score["errors_per_slot"], [0] + [128] * 7)

    def test_reject_malformed_submissions(self):
        valid = {"bits": 1, "messages": [0] * 256, "answers": [0, 1]}
        for bad in (None, {}, {**valid, "extra": 0}):
            with self.assertRaises(ValueError):
                r.evaluate(bad)
        for field, values in (
            ("bits", (True, -1, 1.0, 9)),
            ("answers", ([0], [0, 1, 2], (0, 1), [False, 1], [-1, 0], [0, 256])),
            (
                "messages",
                ([0] * 255, [0] * 257, (0,) * 256, [True] * 256, [-1] * 256, [2] * 256),
            ),
        ):
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    r.evaluate({**valid, field: value})

    def test_reject_invalid_inputs_and_patterns(self):
        for func, end in ((r.history, 256), (r.update, 8), (r.volume_ceiling, 9)):
            for bad in (False, 1.0, -1, end):
                with self.assertRaises(ValueError):
                    func(bad)
        for bits in (True, -1, 9):
            with self.assertRaises(ValueError):
                r.compile_table(None, None, bits)
        with self.assertRaises(ValueError):
            r.compile_table(lambda rows: 0, lambda code, fresh: 1, 1)
        for patterns in (
            list(range(15)),
            list(range(1, 17)),
            [0, *range(15)],
            [False, *range(1, 16)],
            [*range(15), 256],
        ):
            with self.assertRaises(ValueError):
                r.compress(patterns)
