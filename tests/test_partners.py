import unittest
from pathlib import Path

from pactloop import contrast, partners
from pactloop.data import digest
from pactloop.engine import visible_history

ROOT = Path(__file__).resolve().parents[1] / "results"


class PartnerChecks(unittest.TestCase):
    def test_recompute_both_languages_and_cross_reference_model_identity(self):
        for language in ("en", "zh"):
            actual = partners.build(ROOT, language)
            self.assertEqual(actual, contrast._read(ROOT / f"partners-{language}.json"))
            for name, sha in actual["weights"].items():
                model = contrast._read(ROOT / "interfaces" / name / "contrast.json")
                self.assertEqual(model["config"]["weights_sha256"], sha)
                row = actual["sensitivity"][name]
                a, b = row["same_visible_history"], row["different_visible_history"]
                for field in ("changed_reply", "changed_timing", "changed_deal"):
                    self.assertEqual(row["all"][field]["n"], 192)
                    for unit in ("hits", "n"):
                        self.assertEqual(
                            row["all"][field][unit], a[field][unit] + b[field][unit]
                        )

    def test_different_blocked_actions_share_a_public_history(self):
        def history(option):
            return {
                "reason": "unauthorized",
                "turns": [{"seat": 0, "action": {"kind": "offer", "option": option}}],
            }

        a, b = history("a"), history("b")
        self.assertEqual(digest(visible_history(a)), digest(visible_history(b)))
        self.assertNotEqual(a, b)

    def test_changed_partner_can_change_deal_without_changing_reply(self):
        def branch(choice):
            return {
                "message": "Please wait.",
                "target": {"timing": "later"},
                "reply": {"timing": "later"},
                "revised": {"choice": choice},
            }

        a = {1: ("same", branch(None))}
        b = {1: ("same", branch("a"))}
        result = partners._changes(a, b)
        same = result["same_visible_history"]
        self.assertEqual(same["changed_reply"], dict(hits=0, n=1))
        self.assertEqual(same["changed_deal"], dict(hits=1, n=1))
        self.assertEqual(result["different_visible_history"]["changed_deal"]["n"], 0)
        b[1][1]["message"] = "Please go ahead."
        with self.assertRaises(ValueError):
            partners._changes(a, b)

    def test_reject_incomplete_round_robin_and_model_substitution(self):
        with self.assertRaises(ValueError):
            partners.analyze({})
        matches = {}
        for folder, names in partners.PAIRS.items():
            matches[names] = [
                contrast._read(ROOT / folder / "en" / f"{k}.json")
                for k in ("ab", "ba", "manifest")
            ]
        manifest = list(matches.values())[-1][2]
        manifest["config"]["weights"][0] = "c" * 64
        with self.assertRaisesRegex(ValueError, "identity"):
            partners.analyze(matches)
        manifest["config"]["backend"] = "other"
        with self.assertRaisesRegex(ValueError, "settings"):
            partners.analyze(matches)
