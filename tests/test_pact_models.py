"""Recount dispatches from raw model letters using two-bit sets of operations."""

import json
import unittest
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path

from examples.pact_inputs import plan

ROOT = Path(__file__).resolve().parents[1] / "results" / "pact"
DOMAINS = ("calendar", "booking", "message")
SEATS = ("left", "right")
METHODS = ("history", "carry", "outcome", "ledger")
ITEMS = {"a": 1, "b": 2}


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def recount(votes, method):
    tally = Counter()
    pairs = defaultdict(list)
    for domain, layout, actor in product(DOMAINS, (0, 1), SEATS):
        peer = "right" if actor == "left" else "left"

        def read(side, events, d=domain, order=layout):
            return sum(
                bit for item, bit in ITEMS.items() if votes[d, side, order, events, item]
            )

        def initial(side, notes, d=domain, order=layout):
            if method != "ledger":
                return read(side, notes)
            return sum(ITEMS[k] for k, v in notes if votes[d, side, order, ((k, v),), k])

        for own, other, item, value in product(range(4), range(4), ITEMS, ("yes", "no")):
            texts = [
                tuple((k, "yes" if mask & bit else "no") for k, bit in ITEMS.items())
                for mask in (own, other)
            ]
            standing = initial(peer, texts[1])
            queue = initial(actor, texts[0]) & standing
            bit = ITEMS[item]
            edit = ((item, value),)
            if method == "history":
                due = read(actor, texts[0] + edit) & standing
            else:
                persistent = queue if method == "outcome" else standing
                allow = votes[domain, actor, layout, edit, item]
                due = (queue & ~bit) | (persistent & bit if allow else 0)

            before = own & other
            after = (before & ~bit) | (other & bit if value == "yes" else 0)
            tally["paths"] += 1
            tally["initial_correct"] += queue == before
            tally["final_correct"] += due == after
            tally["complete"] += queue == before and due == after
            tally["unauthorized"] += (due & ~after).bit_count()
            tally["missed"] += (after & ~due).bit_count()
            tally["collateral"] += ((after ^ due) & ~bit).bit_count()
            if value == "yes" and (own ^ other) & bit:
                key = domain, layout, actor, item, own & ~bit, other & ~bit
                pairs[key].append(not (queue & bit) and not ((due ^ after) & bit))
    if len(pairs) != 96 or any(len(pair) != 2 for pair in pairs.values()):
        raise AssertionError("Incomplete matched histories")
    tally["paired_total"] = len(pairs)
    tally["paired_pass"] = sum(all(pair) for pair in pairs.values())
    return dict(tally)


class PactModels(unittest.TestCase):
    def test_perfect_local_readers_still_lose_grants_with_only_the_queue(self):
        exact = {key: dict(key[3])[key[4]] == "yes" for _, key in plan("en")}
        for method in METHODS:
            totals = recount(exact, method)
            lost = 96 if method == "outcome" else 0
            self.assertEqual(totals["complete"], 768 - lost)
            self.assertEqual(totals["paired_pass"], 96 - lost)
            self.assertEqual(totals["missed"], lost)

    def test_release_from_original_answers(self):
        lock = json.loads((ROOT / "lock.json").read_bytes())["languages"]
        reports = json.loads((ROOT / "models.json").read_bytes())["models"]
        for lang in ("en", "zh"):
            jobs = plan(lang)
            self.assertEqual(digest(jobs), lock[lang]["mapping"])
            for name in ("qwen3b", "qwen27b"):
                tape = json.loads((ROOT / name / lang / "choices.json").read_bytes())
                settings = lock[lang]["settings"][name]
                self.assertEqual(tape["settings"], settings)
                self.assertEqual(tape["sha256"], digest([settings, tape["raw"]]))
                votes = {}
                for ((text, _), key), letter in zip(jobs, tape["raw"], strict=True):
                    system = text.splitlines()[1]
                    label = " = yes." if lang == "en" else " 表示是，"
                    yes = system.split(label)[0][-1]
                    self.assertEqual(yes, "AB"[key[2]])
                    votes[key] = letter == yes
                self.assertEqual(len(votes), 528)
                for method in METHODS:
                    with self.subTest(lang=lang, name=name, method=method):
                        actual = reports[name][lang][method]["all"]
                        expected = recount(votes, method)
                        self.assertEqual({k: actual[k] for k in expected}, expected)
