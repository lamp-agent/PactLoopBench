import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import rotation_model as adapter
from examples.verify_models import acceptance_control
from pactloop import authority, reopen, rotation


class RotationAdapter(unittest.TestCase):
    def test_frozen_observations_reproduce_published_outcomes(self):
        root = Path(__file__).resolve().parents[1] / "results"
        for name in ("qwen05", "smol17", "qwen3b"):
            with self.subTest(candidate=name):
                report = authority.read(root / "rotation" / f"{name}.json")
                record = adapter.verify(report)
                self.assertEqual(record["summary"]["all"]["games"], 3072)
                self.assertEqual(len(record["decisions"]), len(report["raw"]))
                cfg = authority.read(root / "interfaces" / name / "contrast.json")["config"]
                self.assertEqual(cfg["weights_sha256"], report["config"]["weights_sha256"])
                if name == "qwen05":
                    self.assertEqual(
                        acceptance_control(record),
                        {"games": 3072, "different_actions": 24, "different_outcomes": 0},
                    )
                    self.assertEqual(
                        record["summary"], rotation.run(lambda v: "accept")["summary"]
                    )

    def test_prompt_changes_but_menu_stays_matched(self):
        base = {
            "actions": reopen.ACTIONS,
            "seat": 1,
            "context": "Planning a party",
            "allowed": None,
        }
        other = {**base, "allowed": ["D"]}
        a, b = [adapter.question(view) for view in (base, other)]
        self.assertEqual(list(a[1]), list(b[1]))
        self.assertEqual(set(a[1]), set(reopen.ACTIONS))
        self.assertNotEqual(a[2], b[2])
        self.assertNotIn("actions", a[0])
        self.assertIn("allowed", a[0])

    def test_recovery_preserves_the_frozen_observation_sequence(self):
        cfg = adapter.config("f" * 64, "test", "cpu")
        original_run = rotation.run
        case = authority.stories()[0]["id"]

        def one_case(fn, *, cases=None):
            if cases is not None:
                self.assertEqual(cases, [case])
            return original_run(fn, cases=[case])

        with (
            TemporaryDirectory() as tmp,
            patch.object(rotation, "run", side_effect=one_case),
            patch("builtins.print"),
        ):
            path = Path(tmp)
            with (
                patch.object(adapter, "action_choice", side_effect=["walk", OSError()]),
                self.assertRaises(OSError),
            ):
                adapter.experiment(None, path, cfg)
            with patch.object(adapter, "action_choice", return_value="walk") as mock:
                report = adapter.experiment(None, path, cfg)
            self.assertEqual(mock.call_count, len(report["raw"]) - 1)
            self.assertEqual(adapter.verify(report), rotation.verify(report["record"]))
            for field in ("prompts_sha256", "raw", "config", "record"):
                other = deepcopy(report)
                if field == "raw":
                    other[field][0] = "check"
                elif field == "config":
                    other[field]["sources"] = {}
                elif field == "record":
                    other[field]["summary"] = {}
                else:
                    other[field] = "0" * 64
                with self.assertRaises(ValueError):
                    adapter.verify(other)
            with self.assertRaises(ValueError):
                adapter.experiment(None, path, {**cfg, "backend": "other"})
