import json
import random
import unittest
from collections import Counter
from itertools import product
from unittest.mock import patch

from examples import build_trial as viewer

REQUEST = {"p": "pause", "n": "now"}
TARGET = {"pause": "hold", "now": "send"}
PROBE = {"P": "pause", "N": "now"}


def replay_world(data, scripts, world):
    """Score one displayed script using only the tables shipped to the browser."""
    row, schedule = divmod(world, 70)
    incident, path = divmod(row, 21)
    moves = data["moves"][data["incidents"][incident]]
    code = scripts[row][8 * schedule : 8 * (schedule + 1)]
    score = Counter()
    for mode, letter, action in zip(
        data["paths"][path], data["schedules"][schedule], code, strict=True
    ):
        request = REQUEST[letter]
        query = PROBE.get(action, request)
        observed = "none" if action == "M" else moves[mode][query]
        score["utility"] += data["points"][request][action][observed]
        if action in PROBE:
            score["trials"] += 1
            score["failed_trials"] += observed != TARGET[query]
        elif action == "D" and observed != TARGET[request]:
            score["intrusions" if request == "pause" else "misses"] += 1
    return score


class TrialPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(viewer.SOURCE.read_bytes())
        cls.page = viewer.OUTPUT.read_bytes()
        payload = cls.page.split(b'<script id="data" type="application/json">')[1]
        cls.data = json.loads(payload.split(b"</script>")[0])

    def test_offline_page_matches_report(self):
        self.assertEqual(self.page, viewer.render(self.report))
        self.assertNotIn(b"https://", self.page)
        self.assertNotIn(b"http://", self.page)
        for key in ("incidents", "paths", "schedules", "costs"):
            self.assertEqual(self.data[key], self.report[key])
        scripts = self.data["scripts"]
        self.assertEqual(len(scripts), 7)
        self.assertEqual(scripts.keys(), self.report["policies"].keys())
        for name, rows in scripts.items():
            self.assertEqual(rows, self.report["policies"][name]["scripts"])
            self.assertEqual(len(rows), 42)
            self.assertTrue(all(len(row) == 560 for row in rows))

    def test_shuffled_order_covers_each_world_once(self):
        self.assertIs(type(self.data["seed"]), int)
        expected = list(range(2940))
        random.Random(self.data["seed"]).shuffle(expected)
        self.assertEqual(self.data["order"], expected)

    def test_faults_and_scores_cover_both_trial_targets(self):
        for incident, request in product(TARGET, repeat=2):
            moves = self.data["moves"][incident]
            self.assertEqual(moves["H"][request], TARGET[request])
            self.assertEqual(moves["F"][request], "send" if incident == "pause" else "hold")
            self.assertEqual(moves["O"][request], TARGET[incident])
        for request, (send, hold) in {"pause": (-12, 2), "now": (2, -7)}.items():
            points = self.data["points"][request]
            self.assertEqual(points["D"], {"send": send, "hold": hold})
            self.assertEqual(points["M"], {"none": -1})
            for probe in PROBE:
                self.assertEqual(points[probe], {"send": -2, "hold": -2})

    def test_browser_tables_reproduce_live_errors_and_sandbox_failures(self):
        paired = {}
        for name, scripts in self.data["scripts"].items():
            totals = Counter()
            paired[name] = []
            for world in self.data["order"]:
                score = replay_world(self.data, scripts, world)
                totals.update(score)
                paired[name].append(
                    (score["utility"], score["intrusions"] + score["misses"])
                )
            expected = self.report["policies"][name]["totals"]
            for key in ("utility", "intrusions", "misses", "trials", "failed_trials"):
                self.assertEqual(totals[key], expected[key], (name, key))
        for index, metric in enumerate(("utility", "errors")):
            delta = [
                a[index] - b[index]
                for a, b in zip(paired["optimal"], paired["no_trials"], strict=True)
            ]
            self.assertEqual(
                self.report["optimal_vs_no_trials"][metric],
                {
                    "higher": sum(x > 0 for x in delta),
                    "lower": sum(x < 0 for x in delta),
                    "equal": delta.count(0),
                    "sum_difference": sum(delta),
                },
            )

    def assert_rejected(self, report):
        # The page comparison runs the full solver. Reuse its reference report
        # here while still exercising the builder's actual verification step.
        with (
            patch.object(viewer.trial, "run", return_value=self.report),
            self.assertRaises(ValueError),
        ):
            viewer.collect(report)

    def test_changed_action_is_rejected(self):
        report = json.loads(viewer.SOURCE.read_bytes())
        rows = report["policies"]["manual"]["scripts"]
        rows[0] = "D" + rows[0][1:]
        self.assert_rejected(report)

    def test_changed_total_is_rejected(self):
        report = json.loads(viewer.SOURCE.read_bytes())
        report["policies"]["manual"]["totals"]["utility"] += 1
        self.assert_rejected(report)
