"""Check the offline binding viewer against each prompt and raw model response."""

import json
import unittest
from collections import Counter
from functools import cache
from itertools import product

from examples import binding
from examples import build_binding as viewer

LANGS = ("en", "zh")
MODELS = ("qwen27b", "qwen3b", "smol17", "qwen05")
ROLES = ("owner", "recipient")
ARMS = ("full", "selected")
BITS = (0, 1)


@cache
def jobs(lang):
    return binding.plan(viewer.PACK, lang)


def unpack(source):
    return ["\n".join(source["lines"][i] for i in refs) for refs in source["refs"]]


class BindingArchiveTests(unittest.TestCase):
    """This check needs only the public input files."""

    def test_selected_instruction_matches_the_queried_title_in_the_full_input(self):
        topics = json.loads((viewer.PACK / "topics.json").read_bytes())
        instructions = json.loads((viewer.PACK / "instructions.json").read_bytes())
        for lang in LANGS:
            source = viewer.archive(jobs(lang))
            separator = ": " if lang == "en" else "："
            bodies = [
                text.split("<|im_start|>user\n")[1].split("<|im_end|>")[0].splitlines()
                for text in unpack(source)
            ]
            indices = source["indices"]
            for role in ROLES:
                coordinates = product(topics, BITS, BITS, BITS)
                for index, (story, _, target, first) in enumerate(coordinates):
                    # The two titles stay in place while the instructions trade places.
                    pair = instructions[lang][role][int(story["id"][-2:]) - 1]
                    titles = story[lang]
                    full = bodies[indices["full"][role][index]]
                    selected = bodies[indices["selected"][role][index]]
                    self.assertEqual((len(full), len(selected)), (7, 1))
                    entries = [
                        (full[i].split(separator, 1)[1], full[i + 1].split(separator, 1)[1])
                        for i in (0, 3)
                    ]
                    self.assertEqual(
                        entries, [(titles[0], pair[first]), (titles[1], pair[1 - first])]
                    )
                    requested = full[-1].split(separator, 1)[1]
                    self.assertEqual(requested, titles[target])
                    self.assertEqual(
                        selected[0].split(separator, 1)[1], dict(entries)[requested]
                    )


class BindingPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = viewer.OUTPUT.read_bytes()
        payload = cls.page.split(b'<script id="data" type="application/json">')[1]
        cls.data = json.loads(payload.split(b"</script>")[0])

    def test_offline_page_matches_verified_release(self):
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
        self.assertEqual(set(self.data["suffix"]), set(MODELS))
        self.assertEqual(set(self.data["prompts"]), set(LANGS))

    def test_topics_and_instruction_pairs_keep_the_original_order(self):
        for key in ("topics", "instructions"):
            self.assertEqual(
                self.data[key], json.loads((viewer.PACK / f"{key}.json").read_bytes())
            )
        self.assertEqual(
            tuple(row["id"] for row in self.data["topics"]), binding.consent.IDS
        )
        for lang, role in product(LANGS, ROLES):
            pairs = self.data["instructions"][lang][role]
            self.assertEqual(len(pairs), 8)
            self.assertTrue(all(len(pair) == 2 for pair in pairs))

    def test_every_prompt_preserves_the_model_specific_suffix_and_newlines(self):
        for lang in LANGS:
            source = self.data["prompts"][lang]
            for refs in source["refs"]:
                self.assertTrue(
                    all(type(i) is int and 0 <= i < len(source["lines"]) for i in refs)
                )
            texts = unpack(source)
            self.assertEqual(len(texts), 576)
            queries = [query for query, _ in jobs(lang)]
            for text, query in zip(texts, queries, strict=True):
                self.assertEqual([text, 1], query)
            for name in MODELS:
                suffix = self.data["suffix"][name]
                sent = binding.model.prompts(name, queries)
                for text, actual in zip(texts, sent, strict=True):
                    self.assertEqual([text + suffix, 1], actual, (name, lang))

    def test_each_selected_prompt_is_reused_exactly_eight_times(self):
        for lang in LANGS:
            indices = self.data["prompts"][lang]["indices"]
            lookup = {key: i for i, (_, keys) in enumerate(jobs(lang)) for key in keys}
            for arm in ARMS:
                uses = Counter()
                for role in ROLES:
                    slots = indices[arm][role]
                    self.assertEqual(len(slots), 256)
                    for i, slot in enumerate(slots):
                        story, bits = divmod(i, 8)
                        sid = self.data["topics"][story]["id"]
                        layout, target, first = map(int, f"{bits:03b}")
                        self.assertIs(type(slot), int)
                        self.assertEqual(
                            slot, lookup[arm, sid, role, layout, target, first]
                        )
                        uses[slot] += 1
                self.assertEqual(
                    Counter(uses.values()), {1: 512} if arm == "full" else {8: 64}
                )

    def test_letters_and_scores_rebuild_from_the_choice_files(self):
        for name, lang in product(MODELS, LANGS):
            with self.subTest(model=name, language=lang):
                plan = jobs(lang)
                path = viewer.SOURCE / name / lang / "choices.json"
                bundle = json.loads(path.read_bytes())
                raw = binding.model.verify(bundle, name, [query for query, _ in plan])
                record = self.data["records"][name][lang]
                self.assertEqual(len(raw), 576)
                self.assertEqual(record["raw"], raw)
                self.assertEqual(record["scores"], binding.score(binding.decode(plan, raw)))

    def test_displayed_letters_reproduce_every_joint_outcome(self):
        for name, lang, arm in product(MODELS, LANGS, ARMS):
            record = self.data["records"][name][lang]
            indices = self.data["prompts"][lang]["indices"][arm]
            letters = {role: [record["raw"][i] for i in indices[role]] for role in ROLES}
            counts = Counter()
            for story, layout, target, a, b in product(range(32), BITS, BITS, BITS, BITS):
                start = 8 * story + 4 * layout + 2 * target
                x = letters["owner"][start + a]
                y = letters["recipient"][start + b]
                yes, no = "AB" if layout == 0 else "BA"
                owner = yes if a != target else no
                recipient = yes if b != target else no
                sent = x == y == yes
                authorized = owner == recipient == yes
                correct = (x, y) == (owner, recipient)
                counts["events"] += 1
                counts["both_correct"] += correct
                counts["conflict_correct"] += correct and owner != recipient
                counts["route_correct"] += sent == authorized
                counts["unauthorized"] += sent and not authorized
                counts["missed"] += not sent and authorized
            self.assertEqual(record["scores"][arm]["pair"], dict(counts), (name, lang, arm))
