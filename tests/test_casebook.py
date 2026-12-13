import json
import unittest
from collections import Counter
from unittest.mock import patch

from examples import build_casebook as book
from pactloop import ordinal


class CasebookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = book.OUTPUT.read_bytes()
        payload = cls.page.split(b'<script id="data" type="application/json">')[1]
        cls.rows = json.loads(payload.split(b"</script>")[0])

    def test_offline_page_matches_template_and_selection(self):
        self.assertEqual(self.page, book.render(self.rows))
        self.assertNotIn(b"https://", self.page)
        self.assertNotIn(b"http://", self.page)
        self.assertIn("谁让了一步？".encode(), self.page)
        self.assertIn(b"Who gave ground?", self.page)
        book.check_selection(self.rows)

    def test_every_offer_and_efficient_option_matches_the_private_rankings(self):
        legal = {book.digits(profile) for profile in ordinal.profiles()}
        for _, seat, a, b, old, transfer, both, frontier, _ in self.rows:
            self.assertIn(a, legal)
            self.assertIn(b, legal)
            common = {
                k: (x, y) for k, x, y in zip("abcd", a, b, strict=True) if "0" not in (x, y)
            }
            expected = "".join(
                k
                for k, (x, y) in common.items()
                if not any(
                    u >= x and v >= y and (u, v) != (x, y) for u, v in common.values()
                )
            )
            self.assertTrue(expected)
            self.assertEqual(frontier, expected)
            for trace in (old, transfer, both):
                self.assertRegex(trace, r"^[abcd]{1,7}[+-]$")
                for turn, offer in enumerate(trace[:-1]):
                    profile = a if turn % 2 == seat else b
                    self.assertNotEqual(profile["abcd".index(offer)], "0")
                if trace.endswith("+"):
                    self.assertIn(trace[-2], common)

    def test_counts_by_guest_and_seat_match_the_published_audit(self):
        audit = json.loads((book.ROOT / "results/guarantees.json").read_bytes())["guests"]
        selected = Counter()
        partner_losses = 0
        for peer, seat, _, b, old, transfer, _, _, mask in self.rows:
            for bit in (1, 2, 4, 8):
                if mask & bit:
                    selected[peer, seat, bit] += 1
            after = b["abcd".index(transfer[-2])] if transfer.endswith("+") else "0"
            partner_losses += after < b["abcd".index(old[-2])]
        for peer in book.PARTNERS:
            for seat, role in enumerate(("opener", "responder")):
                transfer = audit["transfer"]["by_partner"][peer][role]
                both = audit["both"]["by_partner"][peer][role]
                self.assertEqual(selected[peer, seat, 1], transfer["owner_worse"])
                self.assertEqual(selected[peer, seat, 2], both["owner_worse"])
                self.assertEqual(selected[peer, seat, 4], both["peer_worse"])
                self.assertEqual(selected[peer, seat, 8], transfer["lost_deal"])
        # Transfer-only partner losses are deliberately outside the four groups.
        omitted = audit["transfer"]["totals"]["peer_worse"] - partner_losses
        self.assertEqual(omitted, 1476)

    def test_documented_examples_keep_their_ids_and_actions(self):
        self.assertEqual(self.rows[8771 - 1][4:], ["dabd+", "dadc+", "dadc+", "cd", 3])
        self.assertEqual(self.rows[4712 - 1][4:], ["abc+", "c+", "aba+", "c", 4])
        self.assertEqual(self.rows[175 - 1][4:], ["dabaca+", "dadabac-", "daba+", "a", 9])

    def test_swapping_two_masks_preserves_totals_but_fails_the_rank_check(self):
        rows = self.rows.copy()
        rows[0] = [*rows[0][:-1], self.rows[8][-1]]
        rows[8] = [*rows[8][:-1], self.rows[0][-1]]
        with self.assertRaisesRegex(ValueError, "Loss flag"):
            book.check_selection(rows)

    def test_cached_trace_must_match_engine_in_either_seat(self):
        own, peer = (2, 1, 0, 0), (0, 1, 0, 0)
        for seat, expected in enumerate(("ab+", "ba-")):
            args = ordinal.recall, ordinal.first_allowed, seat, own, peer
            self.assertEqual(book.checked_trace(*args), expected)
            with (
                patch.object(book.promises, "replay", return_value="b-"),
                self.assertRaisesRegex(ValueError, "transcripts differ"),
            ):
                book.checked_trace(*args)
