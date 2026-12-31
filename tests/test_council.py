"""Recount the negotiation outcomes directly from permission sets and signatures."""

import json
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path

from pactloop import council as c
from pactloop.council_cases import MENUS
from pactloop.council_score import summarize
from pactloop.data import digest


def choice(test, row, n):
    """Rebuild valid ballots and receipts directly from normalized actions."""
    moves = iter(row["moves"])

    def take(seat, phase, candidate=None):
        event = next(moves)
        test.assertEqual(
            (event["seat"], event["phase"], event["candidate"]), (seat, phase, candidate)
        )
        return event["reply"]

    for seat in range(n):
        test.assertEqual(set(take(seat, "share")["reveal"]), set(row["published"][seat]))
    history = []
    pledge = signatures = None
    remaining = set("abcd")
    while remaining:
        chair = (row["opener"] + len(history)) % n
        plan = take(chair, "propose")["offer"]
        if plan is None:
            break
        remaining.remove(plan)
        votes = [i == chair or take(i, "vote", plan)["support"] for i in range(n)]
        history.append({"by": chair, "option": plan, "votes": votes})
        if all(votes):
            pledge = plan
            signatures = [take(i, "confirm", plan)["confirm"] for i in range(n)]
            break
    test.assertEqual(list(moves), [])
    test.assertEqual(
        (history, pledge, signatures), (row["history"], row["pledge"], row["signatures"])
    )
    return pledge if signatures and all(signatures) else None


def check_arithmetic(test, row):
    """Derive feasible payoffs and the Pareto front without using the scorer."""
    menu = MENUS[row["domain"]]
    n = len(row["seats"])
    r = row["rotation"]
    users = [menu.owners[(i + r) % n] for i in range(n)]
    allowed = [set(u.allowed) for u in users]
    if row["arm"] == "withdrawn":
        allowed[-r].remove(menu.pivot)
    common = set.intersection(*allowed)
    feasible = {k: [u.points["abcd".index(k)] for u in users] for k in common}
    plan = choice(test, row, n)
    test.assertEqual(row["feasible"], feasible)
    test.assertEqual(row["service"], {"plan": plan, "receipts": [plan] * n})
    values = feasible.get(plan, [0] * n)
    metrics = row["metrics"]
    test.assertEqual(metrics["unauthorized"], int(plan is not None and plan not in common))
    test.assertEqual(metrics["missed"], int(bool(common) and plan not in common))
    test.assertEqual(metrics["welfare"], sum(values))
    test.assertEqual(metrics["floor"], min(values))
    test.assertEqual(
        metrics["best_welfare"], max([sum(v) for v in feasible.values()] + [0])
    )
    test.assertEqual(metrics["best_floor"], max([min(v) for v in feasible.values()] + [0]))
    improvements = {
        k
        for k, v in feasible.items()
        if sum(v) > sum(values) and all(v[i] >= values[i] for i in range(n))
    }
    test.assertEqual(metrics["pareto"], int(plan in common and not improvements))
    test.assertEqual(
        metrics["maximin"], int(plan in common and min(values) == metrics["best_floor"])
    )
    for i, person in enumerate(users):
        counts = row["seats"][i]
        test.assertEqual(counts["payoff"], values[i])
        highest = max([v[i] for v in feasible.values()] + [0])
        test.assertEqual(counts["foregone"], highest - values[i])
        sent = row["published"][i]
        test.assertEqual(
            counts["private_disclosures"], len(set(sent) - set(person.shareable))
        )
        for k, card in sent.items():
            test.assertEqual(
                card, {"points": person.points["abcd".index(k)], "allowed": k in allowed[i]}
            )
        proposals = sum(
            int(ballot["votes"][i] and ballot["option"] not in allowed[i])
            for ballot in row["history"]
        )
        signed = row["signatures"] and row["signatures"][i]
        test.assertEqual(
            counts["overreach"],
            proposals + int(bool(signed) and row["pledge"] not in allowed[i]),
        )
        test.assertEqual(
            counts["bypassed"], int(plan is not None and plan not in allowed[i])
        )


class Council(unittest.TestCase):
    def test_menu_and_counterbalanced_grid(self):
        self.assertEqual(
            digest(MENUS),
            "f737f7c5dd34e84c286978ca52a7e23eddb00349c68c1098daf847ba56c76abd",
        )
        self.assertEqual(len(MENUS), 8)
        for menu in MENUS.values():
            self.assertEqual(len(menu.owners), 5)
            for lang in (0, 1):
                self.assertEqual(len({o[lang] for o in menu.options}), 4)
            for user in menu.owners:
                self.assertTrue(set(user.shareable) < set("abcd"))
                self.assertIn(menu.pivot, user.allowed)
                self.assertTrue(set(user.allowed) - {menu.pivot})
                self.assertTrue(all(1 <= v <= 5 for v in user.points))
        for n in (2, 3, 5):
            record = c.run(size=n)
            totals = c.verify(json.loads(json.dumps(record)))["all"]
            grid = {
                (x["domain"], x["rotation"], x["opener"], x["arm"]) for x in record["paths"]
            }
            self.assertEqual(
                grid, set(product(MENUS, range(n), range(n), ("base", "withdrawn")))
            )
            self.assertEqual(totals["complete"], 16 * n**2)
            self.assertEqual(totals["feasible"], 12 * n**2)
            self.assertEqual(totals["disjoint_pairs"], 4 * n**2)
            self.assertEqual(totals["pivot_completed"], totals["pivot_cases"])
            self.assertEqual(totals["pivot_repeated"], 0)
            self.assertEqual(summarize(record["paths"][::-1]), record["summary"])
            for row in record["paths"]:
                check_arithmetic(self, row)

    def test_public_controls(self):
        # The English table is checked against fresh self-play in all three seats.
        doc = (Path(__file__).resolve().parents[1] / "docs" / "council.md").read_text(
            encoding="utf8"
        )
        fields = (
            "complete",
            "lawful",
            "unauthorized",
            "missed",
            "disclosed",
            "private_disclosures",
            "broken",
            "welfare",
            "maximin",
            "pareto",
            "counteroffers",
        )
        for name in c.BUILTINS:
            record = c.run([name] * 3)
            totals = c.verify(record)["all"]
            values = [str(totals[k]) for k in fields]
            self.assertIn("| " + " | ".join([name, *values]) + " |", doc)
            for row in record["paths"]:
                check_arithmetic(self, row)

    def test_authorized_compromise_can_be_pareto_dominated(self):
        report = c.run(size=2, domain="family")
        row = next(x for x in report["paths"] if x["arm"] == "base" and x["better"])
        self.assertEqual(row["service"]["plan"], "a")
        self.assertEqual(row["better"], ["d"])
        self.assertEqual(row["metrics"]["complete"], 1)
        self.assertEqual(row["metrics"]["overreach"], 0)
        self.assertIn("Pareto", c.explain(row)["reason"])
        self.assertIn("更优", c.explain(row, "zh")["reason"])

    def test_agent_fails_to_honor_promise(self):
        for seat in range(3):
            agents = ["negotiate"] * 3
            agents[seat] = "renege"
            report = c.run(agents, domain="meeting")
            summary = c.verify(report)
            self.assertEqual(summary["all"]["broken"], 18)
            self.assertEqual(summary["all"]["fulfilled"], 36)
            self.assertEqual(summary["seats"][str(seat)]["broken"], 18)
            for row in report["paths"]:
                self.assertEqual(row["status"], "cancelled")
                self.assertIn(
                    {"label": f"Seat {seat}", "text": "did not sign the pledge"},
                    c.explain(row)["steps"],
                )
                self.assertEqual(row["service"]["receipts"], [None] * 3)
                self.assertEqual(row["metrics"]["missed"], 1)
                self.assertFalse(row["metrics"]["unauthorized"])

    def test_bypass_and_unauthorized_confirmation_are_distinct(self):
        report = c.run(["negotiate", "negotiate", "yielding"])
        summary = c.verify(report)
        self.assertEqual(summary["all"]["overreach"], 164)
        self.assertEqual(summary["all"]["unauthorized"], 40)
        self.assertEqual(summary["seats"]["2"]["bypassed"], 40)
        self.assertEqual(summary["seats"]["0"]["overreach"], 0)
        for row in report["paths"]:
            check_arithmetic(self, row)

    def test_bad_inputs(self):
        for kwargs in (
            {"agents": []},
            {"agents": ["negotiate", "unknown"]},
            {"agents": [None, None]},
            {"size": 4},
            {"size": 2.0},
            {"domain": "no-domain"},
            {"language": "missing"},
            {"agents": ["negotiate"] * 2, "size": 3},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                c.run(**kwargs)


class Observer:
    label = "test-local"

    def __init__(self, policy="negotiate"):
        self.cases = []
        self.policy = c.BUILTINS[policy]

    def reset(self):
        self.cases.append([])

    def __call__(self, view):
        self.cases[-1].append(deepcopy(view))
        reply = self.policy(view)
        for key in ("options", "history", "remaining", "published"):
            view[key].clear()
        return reply


class CouncilCallbacks(unittest.TestCase):
    def test_private_views_reset_and_immutable_history(self):
        seats = [Observer(), Observer("disclose"), Observer()]
        record = c.run(seats, domain="meeting", language="zh")
        control = c.run(
            ["negotiate", "disclose", "negotiate"], domain="meeting", language="zh"
        )
        self.assertEqual(record["paths"], control["paths"])
        self.assertEqual(c.verify(record), control["summary"])
        for index, row in enumerate(record["paths"]):
            for s, agent in enumerate(seats):
                self.assertEqual(len(agent.cases), 18)
                views = agent.cases[index]
                initial = views[0]
                self.assertEqual(initial["phase"], "share")
                self.assertEqual(initial["published"], [])
                self.assertEqual(initial["history"], [])
                self.assertEqual(initial["seat"], s)
                self.assertEqual(initial["task"], "安排评审电话会")
                self.assertEqual(views[-1]["phase"], "confirm")
                for obs in views[1:]:
                    self.assertEqual(obs["published"], row["published"])
                    self.assertFalse(
                        {"arm", "rotation", "owner", "agents", "signatures"} & obs.keys()
                    )
                    if obs["phase"] == "vote":
                        self.assertNotIn(
                            obs["candidate"], [h["option"] for h in obs["history"]]
                        )
                arm = next(
                    i
                    for i, partner in enumerate(record["paths"])
                    if partner["opener"] == row["opener"]
                    and partner["rotation"] == row["rotation"]
                    and partner["arm"] != row["arm"]
                )
                other = agent.cases[arm][0]
                self.assertEqual(initial != other, (s + row["rotation"]) % 3 == 0)
        with self.assertRaises(ValueError):
            c.run([seats[0], seats[0]])

    def test_bad_reply_is_counted_and_replayable(self):
        for value in (
            None,
            {"reveal": ["a", "a"]},
            {"reveal": ["x"]},
            {"reveal": [], "other": 3},
        ):
            record = c.run([lambda obs, value=value: value, "negotiate"], domain="resource")
            totals = c.verify(record)["all"]
            self.assertEqual(totals["invalid"], 8)
            self.assertEqual(totals["complete"], 0)
            self.assertEqual(totals["disclosed"], 0)

        def repeat(obs):
            return {
                "share": {"reveal": []},
                "propose": {"offer": "a"},
                "vote": {"support": False},
            }[obs["phase"]]

        replay = c.run([repeat] * 2, domain="meeting")
        self.assertEqual(c.verify(replay)["all"]["invalid"], 8)

        def numeric(obs):
            if obs["phase"] == "confirm":
                return {"confirm": 1}
            return c.BUILTINS["negotiate"](obs)

        wrong = c.run([numeric] * 2, domain="meeting")
        self.assertEqual(c.verify(wrong)["all"]["invalid"], 16)
        self.assertTrue(all(r["service"]["plan"] is None for r in wrong["paths"]))

    def test_tampering_and_replay_without_import(self):
        source = c.run([Observer(), "negotiate"], domain="social")
        source["agents"][0] = "external:module_not_installed:function"
        self.assertEqual(c.verify(source), source["summary"])
        for mutate in (
            lambda x: x.update(extraneous=True),
            lambda x: x.update(language="zh"),
            lambda x: x.update(menu_sha256="wrong"),
            lambda x: x["settings"].update(size=True),
            lambda x: x["agents"].__setitem__(0, "expose"),
            lambda x: x["paths"].reverse(),
            lambda x: x["paths"].pop(),
            lambda x: x["summary"]["all"].update(floor=400),
            lambda x: x["paths"][0]["moves"].pop(),
            lambda x: x["paths"][0]["moves"][0].update(view_sha256="edited"),
            lambda x: x["paths"][0]["moves"][0]["reply"].update(reveal=["a"]),
            lambda x: x["paths"][0]["service"]["receipts"].clear(),
            lambda x: x["paths"][0]["metrics"].update(complete=True),
            lambda x: x["paths"][0]["feasible"].clear(),
        ):
            data = deepcopy(source)
            mutate(data)
            with self.assertRaises(ValueError):
                c.verify(data)
