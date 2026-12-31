"""Post-hoc comparisons of authorized card sharing outside the reference scores."""

import unittest
from collections import Counter
from itertools import product
from pathlib import Path

from pactloop.council_cases import MENUS, options
from pactloop.council_protocol import BUILTINS, bargain

DISCLOSURES = ("disclose", "warn")


def play(cards, opener, name):
    result = bargain([BUILTINS[name]] * len(cards), cards, "Card sharing", "en", opener)
    plan = result["service"]["plan"]
    points = [user[plan]["points"] for user in cards] if plan else [0] * len(cards)
    return plan, sum(points), min(points), sum(map(len, result["published"]))


def count(full, warn):
    return {
        "paths": 1,
        "full_cards": full[3],
        "warn_cards": warn[3],
        "changed": int(full[0] != warn[0]),
        "welfare_down": int(full[1] > warn[1]),
        "floor_down": int(full[2] > warn[2]),
    }


class CardSharing(unittest.TestCase):
    def check_doc(self, name, totals):
        doc = (Path(__file__).resolve().parents[1] / "docs" / "council.md").read_text(
            encoding="utf8"
        )
        values = " | ".join(str(v) for v in totals.values())
        self.assertIn(f"| {name} | {values} |", doc)

    def test_same_authority_shifted_scores(self):
        for name, shifts in [("Published", [0]), ("Shifted", [1, 2, 3])]:
            totals = Counter()
            for n in (2, 3, 5):
                # Hold the owner order fixed in the supplementary comparison.
                rotations = range(n) if name == "Published" else [0]
                grid = product(
                    MENUS.values(), ("base", "withdrawn"), rotations, range(n), shifts
                )
                for menu, arm, r, opener, k in grid:
                    users = [options(menu, (i + r) % n, arm, "en") for i in range(n)]
                    for user in users:
                        values = [option["points"] for option in user.values()]
                        for i, option in enumerate(user.values()):
                            option["points"] = values[(i + k) % 4]
                    full, warn = (play(users, opener, x) for x in DISCLOSURES)
                    self.assertGreater(full[3], warn[3])
                    totals.update(count(full, warn))
            self.check_doc(name, totals)

    def test_two_permitted_options(self):
        # Independently derive each first proposal from two known numbers and
        # two estimates. Both alternative plans are authorized and accepted.
        totals = Counter()
        for profile in product(range(1, 6), repeat=4):
            own, partner = profile[:2], profile[2:]
            users = [
                {
                    k: {
                        "name": k,
                        "points": value,
                        "allowed": k in "ab",
                        "shareable": k in "ab",
                    }
                    for k, value in zip("abcd", scores + (1, 1), strict=True)
                }
                for scores in [own, partner]
            ]
            observed = []
            for policy in DISCLOSURES:
                estimate = (
                    partner if policy == "disclose" else tuple(min(3, v) for v in partner)
                )
                ranks = [(min(a, b), a + b, a) for a, b in zip(own, estimate, strict=True)]
                pick = int(ranks[1] > ranks[0])
                cards = 4 if policy == "disclose" else sum(v < 3 for v in profile)
                declared = play(users, 0, policy)
                self.assertEqual(
                    declared,
                    (
                        "ab"[pick],
                        own[pick] + partner[pick],
                        min(own[pick], partner[pick]),
                        cards,
                    ),
                )
                observed.append(declared)
            totals.update(count(*observed))
        self.check_doc("Two options", totals)
