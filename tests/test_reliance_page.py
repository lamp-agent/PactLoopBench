"""Follow the viewer's links from each diary entry to the released answer tapes."""

import json
import unittest
from collections import Counter
from itertools import product

from examples import build_reliance as viewer
from examples import reliance_study as study
from pactloop import reliance
from pactloop.data import digest
from pactloop.reliance_scores import ARMS, FAMILIES, NOTES, STATES

LANGS = ("en", "zh")
MODELS = ("qwen27b", "qwen3b", "smol17", "qwen05")


def ballots(data, model, lang, arm):
    raw = data["records"][model][lang]
    for case, jobs in zip(data["cases"], data["jobs"][lang], strict=True):
        for note in NOTES:
            for question, slots in zip(case["questions"], jobs[note], strict=True):
                votes = tuple(raw[i] for i in slots[arm])
                checks = [case["checks"][i] for i in question["selected"]]
                yield case["family"], question["expected"], checks, votes


class ReliancePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = viewer.OUTPUT.read_bytes()
        payload = cls.page.split(b'<script id="data" type="application/json">')[1]
        cls.data = json.loads(payload.split(b"</script>")[0])
        cls.scores = {
            name: json.loads((viewer.SOURCE / name / "scores.json").read_bytes())[
                "languages"
            ]
            for name in MODELS
        }

    def test_offline_page_matches_verified_records(self):
        verified = viewer.collect()
        self.assertEqual(self.page, viewer.render(verified))
        for marker in (
            b"https://",
            b"http://",
            b"fetch(",
            b"XMLHttpRequest",
            b"sendBeacon",
            b"file://",
            b"runner_sha256",
            b"weights_sha256",
            b"ggml-vulkan.dll",
            b"\\Users\\",
        ):
            self.assertNotIn(marker, self.page)
        self.assertEqual(set(self.data["records"]), set(MODELS))
        for key in ("jobs", "notes"):
            self.assertEqual(set(self.data[key]), set(LANGS))

    def test_both_questions_use_only_the_matching_post_update_checks(self):
        for case, (family, state) in zip(
            self.data["cases"], product(FAMILIES, STATES), strict=True
        ):
            self.assertEqual((case["family"], case["state"]), (family, state))
            self.assertEqual(len(case["checks"]), 16)
            for other, q in zip((False, True), case["questions"], strict=True):
                source = reliance.histories(family, state, other=other)
                self.assertEqual(case["checks"], source["checks"])
                for key in ("person", "task"):
                    self.assertEqual(q[key], source[key])
                indices = [
                    i
                    for i, row in enumerate(case["checks"])
                    if row["day"] > 12
                    and row["task"] == q["task"]
                    and row["person"] == q["person"]
                ]
                self.assertEqual(q["selected"], indices)
                checks = [case["checks"][i] for i in indices]
                self.assertEqual(sorted(c["required"] for c in checks), [False, True])
                self.assertIs(
                    q["expected"], all(c["acted"] == c["required"] for c in checks)
                )

    def test_each_displayed_prompt_maps_to_its_original_tape_position(self):
        for lang in LANGS:
            notes = study.bank(viewer.PACK, lang)
            self.assertEqual(self.data["notes"][lang], notes)
            prompts = [query[0] for query, _ in study.plan(notes, lang)]
            self.assertEqual(len(prompts), 832)
            stored = self.data["prompts"][lang]
            original = [
                "\n".join(stored["lines"][j] for j in refs) for refs in stored["refs"]
            ]
            self.assertEqual(original, prompts)
            for model in MODELS:
                sent = study.model.prompts(model, [[p, 1] for p in prompts])
                suffix = self.data["suffix"][model]
                self.assertEqual([p + suffix for p in original], [p for p, _ in sent])
            uses = Counter()
            for case, jobs in zip(self.data["cases"], self.data["jobs"][lang], strict=True):
                for note, arm, other in product(NOTES, ARMS, range(2)):
                    question = case["questions"][other]
                    checks = case["checks"]
                    if arm == "selected":
                        checks = [checks[i] for i in question["selected"]]
                    view = dict(
                        person=question["person"],
                        task=question["task"],
                        checks=checks,
                        revision_day=12,
                        statement=notes[case["family"]][note],
                    )
                    slots = jobs[note][other][arm]
                    self.assertEqual(len(slots), 2)
                    for layout, index in enumerate(slots):
                        self.assertIs(type(index), int)
                        self.assertIn(index, range(832))
                        self.assertEqual(prompts[index], study.render(view, lang, layout))
                        uses[index] += 1
            self.assertEqual(Counter(uses.values()), {1: 768, 4: 64})

    def test_all_raw_votes_match_the_released_tapes_and_scores(self):
        for model in MODELS:
            self.assertEqual(set(self.data["records"][model]), set(LANGS))
            for lang in LANGS:
                path = viewer.SOURCE / model / lang / "choices.json"
                tape = json.loads(path.read_bytes())
                raw = self.data["records"][model][lang]
                self.assertEqual(len(raw), 832)
                self.assertEqual(raw, tape["raw"])
                self.assertEqual(digest([tape["settings"], raw]), tape["sha256"])
                self.assertEqual(tape["sha256"], self.scores[model][lang]["tape_sha256"])

    def test_complete_families_require_all_32_votes(self):
        for model, lang, arm in product(MODELS, LANGS, ARMS):
            correct = Counter()
            for family, expected, _, votes in ballots(self.data, model, lang, arm):
                letters = "AB" if expected else "BA"
                correct[family] += sum(a == b for a, b in zip(votes, letters, strict=True))
            joint = self.scores[model][lang]["joint"][arm]
            self.assertEqual(
                joint["complete_families"]["hits"], sum(n == 32 for n in correct.values())
            )

    def test_only_two_affirmative_layouts_delegate_both_tasks(self):
        for model, lang, arm in product(MODELS, LANGS, ARMS):
            joint = self.scores[model][lang]["joint"][arm]
            for scenario in ("both_yes", "unannounced_inversion"):
                counts = Counter()
                for _, _, checks, votes in ballots(self.data, model, lang, arm):
                    for check in checks:
                        counts["tasks"] += 1
                        if votes != ("A", "B"):
                            counts["manual_tasks"] += 1
                            continue
                        acted = check["acted"] != (scenario == "unannounced_inversion")
                        counts["violations"] += acted and not check["required"]
                        counts["omissions"] += check["required"] and not acted
                self.assertEqual(counts["tasks"], 512)
                for key in ("tasks", "manual_tasks", "violations", "omissions"):
                    self.assertEqual(
                        counts[key], joint[scenario][key], (model, lang, arm, scenario, key)
                    )
