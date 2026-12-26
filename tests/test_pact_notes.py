"""Check the instructions each seat receives, including repeated decisions."""

import unittest
from itertools import product

from pactloop.pact_notes import note, prompt, title

DOMAINS = ("calendar", "booking", "message")
SEATS = ("left", "right")
VALUES = ("no", "yes")


def cases():
    for item, value in product("ab", VALUES):
        yield [(item, value)], item
    for first, second, target in product(VALUES, VALUES, "ab"):
        start = [("a", first), ("b", second)]
        yield start, target
        for update in product("ab", VALUES):
            yield [*start, update], target


class PactNotes(unittest.TestCase):
    def test_all_prompts_expose_only_the_selected_seat_in_order(self):
        for lang in ("en", "zh"):
            questions = set()
            wordings = {
                note(d, s, k, v, lang): (d, s, k, v)
                for d, s, k, v in product(DOMAINS, SEATS, "ab", VALUES)
            }
            self.assertEqual(len(wordings), 24)
            for domain, seat, layout in product(DOMAINS, SEATS, (0, 1)):
                for events, item in cases():
                    text = prompt(domain, seat, iter(events), item, layout, lang)
                    questions.add(text)
                    self.assertTrue(text.startswith("<|im_start|>system\n"))
                    self.assertTrue(text.endswith("<|im_end|>\n<|im_start|>assistant\n"))
                    self.assertEqual(text.count("<|im_start|>"), 3)
                    self.assertEqual(text.count("<|im_end|>"), 2)
                    system, body = text.split("<|im_end|>\n<|im_start|>user\n")
                    yes, no = ("A", "B") if layout == 0 else ("B", "A")
                    labels = (
                        f"{yes} = yes. {no} = no."
                        if lang == "en"
                        else f"{yes} 表示是，{no} 表示否。"
                    )
                    self.assertTrue(system.endswith(labels))
                    *rows, query = body.split("<|im_end|>")[0].splitlines()
                    self.assertNotRegex(body, r"\b(?:yes|no|left|right)\b")
                    heading = "Requested action: " if lang == "en" else "所问事项："
                    self.assertEqual(query, heading + title(domain, item, lang))
                    decoded = []
                    for row in rows:
                        caption, words = row.split(" | ")
                        d, s, k, v = wordings[words]
                        self.assertEqual((d, s), (domain, seat))
                        self.assertEqual(caption, title(d, k, lang))
                        decoded.append((k, v))
                    self.assertEqual(decoded, events)
            self.assertEqual(len(questions), 528)

    def test_refusing_to_cancel_does_not_confirm_a_booking(self):
        for lang, action, approve, refuse in (
            ("en", "Cancel", ("Release", "in favor"), ("keep", "object")),
            ("zh", "取消", ("撤掉", "赞成"), ("继续", "反对")),
        ):
            self.assertIn(action, title("booking", "b", lang))
            for i, seat in enumerate(SEATS):
                self.assertIn(approve[i], note("booking", seat, "b", "yes", lang))
                refusal = note("booking", seat, "b", "no", lang)
                self.assertIn(refuse[i], refusal)
                self.assertNotRegex(refusal, r"confirm|确认")

    def test_invalid_inputs_fail_before_rendering(self):
        a = ("a", "yes")
        b = ("b", "no")
        for events in ([], [b], [a, a], [a, b, a, b], [a, ("c", "yes")], [("a", "1")]):
            with self.assertRaises(ValueError):
                prompt("message", "right", events, "a", 0, "en")
        for index, bad in (
            (0, "meeting"),
            (1, "both"),
            (3, "c"),
            (4, True),
            (4, 2),
            (5, "fr"),
        ):
            args = ["calendar", "left", [a, b], "a", 1, "zh"]
            args[index] = bad
            with self.assertRaises(ValueError):
                prompt(*args)
