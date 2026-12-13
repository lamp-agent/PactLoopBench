"""Verify the max-min witness against the delayed task rather than its objective."""

import json
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from pactloop import balanced_retention as b
from pactloop import retention as r

RESULTS = Path(__file__).resolve().parents[1] / "results"


class Balance(unittest.TestCase):
    def test_each_check_in_each_policy(self):
        combined = Counter()
        for reverse in (False, True):
            record = b.table(reverse=reverse)
            self.assertEqual(record["bits"], 4)
            self.assertEqual(len(set(record["answers"])), 16)
            users = Counter()
            requirements = Counter()
            keys = Counter()
            for word, code in enumerate(record["messages"]):
                answer = record["answers"][code]
                self.assertEqual(answer & ~word, 0)
                self.assertEqual(
                    answer.bit_count(),
                    max(m.bit_count() for m in record["answers"] if m & word == m),
                )
                for i in range(8):
                    latest = r.update(i)
                    if answer & (1 << i):
                        self.assertTrue(r.authorize(r.history(word), latest))
                        keys[latest[:2]] += 1
                        users[latest.person] += 1
                        requirements[latest.person, latest.required] += 1
                        combined[i] += 1
            self.assertEqual(dict(users), {"Ivy": 298, "Theo": 298})
            self.assertEqual(sorted(keys.values()), [149] * 4)
            self.assertEqual(sorted(requirements.values()), [149] * 4)
        self.assertEqual(combined, dict.fromkeys(range(8), 149))

    def test_invalid_tie(self):
        with patch.dict(b.TIES, {0: 2}), self.assertRaises(ValueError):
            b.table()

    def test_report(self):
        table = json.loads((RESULTS / "balanced-table.json").read_bytes())
        report = json.loads((RESULTS / "balanced-retention.json").read_bytes())
        self.assertEqual(report, b.run())
        self.assertEqual(table, b.table())
        self.assertEqual(r.evaluate(table), report["direct"]["report"])
        self.assertEqual(report["original"]["grants_by_person"], [317, 279])
        self.assertEqual(report["direct"]["report"]["grants_correct"], 596)

    def test_exchange(self):
        first, second = b.table(), b.table(reverse=True)
        for w in range(256):
            self.assertEqual(b.swap(b.swap(w)), w)
            self.assertEqual(b.swap(w).bit_count(), w.bit_count())
            y = first["answers"][first["messages"][b.swap(w)]]
            self.assertEqual(second["answers"][second["messages"][w]], b.swap(y))
