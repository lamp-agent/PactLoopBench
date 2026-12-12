import json
import unittest

from examples import build_strangers as viewer


class StrangerPageTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(viewer.SOURCE.read_bytes())

    def test_offline_page_matches_report(self):
        page = viewer.render(self.report)
        self.assertEqual(page, viewer.OUTPUT.read_bytes())
        self.assertNotIn(b"https://", page)
        payload = page.split(b'<script id="data" type="application/json">')[1]
        data = json.loads(payload.split(b"</script>")[0])
        self.assertEqual(data, viewer.collect(self.report))
        guest = [rows[s] for rows in data["guests"].values() for s in viewer.SEATS]
        self.assertEqual(sum(r["transfer"]["feasible"] for r in guest), 131754)
        for metric, expected in (("efficient", 1422), ("deals", -60)):
            delta = sum(r["transfer"][metric] - r["recall"][metric] for r in guest)
            self.assertEqual(delta, expected)

    def test_shared_bound_applies_to_pool(self):
        data = viewer.collect(self.report)["development"]
        single = data["recall"]["opener"]
        self.assertGreater(single["recall"]["efficient"], single["refit"]["efficient"])
        self.assertNotIn("transfer", single)
        total = sum(rows["opener"]["refit"]["efficient"] for rows in data.values())
        self.assertEqual(total, 85396)

    def test_inconsistent_breakdown_is_rejected(self):
        rows = self.report["guests"]["by_peer"]["aspiration"]["opener"]
        rows["transfer"]["dominated"] += 1
        with self.assertRaisesRegex(ValueError, "partition"):
            viewer.render(self.report)

    def test_inconsistent_aggregate_is_rejected(self):
        self.report["guests"]["scores"]["bridge"]["peer_top"] += 1
        with self.assertRaisesRegex(ValueError, "aggregate"):
            viewer.render(self.report)
