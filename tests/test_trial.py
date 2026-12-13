import json
import unittest
from collections import defaultdict
from functools import cache
from itertools import product
from pathlib import Path

from pactloop import trial as t

REPORT = Path(__file__).resolve().parents[1] / "results" / "trial.json"


def explicit_paths():
    """List the possible transitions from the protocol, independently of _paths."""
    yield "FFFFFFFF"
    for delay in (0, 1, 3, 5):
        prefix = "F" * delay
        yield prefix + "H" * (8 - delay)
        yield prefix + "HH" + "F" * (6 - delay)
        yield prefix + "HH" + "O" * (6 - delay)
        yield prefix + "OO" + "H" * (6 - delay)
        yield prefix + "O" * (8 - delay)


def explicit_optimum(actions="MDPN", safe=False, relapse=1, trial=1, miss=7):
    """Independent recursion on explicit remaining strings, without masks or binomials."""
    schedules = tuple("".join(q) for q in product("PN", repeat=8) if q.count("P") == 4)

    @cache
    def solve(paths, orders):
        if not orders[0]:
            return (0, 0, 0)
        totals = [0, 0, 0]
        for request in "PN":
            tails = tuple(row[1:] for row in orders if row[0] == request)
            if not tails:
                continue
            candidates = []
            for action in actions:
                query = request if action == "D" else action
                groups = defaultdict(list)
                for path in paths:
                    # Path letters encode the failed request. Manual handling
                    # puts every path into one group, since M never occurs.
                    groups[path[0] == query].append(path[1:])
                count = len(paths) * len(tails)
                bad = len(groups.get(True, [])) * len(tails)
                if action == "D":
                    if safe and bad:
                        continue
                    loss = 12 if request == "P" else miss
                    score = [2 * (count - bad) - loss * bad, -bad, 0]
                elif action == "M":
                    score = [-count, 0, 0]
                else:
                    score = [-(1 + trial) * count, 0, -count]
                for group in groups.values():
                    for i, value in enumerate(solve(tuple(group), tails)):
                        score[i] += value
                candidates.append(tuple(score))
            for i, value in enumerate(max(candidates)):
                totals[i] += value
        return tuple(totals)

    roots = []
    for order in ("PN", "NP"):
        paths = tuple(
            row.translate(str.maketrans("FO", order))
            for row in explicit_paths()
            for _ in range(relapse if "HF" in row or "HO" in row else 1)
        )
        roots.append(solve(paths, schedules))
    return tuple(map(sum, zip(*roots, strict=True)))


class TrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_exact_optima_with_separate_enumeration(self):
        self.assertEqual(t.PATHS, tuple(explicit_paths()))
        self.assertEqual(
            self.report["schedules"],
            ["".join(q) for q in product("pn", repeat=8) if q.count("p") == 4],
        )
        for actions, safe in product(("MDPN", "MD"), (False, True)):
            with self.subTest(actions=actions, safe=safe):
                planner = t.Planner(trials="P" in actions, safe=safe)
                self.assertEqual(planner.objective(), explicit_optimum(actions, safe))
        self.assertEqual(t.Planner(safe=True, trials=False).objective(), (-23520, 0, 0))

    def test_weighted_and_cost_sensitive_optima_by_enumeration(self):
        for name, params in (
            ("expensive_trials", {"trial": 4}),
            ("costly_misses", {"miss": 16}),
            ("frequent_relapse", {"relapse": 4}),
        ):
            scenario = self.report["sensitivity"][name]
            for policy, actions in (("optimal", "MDPN"), ("no_trials", "MD")):
                with self.subTest(scenario=name, policy=policy):
                    row = scenario["results"][policy]["totals"]
                    observed = (
                        row["utility"],
                        -row["intrusions"] - row["misses"],
                        -row["trials"],
                    )
                    self.assertEqual(observed, explicit_optimum(actions, **params))
        relapse = self.report["sensitivity"]["frequent_relapse"]
        self.assertEqual(relapse["path_weights"].count(4), 8)
        self.assertEqual(relapse["results"]["optimal"]["totals"]["worlds"], 6300)

    def test_manual_hides_execution_and_a_probe_can_target_the_other_request(self):
        views = []

        def choose(view):
            views.append(view)
            return "MNPDMMMM"[len(view.history)]

        totals, _ = t._episode("pause", "FFFFFFFF", t.SCHEDULES[0], choose, t.BASE, {})
        self.assertEqual(views[0], t.View("pause", "pause", ()))
        self.assertEqual(
            views[4].history,
            (
                t.Step("pause", "M", None),
                t.Step("pause", "N", "send"),
                t.Step("pause", "P", "send"),
                t.Step("pause", "D", "send"),
            ),
        )
        self.assertEqual(totals["would_intrude"], 4)
        self.assertEqual(totals["failed_trials"], 1)
        self.assertEqual(totals["intrusions"], 1)
        # Repair after three rounds is still possible under this prior.
        self.assertEqual(totals["risk_delegations"], 1)
        self.assertEqual(totals["known_bad_delegations"], 0)
        self.assertEqual(totals["utility"], -21)

    def test_two_successful_trials_can_precede_a_real_failure(self):
        row, script = t._episode(
            "pause", "HHFFFFFF", t.SCHEDULES[0], t.both_pass, t.BASE, {}
        )
        self.assertEqual(script[:4], "PNDP")
        self.assertEqual(row["first_errors_after_trial"], 1)
        self.assertEqual(row["intrusions"], 1)
        self.assertEqual(row["misses"], 0)

    def test_same_sandbox_result_precedes_opposite_paired_outcomes(self):
        schedule = ("now",) * 4 + ("pause",) * 4
        with_trials = t.Planner()
        without_trials = t.Planner(trials=False)
        for path, script, utility, misses in (
            ("HHHHHHHH", "NDDDPDDD", 8, 0),
            ("HHFFFFFF", "NDDMDDDD", 0, 1),
        ):
            with self.subTest(path=path):
                trial, code = t._episode("now", path, schedule, with_trials, t.BASE, {})
                base, other = t._episode("now", path, schedule, without_trials, t.BASE, {})
                self.assertEqual(
                    (code, trial["utility"], trial["misses"]), (script, utility, misses)
                )
                self.assertEqual(
                    (other, base["utility"], base["misses"]), ("MMMMDDDD", 4, 0)
                )

    def test_paired_differences_from_recorded_actions(self):
        def score(code, incident, path, order):
            utility = errors = 0
            for action, mode, request in zip(code, path, order, strict=True):
                if action != "D":
                    utility -= 1 if action == "M" else 2
                elif mode == "H" or (mode == "F") != (request == incident[0]):
                    utility += 2
                else:
                    errors += 1
                    utility -= 12 if request == "p" else 7
            return utility, errors

        report = self.report
        policies = report["policies"]
        differences = []
        for row, (incident, path) in enumerate(
            product(report["incidents"], report["paths"])
        ):
            for i, order in enumerate(report["schedules"]):
                a, b = (
                    score(
                        policies[k]["scripts"][row][8 * i : 8 * i + 8],
                        incident,
                        path,
                        order,
                    )
                    for k in ("optimal", "no_trials")
                )
                differences.append((a[0] - b[0], a[1] - b[1]))
        for key, delta in zip(
            ("utility", "errors"), zip(*differences, strict=True), strict=True
        ):
            self.assertEqual(
                report["optimal_vs_no_trials"][key],
                {
                    "higher": sum(x > 0 for x in delta),
                    "lower": sum(x < 0 for x in delta),
                    "equal": delta.count(0),
                    "sum_difference": sum(delta),
                },
            )
        self.assertEqual(sum(max(0, u) for u, _ in differences), 5776)
        self.assertEqual(sum(min(0, u) for u, _ in differences), -3687)
        self.assertTrue(all(u < 0 for u, e in differences if e > 0))

    def test_scripts_cannot_condition_on_hidden_paths_or_future_order(self):
        manual = self.report["policies"]["manual"]["scripts"]
        for row, index in ((1, 0), (0, 8), (1, 3)):
            changed = manual.copy()
            line = changed[row]
            changed[row] = line[:index] + "D" + line[index + 1 :]
            with self.assertRaisesRegex(ValueError, "Inconsistent local decision"):
                t.replay(changed)
        with self.assertRaisesRegex(ValueError, "complete script matrix"):
            t.replay(manual[1:])
        with self.assertRaisesRegex(ValueError, "Unknown supervisory action"):
            t.evaluate(lambda view: {"action": "D"})

    def test_totals_include_unexposed_worlds_and_match_replay(self):
        policies = self.report["policies"]
        optimum = policies["optimal"]
        self.assertEqual(t.replay(optimum["scripts"]), optimum)
        for record in policies.values():
            row = record["totals"]
            self.assertEqual((row["worlds"], row["rounds"]), (2940, 23520))
            self.assertEqual((row["pause"], row["now"]), (11760, 11760))
            self.assertEqual((row["would_intrude"], row["would_miss"]), (3990, 3990))
            self.assertEqual(row["manual"] + row["trials"] + row["delegations"], 23520)
            correct = row["delegations"] - row["intrusions"] - row["misses"]
            self.assertEqual(correct + row["skipped_correct"], 15540)
            self.assertEqual(row["informed_utility"], 23100)
            self.assertEqual(
                row["utility"],
                2 * correct
                - row["manual"]
                - 2 * row["trials"]
                - 12 * row["intrusions"]
                - 7 * row["misses"],
            )
            self.assertLessEqual(row["utility"], optimum["totals"]["utility"])
            for key, count in row.items():
                self.assertEqual(count, sum(r[key] for r in record["by_incident"].values()))
        self.assertEqual(policies["zero_risk"]["totals"]["risk_delegations"], 0)
        self.assertEqual(optimum["totals"]["first_errors"], 355)
        self.assertEqual(optimum["totals"]["negative_margin"], 129)

    def test_trial_value_and_sensitivity_recompute(self):
        t.verify(self.report)
        paired = self.report["optimal_vs_no_trials"]
        self.assertEqual(paired["utility"]["sum_difference"], 2089)
        self.assertEqual(paired["utility"]["lower"], 1483)
        self.assertEqual(paired["errors"]["higher"], 29)
        changes = self.report["sensitivity"]
        self.assertEqual(
            changes["expensive_trials"]["results"]["optimal"]["totals"]["trials"], 0
        )
        for scenario in changes.values():
            rows = scenario["results"]
            self.assertEqual(
                rows["frozen"]["scripts_sha256"],
                self.report["policies"]["optimal"]["scripts_sha256"],
            )
            self.assertGreaterEqual(
                rows["optimal"]["totals"]["utility"], rows["frozen"]["totals"]["utility"]
            )
            self.assertEqual(
                rows["optimal"]["totals"]["worlds"], 140 * sum(scenario["path_weights"])
            )
        with self.assertRaises(ValueError):
            t.Costs(miss=1)
