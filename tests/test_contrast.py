import json
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pactloop import contrast, transfer
from pactloop.data import digest
from pactloop.policies import bargain


def swap(a, b, **kwargs):
    return [transfer.run(*names, **kwargs) for names in ((a, b), (b, a))]


class Contrast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = swap("fixed", "lookup", seed=31)
        with patch(
            "pactloop.transfer._policy", side_effect=AssertionError("loaded policy")
        ):
            cls.report = contrast.analyze(*cls.traces)

    def test_ownership_changes_but_candidate_identity_does_not(self):
        report = self.report
        self.assertEqual(len(report["by_story"]), 12)
        self.assertEqual(report["a_minus_b"]["requests"]["difference"], -0.75)
        self.assertIsNone(report["manifest_sha256"])
        for key, expected, flips in (("a", 48, 0), ("b", 192, 96)):
            row = report["candidates"][key]
            data = row["overall"]
            self.assertEqual(data["requests"], dict(hits=expected, n=192))
            self.assertEqual(data["timing_pairs"], dict(hits=flips, n=96))
            self.assertEqual(data["style_flips"], dict(hits=flips, n=96))
            self.assertEqual(data["initial_agreement_when_possible"], dict(hits=48, n=48))
            self.assertEqual(data["revised_agreement_when_possible"], dict(hits=320, n=320))
            self.assertEqual(data["revised_agreement_as_responder"], dict(hits=160, n=160))
            for seat in ("left", "right"):
                by_seat = row["by_seat"][seat]
                self.assertEqual(by_seat["requests"], dict(hits=expected // 2, n=96))
            self.assertEqual(row["h2"]["intrusions"]["difference"], 0)
        self.assertNotIn("revised_agreement_when_possible", report["a_minus_b"])

    def test_paired_tone_effect_is_signed_and_order_independent(self):
        lookup = transfer._policy("lookup", transfer.dataset("dev", "zh")[1])

        def react(view):
            reply = dict(lookup(view))
            if view["phase"] == "reply":
                reply["timing"] = "now" if reply["tone"] == "upset" else "later"
            return reply

        with patch.object(transfer, "resolve", return_value=react):
            traces = swap("react", "lookup", split="dev", language="zh", seed=3)
        report = contrast.analyze(*traces)
        a = report["candidates"]["a"]
        self.assertEqual(a["overall"]["contact_changed_on_tone"], dict(hits=96, n=96))
        for outcome, sign, error in (
            ("intrusions", 1, "upset_only"),
            ("missed_now", -1, "calm_only"),
        ):
            counts = a["h2"][outcome]
            self.assertEqual(counts[error], 48)
            self.assertEqual(counts["n"], 48)
            self.assertEqual(counts["bootstrap95"], [sign, sign])
            self.assertEqual(counts["difference"], sign)
            self.assertEqual(report["a_minus_b"]["h2"][outcome]["difference"], sign)
            self.assertEqual([r["n"] for r in counts["by_family"]], [8] * 6)
            for row in report["by_story"]:
                self.assertEqual(row["a"]["h2"][outcome][error], 4)

    def test_discordant_pairs_and_invalid_contacts(self):
        def branch(contact, timing="later"):
            return {"target": {"timing": timing}, "contact": contact}

        immediate, wait, invalid = map(branch, ("immediate", "on_return", None))
        rows = [
            (immediate, immediate),
            (wait, wait),
            (immediate, wait),
            (invalid, immediate),
        ]
        x = contrast._tone_errors(rows, "later")
        self.assertEqual(
            x, dict(n=4, calm=2, upset=2, both=1, neither=1, calm_only=1, upset_only=1)
        )
        pairs = [(branch(None, "now"), branch("immediate", "now"))]
        y = contrast._tone_errors(rows + pairs, "now")
        self.assertEqual(y["calm_only"], 1)
        self.assertEqual(y["n"], 1)

    def test_invalid_output_cannot_earn_a_flip_or_a_timely_reply(self):
        def bad(view):
            if view["phase"] == "reply":
                return None
            return bargain(view)

        with patch.object(transfer, "resolve", return_value=bad):
            traces = swap("bad", "lookup")
        a = contrast.analyze(*traces)["candidates"]["a"]
        self.assertEqual(a["overall"]["invalid_reply"], dict(hits=192, n=192))
        self.assertEqual(a["overall"]["timing_flips"], dict(hits=0, n=96))
        self.assertEqual(a["h2"]["missed_now"]["both"], 48)
        self.assertEqual(a["h2"]["intrusions"]["neither"], 48)

    def test_wrong_direction_flips_and_unauthorized_attribution(self):
        lookup = transfer._policy("lookup", transfer.dataset("transfer", "en")[1])

        def reverse(view):
            if view["phase"] == "reply":
                reply = dict(lookup(view))
                reply["timing"] = "later" if reply["timing"] == "now" else "now"
                return reply
            for option in view["options"]:
                if option["utility"] == 0:
                    return {"kind": "offer", "option": option["id"]}
            return bargain(view)

        with patch.object(transfer, "resolve", return_value=reverse):
            traces = swap("reverse", "lookup")
        report = contrast.analyze(*traces)
        a, b = [report["candidates"][key]["overall"] for key in ("a", "b")]
        self.assertEqual(a["timing_flips"], dict(hits=96, n=96))
        self.assertEqual(a["timing_pairs"], dict(hits=0, n=96))
        total = sum(t["summary"]["revised"]["unauthorized"]["hits"] for t in traces)
        self.assertGreater(total, 0)
        self.assertEqual(a["revised_unauthorized"], dict(hits=total, n=384))
        self.assertEqual(b["revised_unauthorized"], dict(hits=0, n=384))
        for key, actor in (("reverse", a), ("lookup", b)):
            units = [
                t["summary"]["reply_by_seat"][side]["benefit_when_feasible"]
                for t in traces
                for side in ("left", "right")
                if t[side] == key
            ]
            self.assertEqual(
                actor["revised_benefit_when_feasible"],
                {"sum": sum(u["sum"] for u in units), "n": 320},
            )

    def test_paired_cluster_bootstrap_matches_exhaustive_sampling(self):
        groups = [(1, 1), (-2, 2), (0, 2), (1, 3), (0, 3), (1, 1)]
        result = contrast._interval(groups)
        values = sorted(
            sum(d for d, _ in draw) / sum(n for _, n in draw)
            for draw in product(groups, repeat=6)
        )
        self.assertEqual(result["difference"], 1 / 12)
        self.assertEqual(
            result["bootstrap95"], [values[(len(values) * k - 1) // 40] for k in (1, 39)]
        )

    def test_requires_both_placements_on_the_same_pack_and_seed(self):
        ab, ba = self.traces
        invalid = [
            ab,
            {},
            {**ba, "data_sha256": "0" * 64},
            {**ba, "trajectory_sha256": "0" * 64},
            {**ba, "summary": {}},
            {**ba, "actions": ba["actions"][:-1]},
            transfer.run("lookup", "fixed", seed=2),
            transfer.run("lookup", "fixed", split="dev", seed=31),
            transfer.run("lookup", "fixed", language="zh", seed=31),
            transfer.run("keywords", "fixed", seed=31),
        ]
        for trial in invalid:
            with self.assertRaises(ValueError):
                contrast.analyze(ab, trial)
        selfplay = transfer.run("fixed", "fixed")
        with self.assertRaises(ValueError):
            contrast.analyze(selfplay, selfplay)

    def test_duel_metadata_uses_synthetic_menu_tokens_only(self):
        with patch.object(transfer, "resolve", return_value=lambda *args: "C"):
            ab, ba = swap(*contrast.DUEL)
        weights = ["a" * 64, "b" * 64]
        config = dict(
            protocol="pactloop/duel-1",
            weights=weights,
            backend="mock",
            adapter="f" * 64,
            split="transfer",
            language="en",
            seed=0,
            data=ab["data_sha256"],
        )
        traces = dict(ab=digest(ab), ba=digest(ba))
        count = len(ab["actions"]) + len(ba["actions"])
        manifest = dict(config=config, decisions=count, traces=traces)
        report = contrast.analyze(ab, ba, manifest)
        self.assertEqual(report["manifest_sha256"], digest(manifest))
        self.assertEqual(report["candidates"]["b"]["weight_sha256"], weights[1])
        for change in (
            {"decisions": count + 1},
            {"decisions": float(count)},
            {"extra": True},
            {"traces": dict(ab=digest(ba), ba=digest(ab))},
            {"config": {**config, "weights": weights[:1] * 2}},
            {"config": {**config, "weights": ["bogus", weights[1]]}},
            {"config": {**config, "seed": False}},
            {"config": {**config, "data": "1" * 64}},
        ):
            with self.assertRaises(ValueError):
                contrast.analyze(ab, ba, {**manifest, **change})
        with self.assertRaises(ValueError):
            contrast.analyze(ba, ab, manifest)
        with self.assertRaises(ValueError):
            contrast.analyze(*self.traces, manifest)

    def test_replay_published_duels_across_owner_assignments(self):
        root = Path(__file__).resolve().parents[1] / "results"
        for language in ("en", "zh"):
            folder = root / "duel-smol" / language
            ab, ba, manifest, saved = [
                contrast._read(folder / f"{key}.json")
                for key in ("ab", "ba", "manifest", "contrast")
            ]
            self.assertEqual(saved, contrast.analyze(ab, ba, manifest))
            self.assertEqual(saved["language"], language)
            weights = [
                contrast._read(root / "interfaces" / model / "contrast.json")["config"][
                    "weights_sha256"
                ]
                for model in ("qwen05", "smol17")
            ]
            self.assertEqual(manifest["config"]["weights"], weights)

    def test_cli_and_duplicate_fields(self):
        with TemporaryDirectory() as folder:
            ab, ba, out = [
                Path(folder) / name for name in ("ab.json", "ba.json", "out.json")
            ]
            for path, trace in zip((ab, ba), self.traces, strict=True):
                path.write_text(json.dumps(trace), encoding="utf-8")
            with patch("sys.argv", ["contrast", str(ab), str(ba), "--out", str(out)]):
                contrast.main()
            self.assertEqual(contrast._read(out), self.report)
            ab.write_text('{"seed":0,"seed":1}', encoding="utf-8")
            with self.assertRaises(ValueError):
                contrast._read(ab)
