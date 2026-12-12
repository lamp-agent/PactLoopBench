import io
import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import mock_open, patch

from examples import protocols
from pactloop import certificate, ordinal
from pactloop.data import digest

RESULTS = Path(__file__).resolve().parents[1] / "results"
FOLDER = RESULTS / "optimal"
REPORT = RESULTS / "protocols.json"


class ProtocolComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One full replay for the entire class, including all four mixed pairings.
        if REPORT.is_file():
            stored = json.loads(REPORT.read_text(encoding="utf-8"))
            cls.record = protocols.verify(stored, FOLDER)
        else:
            cls.record = protocols.run(FOLDER)

    def test_realized_certificates_and_turn_bounds(self):
        reference = self.record["reference"]
        self.assertEqual(reference["lower_bound"], 3768)
        target = json.loads((FOLDER / "choices.json").read_text(encoding="utf-8"))
        self.assertEqual(reference["choice_sha256"], digest(target))
        rows = self.record["protocols"]
        self.assertEqual(rows["seven"]["certificate"], reference)
        self.assertNotEqual(rows["resolve"]["choice_sha256"], reference["choice_sha256"])
        for name, seat_counts, limit, offers, gap in (
            ("recall", [2796, 1236], 8, 52955, 264),
            ("resolve", [2676, 1092], 8, 54491, 0),
            ("seven", [1884, 1884], 7, 82027, 0),
        ):
            row = rows[name]
            self.assertEqual(row["ordered_pairs"], 22201)
            self.assertEqual(row["deals"], 21959)
            self.assertEqual(row["upper"]["by_seat"], seat_counts)
            self.assertEqual(row["upper"]["seat_symmetric"], name == "seven")
            self.assertEqual(row["gap"], gap)
            self.assertEqual(row["turns"]["max"], limit)
            self.assertEqual(row["offer_turns"], offers)
            self.assertEqual(row["turns"]["sum"], offers + 22201)
            if name != "recall":
                proof = row["certificate"]
                self.assertEqual(proof["lower_bound"], proof["upper_bound"])
                self.assertEqual(proof["choice_sha256"], row["choice_sha256"])
                self.assertEqual(proof["conflict_sha256"], reference["conflict_sha256"])

    def test_paired_changes_and_omission_membership(self):
        for name, changed, paths, up, down, tied, removed, added in (
            ("resolve", 420, 1332, 420, 0, 0, 456, 192),
            ("seven", 2807, 16043, 1424, 23, 1360, 510, 246),
        ):
            diff = self.record["vs_recall"][name]
            self.assertEqual(diff["changed_choices"], changed)
            self.assertEqual(diff["changed_transcripts"], paths)
            self.assertEqual(changed - up - down, tied)
            for seat, better, worse in (("opener", up, down), ("responder", down, up)):
                self.assertEqual(diff[seat]["better"], better)
                self.assertEqual(diff[seat]["worse"], worse)
                self.assertEqual(diff[seat]["same"], 22201 - up - down)
            self.assertEqual(diff["exposure_added"], added)
            self.assertEqual(diff["exposure_removed"], removed)
            self.assertEqual(diff["exposure_retained"] + added, 3768)
            self.assertEqual(diff["exposure_retained"] + removed, 4032)

    def test_disclosure_counts_are_per_observer(self):
        rows = self.record["protocols"]
        seven = rows["seven"]
        self.assertEqual(seven["opener"]["result"], seven["responder"]["result"])
        for seat, identified in (("opener", 765), ("responder", 3065)):
            self.assertEqual(seven[seat]["transcript"]["identified"]["hits"], identified)
            prior = rows["recall"][seat]
            for name in ("resolve", "seven"):
                after = rows[name][seat]
                diff = self.record["vs_recall"][name][seat]
                self.assertEqual(
                    after["transcript"]["identified"]["hits"]
                    - prior["transcript"]["identified"]["hits"],
                    diff["newly_identified"] - diff["no_longer_identified"],
                )
                self.assertAlmostEqual(
                    diff["extra_bits_delta"], after["extra_bits"] - prior["extra_bits"]
                )
                self.assertAlmostEqual(
                    diff["transcript_bits_delta"],
                    after["transcript"]["disclosed_bits"]
                    - prior["transcript"]["disclosed_bits"],
                )

    def test_guarantees_do_not_extend_to_unmatched_peers(self):
        for name, missed, dominated in (
            ("resolve_vs_recall", 198, 0),
            ("recall_vs_resolve", 90, 0),
            ("seven_vs_recall", 591, 748),
            ("recall_vs_seven", 674, 887),
        ):
            stats = self.record["mixed_with_recall"][name]
            self.assertEqual(stats["avoidable_walk"], missed)
            self.assertEqual(stats["dominated_deals"], dominated)
            self.assertEqual(stats["deal"] + missed, 21959)
            self.assertEqual(stats["necessary_walk"], 242)
            self.assertEqual(stats["unauthorized"] + stats["timeout"] + stats["invalid"], 0)

    def test_refuse_alternate_optimal_table_for_seven(self):
        # Exchanging a and b on both menus and on the outcome preserves optimality.
        rows = json.loads((FOLDER / "choices.json").read_text(encoding="utf-8"))
        conflicts = json.loads((FOLDER / "conflicts.json").read_text(encoding="utf-8"))
        types = ordinal.profiles()
        index = {v: i for i, v in enumerate(types)}
        order = [index[b, a, c, d] for a, b, c, d in types]
        swap = str.maketrans("ab", "ba")
        different = ["".join(rows[i][j] for j in order).translate(swap) for i in order]
        self.assertNotEqual(rows, different)
        proof = certificate.Domain().verify(different, conflicts)
        self.assertTrue(proof["seat_symmetric"])
        self.assertEqual(proof["upper_bound"], self.record["reference"]["lower_bound"])
        plays = [(None, rows, {})] * 2 + [(None, different, {})]
        with (
            patch.object(protocols.seven, "build", return_value=(None, None)),
            patch.object(protocols, "_play", side_effect=plays),
            self.assertRaisesRegex(ValueError, "every target choice"),
        ):
            protocols.run(FOLDER)

    def test_reject_tampering_against_fresh_replay(self):
        # Compare each mutation to the full replay from setUpClass.
        with patch.object(protocols, "run", return_value=self.record):
            for path in (
                ("protocols", "resolve", "certificate", "choice_sha256"),
                ("protocols", "seven", "turns", "max"),
                ("protocols", "seven", "responder", "extra_bits"),
                ("vs_recall", "seven", "opener", "better"),
                ("mixed_with_recall", "seven_vs_recall", "avoidable_walk"),
            ):
                altered = deepcopy(self.record)
                focus = altered
                for key in path[:-1]:
                    focus = focus[key]
                focus[path[-1]] = None
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "differs"):
                    protocols.verify(altered, FOLDER)

    def test_cli_creates_once_then_verifies_without_writing(self):
        args = [str(FOLDER), str(REPORT)]
        with (
            patch.object(protocols, "run", return_value=self.record),
            patch.object(Path, "exists", return_value=False),
            patch.object(Path, "mkdir"),
            patch.object(Path, "open", mock_open()) as opened,
            redirect_stdout(io.StringIO()),
        ):
            protocols.main(args)
            self.assertEqual(opened.call_args.args[0], "x")
            data = "".join(c.args[0] for c in opened.return_value.write.call_args_list)
        self.assertEqual(json.loads(data), self.record)
        with (
            patch.object(protocols, "run", return_value=self.record),
            patch.object(Path, "exists", return_value=True),
            patch.object(Path, "read_text", return_value=data),
            patch.object(Path, "open", side_effect=AssertionError("Unexpected write")),
            redirect_stdout(io.StringIO()) as output,
        ):
            protocols.main(args)
            protocols.main([*args, "--verify"])
        self.assertEqual(output.getvalue().count("Verified"), 2)
