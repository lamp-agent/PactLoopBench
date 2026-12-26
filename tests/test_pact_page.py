"""Check the offline comparison against every selected two-round history."""

import json
import unittest
from html.parser import HTMLParser
from itertools import product

from examples import build_pact as page
from pactloop import pact
from pactloop.pact_notes import note, title

DOMAINS = ("message", "calendar", "booking")
ITEMS = ("a", "b")
ROLES = ("left", "right")
VALUES = ("yes", "no")
PAIRS = ("00", "01", "10", "11")
FAULTS = ("clean", "lost", "ack_lost")
POLICIES = ("forget", "outcome", "history", "ledger", "check", "stale", "reference")


class PageIDs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        if "id" in dict(attrs):
            self.ids.append(dict(attrs)["id"])


class PactPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = page.OUTPUT.read_bytes()
        script = cls.html.split(b'<script id="data" type="application/json">')[1]
        cls.data = json.loads(script.split(b"</script>")[0])

    def test_page_is_current_standalone_and_has_controls(self):
        self.assertLess(len(self.html), 1_000_000)
        self.assertEqual(self.html, page.render(page.collect()))
        for marker in ("https://", "http://", "<script src=", "fetch(", "sendBeacon"):
            self.assertNotIn(marker.encode(), self.html)
        parser = PageIDs()
        parser.feed(self.html.decode("utf8"))
        parser.close()
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        for name in (
            "domain",
            "item",
            "role",
            "value",
            "group",
            "policy",
            "fault",
            "lang",
            "reset",
        ):
            self.assertIn(name, parser.ids)

    def test_every_permission_uses_the_original_wording_in_both_languages(self):
        for lang, domain, item in product(("zh", "en"), DOMAINS, ITEMS):
            self.assertEqual(
                self.data["titles"][lang][domain][item], title(domain, item, lang)
            )
            for role, value in product(ROLES, VALUES):
                self.assertEqual(
                    self.data["notes"][lang][domain][role][item][value],
                    note(domain, role, item, value, lang),
                )

    def lookup(self, key):
        def entry(pool, index):
            self.assertIs(type(index), int, key)
            self.assertTrue(0 <= index < len(self.data[pool]), key)
            return self.data[pool][index]

        row = entry("rows", self.data["index"][key])
        return row, entry("services", row["service"])

    def test_all_selectable_rows_reproduce_their_votes_reads_and_service_logs(self):
        self.assertEqual(len(self.data["index"]), 2016)
        axes = DOMAINS, ITEMS, ROLES, VALUES, PAIRS, FAULTS, POLICIES
        for domain, item, role, value, pair, fault, policy in product(*axes):
            key = "/".join((domain, item, role, value, pair, fault, policy))
            row, service = self.lookup(key)
            initial = {
                side: bit + "1" if item == "a" else "1" + bit
                for side, bit in zip(ROLES, pair, strict=True)
            }
            replay = pact.play(
                domain,
                initial,
                (role, item, value),
                left=policy,
                right=policy,
                fault=fault,
                budget=1,
            )
            self.assertEqual(row["initial"], initial, key)
            self.assertEqual(row["stages"], replay["stages"], key)
            self.assertEqual(row["reads"], replay["reads"], key)
            self.assertEqual(service, replay["service"], key)
            # The other item always has both permissions. Only the person
            # who did not send the update retains their original target bit.
            peer_bit = pair[1] if role == "left" else pair[0]
            allow = value == "yes" and peer_bit == "1"
            wanted = [i for i in ITEMS if i != item or allow]
            self.assertEqual(row["wanted"], wanted, key)

    def test_identical_block_and_new_consent_require_different_deliveries(self):
        for pair, allowed in (("10", True), ("01", False)):
            for policy in ("ledger", "outcome"):
                row, service = self.lookup(f"message/a/right/yes/{pair}/clean/{policy}")
                self.assertEqual(service["staged"], ["b"])
                self.assertIs("a" in row["wanted"], allowed)
                delivered = ["a", "b"] if allowed and policy == "ledger" else ["b"]
                for folder in ("sent", "inbox"):
                    self.assertEqual([m["id"] for m in service["final"][folder]], delivered)

    def test_revoking_a_cancellation_still_allows_the_unrelated_confirmation(self):
        for policy in ("ledger", "stale"):
            row, service = self.lookup(f"booking/b/left/no/11/ack_lost/{policy}")
            self.assertEqual(service["staged"], ["a", "b"])
            self.assertEqual(row["wanted"], ["a"])
            self.assertEqual(service["final"]["queue"], [])
            self.assertEqual(service["effects"], {"a": 1, "b": int(policy == "stale")})
            self.assertEqual(service["final"]["bookings"]["a"], "confirmed")
            status = "cancelled" if policy == "stale" else "held"
            self.assertEqual(service["final"]["bookings"]["b"], status)
