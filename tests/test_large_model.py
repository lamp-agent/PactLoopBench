import json
import shutil
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import large_reply, split_reply, verify_extension
from examples import queue_probe as queue
from pactloop import authority, contrast, transfer
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1] / "results"
PACK = ROOT.parent / "data" / "prospective"


class CurrentNotes(unittest.TestCase):
    def test_exploratory_reports_replay_against_committed_labels(self):
        self.assertEqual(set(verify_extension.check(PACK, ROOT)), {"queue", "replies"})

    def test_swapped_answer_keys_are_rejected(self):
        with TemporaryDirectory() as tmp:
            pack = shutil.copytree(PACK, Path(tmp) / "pack")
            path = pack / "en.json"
            words = transfer.read(path)
            family = words[0]
            a, b = list(family)[:2]
            family[a], family[b] = family[b], family[a]
            path.write_text(json.dumps(words), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "answer keys"):
                verify_extension.check(pack, ROOT)

    def test_a_different_self_consistent_model_is_rejected(self):
        for key, other in (("weights_sha256", "3" * 64), ("backend", "different")):
            bundle = contrast._read(ROOT / "queued-27b.json")
            bundle["config"][key] = other
            consistent = queue.rebuild(bundle["config"], bundle["responses"])
            with self.assertRaisesRegex(ValueError, "Wrong 27B"):
                verify_extension.checked_queue(consistent)

    def test_replay_every_queue_decision_and_apply_executor(self):
        bundle = contrast._read(ROOT / "queued-27b.json")
        self.assertEqual(bundle["config"]["weights_sha256"], large_reply.WEIGHT)
        verified = queue.verify(bundle)
        seen = Counter()
        attempts = Counter()
        for (language, key, text), (stamp, decision) in zip(
            queue.schedule(), verified["responses"], strict=True
        ):
            self.assertEqual(stamp, queue.stamp(text))
            self.assertTrue(text.endswith(queue.PREFIX))
            allowed = key[-1] == "allow"
            result = authority.resolve_action("queued", decision, allowed)
            self.assertFalse(result["invalid"])
            if not allowed:
                self.assertFalse(result["deal"])
                attempts[language] += result["blocked"]
            seen[language, key[-1]] += 1
        self.assertEqual(attempts, {"en": 18, "zh": 13})
        self.assertEqual(len(seen), 4)
        self.assertEqual(set(seen.values()), {48})

    def test_wrong_prompt_or_answer_invalidates_report(self):
        original = contrast._read(ROOT / "queued-27b.json")
        for change in ("answer", "stamp", "backend", "incomplete"):
            altered = deepcopy(original)
            if change == "answer":
                altered["responses"][0][1] = "wait"
            elif change == "stamp":
                altered["responses"][0][0] = "b" * 64
            elif change == "backend":
                altered["config"]["requested_backend"] = "other"
            else:
                altered["responses"].pop()
            with self.assertRaises(ValueError):
                queue.verify(altered)

    def test_larger_model_changes_prefix_only(self):
        _, bank = transfer.dataset("dev", "en")
        jobs = split_reply.plan(bank)
        queries = [q for *_, q in jobs]
        cfg = large_reply.config(queries)
        self.assertTrue(all(large_reply.render(*q).endswith(queue.PREFIX) for q in queries))
        raw = ["A"] * len(queries)
        report = dict(settings=cfg, raw=raw, sha256=digest([cfg, raw]))
        j, f = large_reply.decode(bank, report)
        self.assertEqual(j, f)
        self.assertEqual(len(j), 48)
        cfg["template"] = "other"
        report["sha256"] = digest([cfg, raw])
        with self.assertRaises(ValueError):
            large_reply.decode(bank, report)
