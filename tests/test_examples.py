import json
import re
import sys
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import Mock, patch

from examples import qwen_agent
from examples.qwen_agent import _choices, choose_letter, decide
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

    def test_custom_menu_preserves_display_order_with_fixed_grammar(self):
        choices = {"B": {"kind": "offer", "option": "d"}, "A": {"kind": "walk"}}
        backend = Mock()
        model = backend.Llama.return_value
        model.create_completion.return_value = {"choices": [{"text": "B"}]}
        qwen_agent._model.cache_clear()
        self.addCleanup(qwen_agent._model.cache_clear)
        with (
            patch.dict(sys.modules, {"llama_cpp": backend}),
            patch.dict(qwen_agent.os.environ, {"PACTLOOP_GGUF": "mock.gguf"}),
        ):
            for menu in (choices, dict(reversed(choices.items()))):
                self.assertEqual(choose_letter({"who": "Zoë"}, "Pick.", menu), "B")
                rows = "B: offer d\nA: walk" if menu is choices else "A: walk\nB: offer d"
                expected = (
                    "<|im_start|>system\nYou represent one person. Choose one letter only. "
                    "Pick.<|im_end|>\n"
                    f"<|im_start|>user\n{rows}\n"
                    '{"who":"Zoë"}\nYour choice?<|im_end|>\n'
                    "<|im_start|>assistant\n"
                )
                backend.LlamaGrammar.from_string.assert_called_with(
                    "root ::= [AB]", verbose=False
                )
                model.create_completion.assert_called_with(
                    prompt=expected,
                    max_tokens=1,
                    temperature=0,
                    seed=42,
                    grammar=backend.LlamaGrammar.from_string.return_value,
                )
        backend.Llama.assert_called_once_with(
            model_path="mock.gguf",
            n_gpu_layers=0,
            n_ctx=4096,
            n_threads=6,
            n_threads_batch=8,
            seed=42,
            verbose=False,
        )
        self.assertEqual(model.reset.call_count, 2)

    def test_decide_maps_each_letter_without_filtering(self):
        for phase in ("initial", "reply", "revised"):
            view = {"phase": phase, "pending": None}
            task, choices = _choices(phase)
            for letter, action in choices.items():
                with patch.object(qwen_agent, "choose_letter", return_value=letter) as pick:
                    self.assertEqual(decide(view), action)
                    pick.assert_called_once_with(view, task, choices)
