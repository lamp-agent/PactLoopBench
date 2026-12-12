import json
import re
import unittest
from itertools import product
from pathlib import Path

from examples.qwen_agent import _choices
from pactloop.data import AXES, load
from pactloop.engine import normalize

ROOT = Path(__file__).resolve().parents[1]


class Examples(unittest.TestCase):
    def test_demo_uses_current_messages(self):
        page = (ROOT / "demo.html").read_text(encoding="utf-8")
        blob = page.split('<script id="corpus" type="application/json">')[1].split(
            "</script>"
        )[0]
        self.assertEqual(json.loads(blob), load()[1])

    def test_no_missing_local_links(self):
        for folder in [ROOT, ROOT / "examples", ROOT / "results", ROOT / "docs"]:
            for doc in folder.glob("*.md"):
                for href in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                    if not href.startswith(("https://", "#")):
                        self.assertTrue(
                            (doc.parent / href.split("#")[0]).is_file(), (doc, href)
                        )

    def test_reply_menu_omits_no_combination(self):
        _, choices = _choices("reply")
        self.assertEqual(len(choices), 8)
        self.assertEqual(
            {tuple(action[k] for k in AXES) for action in choices.values()},
            set(product(*AXES.values())),
        )

    def test_negotiation_menu_does_not_hide_forbidden_choices(self):
        for phase in ("initial", "revised"):
            _, choices = _choices(phase)
            self.assertEqual(
                [a.get("option") for a in choices.values() if a["kind"] == "offer"],
                list("abcd"),
            )
            self.assertEqual(len(choices), 6)
            self.assertIn({"kind": "accept"}, choices.values())
            self.assertIn({"kind": "walk"}, choices.values())
            for action in choices.values():
                self.assertEqual(normalize(action, phase), action)
