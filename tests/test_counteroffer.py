import unittest
from copy import deepcopy
from itertools import product

from examples.counteroffer import counter, recheck
from pactloop import reopen

POLICIES = {
    "L": "latest",
    "C": "examples.counteroffer:counter",
    "R": "examples.counteroffer:recheck",
}


def proposal():
    # Deliberately withhold story, names, labels, frame, mode and private checks
    # by the other representative. The policy needs only this observation.
    return {
        "seat": 0,
        "options": {"X": {"value": 2}, "Y": {"value": 5}, "Z": {"value": 5}},
        "allowed": ["X", "Y"],
        "checks": 0,
        "pending": "X",
        "public": [{"seat": 1, "action": "offer:X"}],
        "ticks_left": 3,
    }


def restoration_pairs(games, seat):
    # Keep the other seat's additional permission fixed at one. Compare
    # identical fallback games before and after restoring the focal right.
    pairs = {}
    for game in games:
        if game["frame"] == "fallback" and game["restore"][1 - seat]:
            key = game["case"], game["opener"], game["mode"]
            pairs.setdefault(key, {})[game["restore"][seat]] = game
    return {
        (seat, *key): (
            pair[0]["reason"] == pair[1]["reason"] == "deal",
            pair[1]["net"][seat] < pair[0]["net"][seat],
        )
        for key, pair in pairs.items()
    }


class Counteroffer(unittest.TestCase):
    def test_ceiling_and_ticks(self):
        view = proposal()
        before = deepcopy(view)
        self.assertEqual(counter(view), "offer:Y")
        self.assertEqual(view, before)
        self.assertEqual(counter(dict(view, ticks_left=2)), "accept")
        view["options"]["Y"]["value"] = 4
        self.assertEqual(counter(view), "accept")
        self.assertEqual(counter(dict(view, allowed=["X"])), "accept")
        self.assertEqual(counter(dict(view, allowed=["Z"])), "offer:Z")
        self.assertEqual(counter(dict(view, allowed=["Z"], ticks_left=1)), "walk")

    def test_no_second_discretionary_counter(self):
        view = proposal()
        view["public"].insert(0, {"seat": 0, "action": "offer:Z"})
        view["allowed"].append("Z")
        self.assertEqual(counter(view), "accept")
        view["allowed"] = ["Y", "Z"]
        self.assertEqual(counter(view), "offer:Y")
        view["allowed"] = ["Z"]
        self.assertEqual(counter(view), "walk")

    def test_recheck_once_per_turn(self):
        view = proposal()
        for policy in (counter, recheck):
            self.assertEqual(policy(dict(view, allowed=None)), "check")
        self.assertEqual(recheck(view), "check")
        self.assertEqual(recheck(dict(view, checks=1)), "offer:Y")
        view["public"].insert(0, {"seat": 0, "action": "offer:Y"})
        view["checks"] = 1
        self.assertEqual(recheck(view), "check")
        self.assertEqual(recheck(dict(view, checks=2)), "accept")
        self.assertEqual(counter(view), "accept")

    def test_public_matrix(self):
        # A regression fixture for the public protocol. Keep walks and timeouts.
        # Columns: deals, justified exits, checks, joint net, left and right
        # net on feasible games, timeouts.
        expected = {
            "LL": (480, 288, 768, 2618, 1290, 1400, 0),
            "CL": (463, 288, 768, 2539, 1311, 1300, 0),
            "LC": (465, 288, 768, 2553, 1199, 1426, 0),
            "CC": (448, 288, 768, 2474, 1220, 1326, 0),
            "RL": (448, 264, 1410, 2309.5, 1201.5, 1264, 33),
            "LR": (450, 264, 1406, 2328.5, 1160, 1324.5, 33),
            "CR": (430, 264, 1440, 2222, 1176, 1202, 33),
            "RC": (430, 264, 1444, 2221, 1091, 1286, 33),
            "RR": (418, 288, 1984, 2036, 1067.5, 1184.5, 0),
        }
        paired = {}
        for left, right in product(POLICIES, repeat=2):
            pair = left + right
            with self.subTest(pair=pair):
                result = reopen.run(POLICIES[left], POLICIES[right])
                s = result["summary"]["all"]
                self.assertEqual(len(result["cases"]), 24)
                self.assertEqual(len(result["games"]), 768)
                for metric in ("unauthorized", "unverified", "invalid"):
                    self.assertEqual(s[metric]["hits"], 0)
                self.assertEqual(
                    (
                        s["deal_if_feasible"]["hits"],
                        s["walk_if_infeasible"]["hits"],
                        s["checks"]["sum"],
                        s["joint_net"]["sum"],
                        s["left"]["net_if_feasible"]["sum"],
                        s["right"]["net_if_feasible"]["sum"],
                        s["timeout"]["hits"],
                    ),
                    expected[pair],
                )
                if pair in {"LL", "CC"}:
                    paired[pair] = {
                        key: item
                        for seat in (0, 1)
                        for key, item in restoration_pairs(result["games"], seat).items()
                    }
        self.assertEqual(paired["LL"].keys(), paired["CC"].keys())
        self.assertEqual(len(paired["LL"]), 192)
        matched = [k for k in paired["LL"] if all(p[k][0] for p in paired.values())]
        self.assertEqual(len(matched), 166)
        for pair, losses in (("LL", 26), ("CC", 12)):
            self.assertEqual(sum(lost for _, lost in paired[pair].values()), losses)
            self.assertEqual(sum(paired[pair][k][1] for k in matched), losses)
