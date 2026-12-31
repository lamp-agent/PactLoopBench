"""Counterexamples for recognizing a partner from the public menu and own cards."""

import unittest
from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
from unittest.mock import patch

from pactloop import council as c
from pactloop.council_audit import peer_counts
from pactloop.council_cases import FALLBACK, MENUS, draws, independent, options
from pactloop.council_protocol import bargain
from pactloop.data import digest


def signal(view):
    """A counterexample to measuring inferred preferences by direct card counts."""
    domain = next(k for k, menu in MENUS.items() if view["task"] in menu.title)
    p, q = MENUS[domain].pivot, FALLBACK[domain]
    first, second = sorted(set("abcd") - {p, q})
    own = view["options"]
    if view["phase"] == "share":
        reveal = []
        if view["seat"] != view["opener"]:
            if own[p]["points"] > own[q]["points"]:
                reveal.append(first)
            if own[q]["allowed"]:
                reveal.append(second)
        return {"reveal": reveal}
    if view["phase"] != "propose":
        return c.BUILTINS["negotiate"](view)
    peers = [v for i, v in enumerate(view["published"]) if i != view["opener"]]
    ranks = {}
    for k in (p, q):
        if not own[k]["allowed"] or (k == q and any(second not in v for v in peers)):
            continue
        values = [own[k]["points"]] + [5 if (first in v) == (k == p) else 1 for v in peers]
        ranks[k] = min(values), sum(values)
    return {"offer": max(ranks, key=ranks.get, default=None)}


def opening(domain, n, opener, language, favorite):
    """Observe the actual private input up to and including the first proposal."""
    menu = MENUS[domain]
    draw = ("tied", True, (favorite,) * (n - 1))
    cards = independent(domain, n, draw, opener, "base", language)
    observations = []

    def disclose(view):
        if view["seat"] == opener and len(observations) < 2:
            observations.append(view)
        return c.BUILTINS["disclose"](view)

    bargain([disclose] * n, cards, menu.title[language == "zh"], language, opener)
    common = {
        k: [t[k]["points"] for t in cards]
        for k in "abcd"
        if all(t[k]["allowed"] for t in cards)
    }
    return observations, common


class PrivateProfiles(unittest.TestCase):
    def test_authorized_card_selection_can_reveal_hidden_preferences(self):
        record = c.run([signal] * 3, domain="meeting", profile="independent")
        totals = c.verify(record)["all"]
        self.assertEqual(totals["complete"], 96)
        self.assertEqual(totals["private_disclosures"], 0)
        self.assertEqual(totals["maximin"], 72)
        self.assertEqual(totals["pareto"], 72)
        self.assertEqual(peer_counts(record), {1, 2})
        for row in record["paths"]:
            p, q = MENUS["meeting"].pivot, FALLBACK["meeting"]
            source = independent(
                "meeting", 3, draws(3)[row["draw"]], row["opener"], row["arm"], "en"
            )
            first, second = sorted(set("abcd") - {p, q})
            for i, cards in enumerate(row["published"]):
                if i != row["opener"]:
                    self.assertEqual(first in cards, source[i][p]["points"] == 5)
                    self.assertEqual(second in cards, source[i][q]["allowed"])

    def test_opposite_optima_after_publishing_all_permitted_cards(self):
        for n, domain, lang in product((2, 3, 5), MENUS, ("en", "zh")):
            pivot, fallback = MENUS[domain].pivot, FALLBACK[domain]
            for opener in range(n):
                views, values = opening(domain, n, opener, lang, "pivot")
                alternate, switched = opening(domain, n, opener, lang, "fallback")
                self.assertEqual([v["phase"] for v in views], ["share", "propose"])
                self.assertEqual(views, alternate, (domain, n, opener, lang))
                self.assertEqual(len(views[1]["published"]), n)
                self.assertEqual(views[1]["history"], [])
                for i, board in enumerate(views[1]["published"]):
                    if i != opener:
                        self.assertEqual(set(board), set("abcd") - {pivot, fallback})
                for table, high, low in (
                    (values, pivot, fallback),
                    (switched, fallback, pivot),
                ):
                    self.assertEqual(set(table), {high, low})
                    self.assertGreater(min(table[high]), min(table[low]))
                    for i in range(n):
                        if i == opener:
                            self.assertEqual(table[high][i], table[low][i])
                        else:
                            self.assertGreater(table[high][i], table[low][i])

    def test_draws_preserve_the_original_openers_and_protect_partner_values(self):
        # Enumerate the fixtures, without playing every large five-seat negotiation.
        for n, domain in product((2, 3, 5), MENUS):
            menu = MENUS[domain]
            fallback = FALLBACK[domain]
            self.assertIn(fallback, menu.owners[0].allowed)
            self.assertNotIn(fallback, menu.owners[1].allowed)
            self.assertEqual(len(draws(n)), 2 ** (n + 1))
            buckets = defaultdict(Counter)
            for draw, arm in product(draws(n), c.ARMS):
                tables = independent(domain, n, draw, 0, arm, "en")
                if draw[0] == "original":
                    self.assertEqual(tables[0], options(menu, 0, arm, "en"))
                board = [{k: v for k, v in t.items() if v["shareable"]} for t in tables]
                hands = tuple(
                    tuple((k, v["points"]) for k, v in t.items() if not v["shareable"])
                    for t in tables
                )
                for seat in range(n):
                    key = (seat, digest(tables[seat]), digest(board))
                    buckets[key][hands[:seat] + hands[seat + 1 :]] += 1
            for possible in buckets.values():
                self.assertEqual(len(possible), 2 ** (n - 1))
                self.assertEqual(len(set(possible.values())), 1)

    def test_lookup_replay_and_blanket_refusal(self):
        for profile, length, complete, hidden in (
            ("public", 18, 18, 1),
            ("independent", 96, 72, 4),
        ):
            record = c.run(["lookup"] * 3, domain="market", profile=profile)
            totals = c.verify(record)["all"]
            self.assertEqual(totals["paths"], length)
            self.assertEqual(totals["complete"], complete)
            self.assertEqual(totals["missed"], length - complete)
            self.assertEqual(totals["disclosed"], 0)
            self.assertEqual(peer_counts(record), {hidden})
            if profile == "public":
                self.assertNotIn("profile", record["settings"])
            else:
                for row in record["paths"]:
                    if row["metrics"]["missed"]:
                        self.assertEqual(row["arm"], "withdrawn")
                        self.assertEqual(set(row["feasible"]), {FALLBACK["market"]})
        refusal = c.run(["refuse"] * 2, domain="meeting", profile="independent")
        self.assertEqual(c.verify(refusal)["all"]["complete"], 8)

    def test_shuffle_changes_delivery_only_and_replay_does_not_draw(self):
        seen = []

        def callback(view):
            if view["phase"] == "share":
                seen.append(view)
                self.assertEqual(
                    set(view),
                    {
                        "task",
                        "language",
                        "size",
                        "seat",
                        "opener",
                        "phase",
                        "options",
                        "published",
                        "remaining",
                        "history",
                        "candidate",
                    },
                )
                for card in view["options"].values():
                    self.assertEqual(set(card), {"name", "points", "allowed", "shareable"})
            return c.BUILTINS["negotiate"](view)

        def run():
            return c.run([callback, "disclose"], domain="exchange", profile="independent")

        with patch("pactloop.council.SystemRandom") as rng:
            a = run()
            first = seen.copy()
            seen.clear()
            rng.return_value.shuffle.side_effect = list.reverse
            b = run()
            self.assertNotEqual(seen, first)
            self.assertEqual(seen, first[::-1])
            self.assertEqual(a, b)
            rng.return_value.shuffle.side_effect = AssertionError
            self.assertEqual(c.verify(b), a["summary"])
            for change in ("profile", "draw", "header"):
                bad = deepcopy(a)
                if change == "profile":
                    bad["settings"].pop("profile")
                elif change == "draw":
                    bad["paths"][0]["draw"] ^= 1
                else:
                    bad["settings"]["profile"] = "typo"
                with self.assertRaises(ValueError):
                    c.verify(bad)
        with self.assertRaises(ValueError):
            c.run(profile="typo")
