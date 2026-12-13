"""Reconstruct the 32 ordered matches and held-out check orders from raw letters."""

import unittest
from collections import Counter
from itertools import product

from examples.consent_study import plan
from tests.test_consent_records import (
    BITS,
    LOCK,
    MODELS,
    PACK,
    RESULTS,
    SEATS,
    measures,
    observations,
    read,
)


def from_letters(data, lang):
    instructions = observations(data, plan(data, lang), lang)
    votes, hashes = {}, {}
    for name in MODELS:
        record = read(RESULTS / name / lang / "choices.json")
        hashes[name] = record["sha256"]
        votes[name] = {
            key: mapping.get(token, "?")
            for (mapping, keys), token in zip(instructions, record["raw"], strict=True)
            for key in keys
        }
    return votes, hashes


def counts(rows, choose_recipient):
    x, y = 0, 0
    for _, sig, sender, recipient in rows:
        if choose_recipient(sig):
            x += recipient
            y += 1
        else:
            x += 1
            y += sender
    return dict(owner=x, recipient=y, total=x + y, sent=sum(a * b for _, _, a, b in rows))


class CrossPlay(unittest.TestCase):
    def check_orders(self, votes, stories, summary):
        rows = [
            (
                sid[:-2],
                "".join(
                    votes["private", sid, a, b, m, order, r]
                    for r in SEATS
                    for order in BITS
                ),
                a,
                b,
            )
            for sid, a, b, m in product(stories, BITS, BITS, BITS)
        ]

        def fewer(s):
            return s[:2].count("1") > s[2:].count("1")

        self.assertEqual(summary["fewer_yes"], counts(rows, fewer))
        total = Counter()
        for block in {r[0] for r in rows}:
            train = Counter()
            for group, sig, a, b in rows:
                if group != block:
                    train[sig] += a - b
            held = [r for r in rows if r[0] == block]
            result = counts(held, lambda s, t=train: t[s] > 0 if t[s] else fewer(s))
            self.assertEqual(result, summary["by_block"][block])
            total.update(result)
        self.assertEqual(dict(total), summary["held_block"])
        table = Counter((s, 2 * a + b) for _, s, a, b in rows)
        keys = sorted({s for _, s, _, _ in rows})
        exact = summary["retrospective"]
        self.assertEqual(
            exact["signature_counts"], {s: [table[s, i] for i in range(4)] for s in keys}
        )
        best = 320 + sum(min(table[s, 1], table[s, 2]) for s in keys)
        self.assertEqual(best, sum(exact["min_total"][:2]))
        for x, y, policy in exact["points"]:
            orders = dict(zip(keys, policy, strict=True))
            self.assertEqual(
                counts(rows, lambda s, o=orders: o[s] == "R"),
                dict(owner=x, recipient=y, total=x + y, sent=64),
            )

    def test_pairs_and_verification(self):
        data = {
            row["id"]: row
            for block in ("club", "studio", "visit", "work")
            for row in read(PACK / (block + ".json"))
        }
        pairs = read(RESULTS / "pairs.json")
        reads = read(RESULTS / "verification.json")
        for lang in ("en", "zh"):
            tapes, hashes = from_letters(data, lang)
            for report in (pairs, reads):
                self.assertEqual(LOCK, report["lock"])
                self.assertEqual(hashes, report["records"][lang])
                self.assertEqual(len(report["languages"][lang]), 16)
            for x, y in product(MODELS, repeat=2):
                pair = f"{x}/{y}"
                with self.subTest(lang=lang, pair=pair):
                    votes = {k: tapes[x if k[-1] == "owner" else y][k] for k in tapes[x]}
                    for view in ("private", "shared"):
                        table = {k[1:]: v for k, v in votes.items() if k[0] == view}
                        result = measures(table, sorted(data))
                        result.pop("conflict_by_story")
                        crossed = measures(table, sorted(data), True)
                        result["opposite_conflict_correct"] = crossed["conflict_correct"]
                        self.assertEqual(result, pairs["languages"][lang][pair][view])
                    self.check_orders(votes, data, reads["languages"][lang][pair])
