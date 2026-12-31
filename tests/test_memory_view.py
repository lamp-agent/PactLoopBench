"""Check the bilingual comparison page against the published counts."""

import json
from unittest import TestCase

from examples import memory_view as view
from pactloop import bench


class MemoryViewer(TestCase):
    def setUp(self):
        self.data = bench.read(view.ROOT / "results.json")
        self.record = self.data["models"]["qwen27b"]

    def test_shipped_page_embeds_all_comparisons_without_raw_prompts(self):
        page = view.render(self.data)
        self.assertEqual(view.DEST.read_bytes(), page.encode())
        payload = page.split('id="data">', 1)[1].split("</script>", 1)[0]
        cells = json.loads(payload)
        self.assertEqual(sum(len(values) for values in cells.values()), 24)
        self.assertNotIn("prompts", payload)
        self.assertNotIn("raw", payload)
        for model, comparisons in cells.items():
            for key, row in comparisons.items():
                raw = self.data["models"][model]["sets"][key]
                for k in ("complete", "unauthorized", "missed"):
                    self.assertEqual(row["counts"][k], [raw["outcome"][k], raw["carry"][k]])
        sample = cells["qwen27b"]["original/zh"]
        self.assertEqual(sample["flips"], 1)
        self.assertEqual(
            sample["total"],
            dict(recovered=90, peer_only=6, update_only=2, both=0, gained=81, lost=8),
        )

    def test_reject_disagreement_with_final_operations(self):
        self.record["sets"]["original/zh"]["carry"]["unauthorized"] += 1
        with self.assertRaisesRegex(ValueError, "Mismatched storage"):
            view.render(self.data)

    def test_reject_opposite_errors_even_if_total_is_correct(self):
        orders = self.record["accounting"]["original/zh"]["layouts"]
        orders["0"]["recovered"] += 1
        orders["1"]["recovered"] -= 1
        with self.assertRaisesRegex(ValueError, "Inconsistent layout"):
            view.render(self.data)

    def test_reject_missing_or_invalid_comparisons(self):
        self.record["accounting"]["original/zh"]["opposite_valid"] = 73
        with self.assertRaisesRegex(ValueError, "72 questions"):
            view.render(self.data)
        del self.record["sets"]["original/zh"]
        with self.assertRaisesRegex(ValueError, "eight comparisons"):
            view.render(self.data)
