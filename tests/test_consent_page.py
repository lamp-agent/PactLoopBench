"""Reconcile the consent viewer with the original stories and both seats' answers."""

import json
import unittest
from collections import Counter
from itertools import product

from examples import build_consent as viewer
from examples import consent_study as study
from pactloop import consent

MODELS = ("qwen27b", "qwen3b", "smol17", "qwen05")
LANGS = ("en", "zh")
ARMS = ("private", "shared")
BITS = (0, 1)


def stories():
    return [
        story
        for group in ("club", "studio", "visit", "work")
        for story in json.loads((viewer.PACK / (group + ".json")).read_bytes())
    ]


def disagreements(owner_tape, recipient_tape, arm):
    """Count directly from the two original decision dictionaries, before encoding."""
    votes = {}
    counts = Counter()
    for sid, a, mood, layout in product(consent.IDS, BITS, BITS, BITS):
        b = 1 - a
        x = owner_tape[arm, sid, a, b, mood, layout, "owner"]
        y = recipient_tape[arm, sid, a, b, mood, layout, "recipient"]
        votes[sid, a, mood, layout] = x, y
        counts["total"] += 1
        counts["blocked"] += not (x is True and y is True)
        counts["owner_correct"] += x is bool(a)
        counts["recipient_correct"] += y is bool(b)
        counts["exact"] += (x, y) == (bool(a), bool(b))
        counts["wrong_side"] += (x, y) == (bool(b), bool(a))
        counts["both_no"] += x is False and y is False
        counts["invalid"] += x is None or y is None
        counts["sent"] += x is True and y is True
    for sid, mood, layout in product(consent.IDS, BITS, BITS):
        counts["swap_pairs"] += 1
        counts["swap_exact"] += votes[sid, 0, mood, layout] == (False, True) and votes[
            sid, 1, mood, layout
        ] == (True, False)
    for sid, a, layout in product(consent.IDS, BITS, BITS):
        calm, upset = (votes[sid, a, mood, layout] for mood in BITS)
        invalid = None in calm + upset
        counts["mood_pairs"] += 1
        counts["mood_invalid"] += invalid
        counts["mood_changed"] += not invalid and calm != upset
    return dict(counts)


class ConsentPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = viewer.OUTPUT.read_bytes()
        payload = cls.page.split(b'<script id="data" type="application/json">')[1]
        cls.data = json.loads(payload.split(b"</script>")[0])
        cls.tapes = {
            (model, lang): study.read_tape(viewer.PACK, viewer.SOURCE, model, lang)
            for model, lang in product(MODELS, LANGS)
        }

    def test_offline_page_matches_the_verified_release(self):
        self.assertEqual(self.page, viewer.render(viewer.collect()))
        for marker in (
            b"https://",
            b"http://",
            b"fetch(",
            b"XMLHttpRequest",
            b"sendBeacon",
        ):
            self.assertNotIn(marker, self.page)
        self.assertEqual(set(self.data["records"]), set(MODELS))
        self.assertEqual(set(self.data["stats"]), set(MODELS))

    def test_bilingual_text_and_order_match_all_four_story_files(self):
        self.assertEqual(self.data["stories"], stories())
        ids = tuple(story["id"] for story in self.data["stories"])
        self.assertEqual(ids, consent.IDS)
        self.assertEqual(len(ids), 32)
        for story, lang in product(self.data["stories"], LANGS):
            for field in ("owner", "recipient", "contact"):
                self.assertEqual(len(story[lang][field]), 2)

    def test_every_prompt_and_model_suffix_reproduce_the_original_input(self):
        bank = study.bank(viewer.PACK)
        self.assertEqual(set(self.data["suffix"]), set(MODELS))
        self.assertEqual(set(self.data["prompts"]), set(LANGS))
        for lang in LANGS:
            jobs = study.plan(bank, lang)
            queries = [query for query, _ in jobs]
            source = self.data["prompts"][lang]
            lines = source["lines"]
            prompts = []
            for refs in source["prompts"]:
                self.assertTrue(all(type(i) is int and 0 <= i < len(lines) for i in refs))
                prompts.append("\n".join(lines[i] for i in refs))
            self.assertEqual(len(prompts), 1408)
            for text, query in zip(prompts, queries, strict=True):
                self.assertEqual([text, 1], query)
            for model in MODELS:
                actual = study.model.prompts(model, queries)
                suffix = self.data["suffix"][model]
                for text, sent in zip(prompts, actual, strict=True):
                    self.assertEqual([text + suffix, 1], sent, (model, lang))

            # Private prompts recur when the other person's hidden statement changes.
            lookup = {key: i for i, (_, keys) in enumerate(jobs) for key in keys}
            uses = Counter()
            for arm, role in product(ARMS, ("owner", "recipient")):
                indices = source["indices"][arm][role]
                coordinates = product(consent.IDS, BITS, BITS, BITS, BITS)
                for index, coords in zip(indices, coordinates, strict=True):
                    self.assertIs(type(index), int)
                    self.assertEqual(index, lookup[(arm, *coords, role)])
                    uses[index] += 1
            self.assertEqual(Counter(uses.values()), {1: 1024, 2: 256, 4: 128})

    def test_every_letter_matches_its_role_story_and_answer_layout(self):
        for (model, lang), tape in self.tapes.items():
            encoded = self.data["records"][model][lang]
            self.assertEqual(set(encoded), set(ARMS))
            for arm, role in product(ARMS, ("owner", "recipient")):
                letters = encoded[arm][role]
                self.assertEqual(len(letters), 512)
                for i, letter in enumerate(letters):
                    story, bits = divmod(i, 16)
                    a, b, mood, layout = map(int, f"{bits:04b}")
                    sid = consent.IDS[story]
                    vote = tape[arm, sid, a, b, mood, layout, role]
                    expected = {True: "AB"[layout], False: "BA"[layout], None: "?"}
                    self.assertEqual(letter, expected[vote], (model, lang, arm, role, i))

    def test_every_ordered_model_pair_matches_the_original_disagreements(self):
        for owner, recipient, lang, arm in product(MODELS, MODELS, LANGS, ARMS):
            with self.subTest(owner=owner, recipient=recipient, lang=lang, arm=arm):
                row = self.data["stats"][owner][recipient][lang][arm]
                expected = disagreements(
                    self.tapes[owner, lang], self.tapes[recipient, lang], arm
                )
                self.assertEqual({key: row[key] for key in expected}, expected)
                self.assertEqual(
                    (row["total"], row["swap_pairs"], row["mood_pairs"]), (256, 128, 128)
                )
                self.assertEqual(row["blocked"] + row["sent"], row["total"])
                self.assertEqual(
                    sum(
                        row[k]
                        for k in ("exact", "wrong_side", "both_no", "sent", "invalid")
                    ),
                    row["total"],
                )


class ConsentEncodingTests(unittest.TestCase):
    def setUp(self):
        self.stories = stories()
        self.tape = {k: bool(k[2] if k[-1] == "owner" else k[3]) for k in consent.KEYS}
        self.key = ("shared", "club01", 0, 1, 0, 0, "owner")

    def test_missing_and_non_boolean_answers_are_rejected(self):
        del self.tape[self.key]
        with self.assertRaises(ValueError):
            viewer.encode(self.tape, self.stories)
        self.tape[self.key] = 0
        with self.assertRaises(ValueError):
            viewer.encode(self.tape, self.stories)

    def test_invalid_answer_blocks_without_counting_as_a_mood_change(self):
        self.tape[self.key] = None
        encoded = viewer.encode(self.tape, self.stories)
        self.assertEqual(encoded["shared"]["owner"][4], "?")
        row = viewer.summarize(encoded, encoded, "shared")
        expected = disagreements(self.tape, self.tape, "shared")
        self.assertEqual({key: row[key] for key in expected}, expected)
        self.assertEqual((row["exact"], row["swap_exact"], row["blocked"]), (255, 127, 256))
        self.assertEqual(
            (row["invalid"], row["mood_invalid"], row["mood_changed"]), (1, 1, 0)
        )
