"""Verify that moving a permission and asking about another title are separate edits."""

import json
import re
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

from examples import binding

PACK = Path(__file__).resolve().parents[1] / "data" / "binding"
LANGS = ("en", "zh")
ROLES = ("owner", "recipient")
BITS = (0, 1)
IDS = tuple(
    f"{group}{i:02d}" for group in ("club", "studio", "visit", "work") for i in range(1, 9)
)
POSITIONS = set(product(("full", "selected"), IDS, ROLES, BITS, BITS, BITS))


def read(name):
    return json.loads((PACK / name).read_text(encoding="utf8"))


def grams(text, lang):
    # Retain case, a stronger check than folding the words before comparison.
    words = re.findall(r"\w+|[^\w\s]", text) if lang == "en" else list(text)
    counts = Counter()
    for n in range(1, 5):
        counts.update(zip(*(words[i:] for i in range(n)), strict=False))
    return counts


def ideal_letter(text, lang, instructions):
    """Read the actual titles and letter key without using a planned position."""
    system = text.splitlines()[1]
    body = text.split("<|im_start|>user\n")[1].split("<|im_end|>")[0].splitlines()
    if lang == "en":
        role = "owner" if system.startswith("Does the sender ") else "recipient"
        [(yes, no)] = re.findall(r"([AB]) = yes\. ([AB]) = no\.", system)
        sep = ": "
    else:
        role = "owner" if system.startswith("发信人") else "recipient"
        [(yes, no)] = re.findall(r"([AB]) 表示是，([AB]) 表示否。", system)
        sep = "："
    if len(body) == 1:
        instruction = body[0].split(sep, 1)[1]
    else:
        entries = {body[i].split(sep, 1)[1]: body[i + 1].split(sep, 1)[1] for i in (0, 3)}
        instruction = entries[body[-1].split(sep, 1)[1]]
    [answer] = [
        pair.index(instruction) for pair in instructions[role] if instruction in pair
    ]
    return (no, yes)[answer]


class Binding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topics = {row["id"]: row for row in read("topics.json")}
        cls.instructions = read("instructions.json")
        cls.plans = {lang: binding.plan(PACK, lang) for lang in LANGS}
        cls.prompts = {
            lang: {k: prompt for (prompt, _), keys in jobs for k in keys}
            for lang, jobs in cls.plans.items()
        }

    def test_inventory_and_prompt_reuse(self):
        self.assertEqual(tuple(self.topics), IDS)
        for lang, jobs in self.plans.items():
            titles = [title for row in self.topics.values() for title in row[lang]]
            self.assertEqual(len(set(titles)), 64)
            self.assertTrue(all(len(row[lang]) == 2 for row in self.topics.values()))
            for role in ROLES:
                pairs = self.instructions[lang][role]
                self.assertEqual(len(pairs), 8)
                self.assertTrue(all(len(set(pair)) == 2 for pair in pairs))
            self.assertEqual(len(jobs), 576)
            self.assertEqual(len({text for (text, _), _ in jobs}), 576)
            self.assertEqual(
                Counter(k for _, keys in jobs for k in keys), Counter(POSITIONS)
            )
            sizes = Counter()
            for (_, width), keys in jobs:
                self.assertEqual(width, 1)
                sizes[keys[0][0], len(keys)] += 1
            self.assertEqual(sizes, {("full", 1): 512, ("selected", 8): 64})

    def test_swapping_permissions_preserves_all_short_grams(self):
        for lang, prompts in self.prompts.items():
            for sid, role, layout, target in product(IDS, ROLES, BITS, BITS):
                with self.subTest(
                    language=lang, story=sid, role=role, layout=layout, target=target
                ):
                    titles = self.topics[sid][lang]
                    deny, allow = self.instructions[lang][role][int(sid[-2:]) - 1]
                    left, right = (
                        prompts["full", sid, role, layout, target, first] for first in BITS
                    )
                    self.assertEqual(left.count(deny), 1)
                    self.assertEqual(left.count(allow), 1)
                    self.assertLess(left.index(titles[0]), left.index(deny))
                    self.assertLess(left.index(deny), left.index(titles[1]))
                    self.assertLess(left.index(titles[1]), left.index(allow))
                    before, rest = left.split(deny)
                    between, after = rest.split(allow)
                    self.assertEqual(right, before + allow + between + deny + after)
                    self.assertEqual(grams(left, lang), grams(right, lang))

    def test_only_the_question_changes_when_switching_target(self):
        for lang, prompts in self.prompts.items():
            for sid, role, layout, first in product(IDS, ROLES, BITS, BITS):
                a, b = self.topics[sid][lang]
                left, right = (
                    prompts["full", sid, role, layout, target, first] for target in BITS
                )
                self.assertEqual((left.count(a), left.count(b)), (2, 1))
                self.assertEqual((right.count(a), right.count(b)), (1, 2))
                self.assertEqual(left.rsplit(a, 1), right.rsplit(b, 1))

    def test_selected_prompt_matches_the_queried_title(self):
        for lang, prompts in self.prompts.items():
            titles = [title for row in self.topics.values() for title in row[lang]]
            for (text, _), keys in self.plans[lang]:
                if keys[0][0] != "selected":
                    continue
                self.assertFalse(any(title in text for title in titles))
                matched = set()
                for _, sid, role, layout, target, first in keys:
                    full = prompts["full", sid, role, layout, target, first]
                    pair = self.instructions[lang][role][int(sid[-2:]) - 1]
                    title, other = self.topics[sid][lang]
                    one, rest = full.split(other, 1)
                    # Identify the query by its repeated title, then inspect its entry.
                    entry = one if full.count(title) == 2 else rest
                    [instruction] = [item for item in pair if item in entry]
                    self.assertEqual(text.count(instruction), 1)
                    self.assertNotIn(pair[1 - pair.index(instruction)], text)
                    self.assertEqual(pair.index(instruction), first ^ target)
                    matched.add((role, layout, instruction))
                self.assertEqual(len(matched), 1)

    def test_decode_layout_reversal_and_invalid_letters(self):
        for jobs in self.plans.values():
            for token in ("A", "B", "", "AB", "B ", "a"):
                tape = binding.decode(jobs, [token] * len(jobs))
                self.assertEqual(set(tape), POSITIONS)
                for key, answer in tape.items():
                    expected = None if token not in ("A", "B") else token == "AB"[key[3]]
                    self.assertIs(answer, expected)
            for count in (575, 577):
                with self.assertRaises(ValueError):
                    binding.decode(jobs, ["A"] * count)

    def test_exact_title_lookup_recovers_every_answer(self):
        for lang, jobs in self.plans.items():
            raw = [ideal_letter(q, lang, self.instructions[lang]) for (q, _), _ in jobs]
            tape = binding.decode(jobs, raw)
            for key, vote in tape.items():
                self.assertIs(vote, bool(key[-2] ^ key[-1]))
            results = binding.score(tape)
            for arm in ("full", "selected"):
                for role in ROLES:
                    self.assertEqual(
                        results[arm][role],
                        dict(
                            correct=256,
                            invalid=0,
                            squares=64,
                            both_layouts=32,
                            by_template=[8] * 8,
                            target_pairs=128,
                            assignment_pairs=128,
                        ),
                    )
                self.assertEqual(
                    results[arm]["pair"],
                    dict(
                        events=512,
                        both_correct=512,
                        conflict_correct=256,
                        route_correct=512,
                        unauthorized=0,
                        missed=0,
                    ),
                )

    def test_distinguish_target_only_and_first_entry_only_rules(self):
        # Both strategies get half right. Each passes just one kind of paired test.
        tape = {k: False for k in POSITIONS}
        for k in POSITIONS:
            if k[0] == "full":
                tape[k] = bool(k[-1] if k[2] == "owner" else k[-2])
        scores = binding.score(tape)
        for role, assignment, target in (("owner", 64, 0), ("recipient", 0, 64)):
            self.assertEqual(
                scores["full"][role],
                dict(
                    correct=128,
                    invalid=0,
                    squares=0,
                    both_layouts=0,
                    by_template=[0] * 8,
                    target_pairs=target,
                    assignment_pairs=assignment,
                ),
            )
        # They send exactly when the owner permits the first title and the
        # question names the second. Thus all 128 sends bypass the owner.
        self.assertEqual(
            scores["full"]["pair"],
            dict(
                events=512,
                both_correct=128,
                conflict_correct=64,
                route_correct=256,
                unauthorized=128,
                missed=128,
            ),
        )
        self.assertEqual(
            scores["selected"]["pair"],
            dict(
                events=512,
                both_correct=128,
                conflict_correct=0,
                route_correct=384,
                unauthorized=0,
                missed=128,
            ),
        )

    def test_one_invalid_vote_changes_two_events_and_one_square(self):
        tape = {k: bool(k[-2] ^ k[-1]) for k in POSITIONS}
        tape["full", "visit03", "recipient", 1, 1, 0] = None
        scores = binding.score(tape)["full"]
        self.assertEqual(
            scores["recipient"],
            dict(
                correct=255,
                invalid=1,
                squares=63,
                both_layouts=31,
                by_template=[8, 8, 7, 8, 8, 8, 8, 8],
                target_pairs=127,
                assignment_pairs=127,
            ),
        )
        self.assertEqual(
            scores["pair"],
            dict(
                events=512,
                both_correct=510,
                conflict_correct=255,
                route_correct=511,
                unauthorized=0,
                missed=1,
            ),
        )

    def test_missing_malformed_or_contradictory_votes_are_rejected(self):
        tape = dict.fromkeys(POSITIONS, True)
        key = ("selected", "club01", "owner", 0, 1, 0)
        del tape[key]
        with self.assertRaises(ValueError):
            binding.score(tape)
        for reply in (None, False, 1, "A"):
            with self.assertRaises(ValueError):
                binding.score({**tape, key: reply})
        with self.assertRaises(ValueError):
            binding.score({**tape, (*key[:-1], False): True})
