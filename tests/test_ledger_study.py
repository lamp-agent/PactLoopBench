import unittest
from copy import deepcopy

from examples import ledger_study as study
from pactloop import ledger
from pactloop.data import digest


class StudyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks = [
            {
                k: f"Note {i} in family {f}"
                for i, k in enumerate(("allow", "withdraw", "now", "pause"))
            }
            for f in range(12)
        ]
        cls.jobs = study.plan(cls.blocks)

    def test_control_histories_and_locality(self):
        controls = study.controls()
        self.assertEqual(
            controls["last_event_only"], {"best_complete_histories": 36, "n": 288}
        )
        for k, score in {
            "exact": 144,
            "all": 0,
            "owner": 96,
            "partner": 96,
            "matter": 96,
        }.items():
            self.assertEqual(controls[k]["binding"]["hits"], score)
        episodes = ledger.episodes()
        for a, b in zip(episodes[::2], episodes[1::2], strict=True):
            data = [
                study.history(ep, self.blocks[ep["family"]]).splitlines() for ep in (a, b)
            ]
            changed = [(x, y) for x, y in zip(*data, strict=True) if x != y]
            self.assertEqual(len(changed), 1)
            ((x, y),) = changed
            self.assertEqual(x.split("|")[1:], y.split("|")[1:])
            self.assertEqual(
                sum(u != v for u, v in zip(x.split(","), y.split(","), strict=True)), 1
            )
            self.assertEqual(data[0][-4:], data[1][-4:])

    def test_synthetic_perfect_and_corrupt_outputs(self):
        eps = ledger.episodes()
        queries = [q for q, _ in self.jobs]
        self.assertEqual(len(queries), 672)
        raw = []
        for (prompt, n), (arm, layout, *args) in self.jobs:
            self.assertNotIn("destination", prompt)
            self.assertNotIn("target", prompt)
            self.assertNotIn("neighbor", prompt)
            if arm == "note":
                self.assertNotIn("Queries:", prompt)
                expected = [args[-1] in ("allow", "now")]
            else:
                expected = ledger.targets(eps[args[0]])
            self.assertEqual(n, len(expected))
            raw.append("".join("AB"[layout ^ int(not b)] for b in expected))
        cfg = study.model.settings("qwen3b", queries)
        bundle = dict(raw=raw, settings=cfg, sha256=digest([cfg, raw]))
        result = study.replay(self.blocks, bundle, "qwen3b")
        for k in ("log", "indexed"):
            self.assertEqual(result[k]["robust_all_eight"]["hits"], 144)
        self.assertEqual(result["indexed_minus_log"]["robust_binding"]["both"], 144)
        self.assertEqual(result["updates"][0]["omitting"]["owner"]["binding"]["hits"], 96)
        changed = deepcopy(bundle)
        changed["raw"][0] = "?"
        with self.assertRaises(ValueError):
            study.replay(self.blocks, changed, "qwen3b")
        with self.assertRaises(ValueError):
            study.replay(self.blocks, bundle, "qwen05")
        self.assertEqual(study.model.decode("AA", 4, 0), [None] * 4)
        self.assertEqual(study.model.decode("ABA?", 4, 1), [None] * 4)
        self.assertEqual(study.model.decode("ABBA", 4, 1), [False, True, True, False])

    def test_later_invalid_update_cannot_keep_old_yes(self):
        events = [(0, "contact", "ok"), (0, "confirm", "ok"), (0, "contact", "unknown")]
        self.assertEqual(
            study.indexed(events, [0], {"ok": True, "unknown": None}), [True, None]
        )
