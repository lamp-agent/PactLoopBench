import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch

from examples import interfaces
from examples.authority_model import fingerprint, question
from examples.compare_interfaces import compare
from examples.duel import checksum
from pactloop import authority
from pactloop.data import digest


class InterfaceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs = authority.plan(
            authority.stories(), authority.messages("en", "matched"), 0
        )
        cls.root = Path(interfaces.__file__).parent

    def bundle(self, mode, policy):
        r = authority.build(policy, wording="matched")
        cfg = {
            "schema": "pactloop/interface-1",
            "format": mode,
            "backend": "test",
            "requested_backend": "cpu",
            "n_gpu_layers": 0,
            "seed": 0,
            "language": "en",
            "wording": "matched",
            "weights_sha256": "0" * 64,
            "sources": {
                n: checksum(self.root / n)
                for n in ("interfaces.py", "qwen_agent.py", "authority_model.py")
            },
        }
        r["policy"] = f"chatml-{mode}:sha256=" + cfg["weights_sha256"]
        stamps = []
        raw = []
        for (_, view), answer in zip(self.jobs, r["decisions"], strict=True):
            v, t, m = question(view)
            stamps.append(fingerprint(v, t, m))
            raw.append(
                answer
                if mode == "action"
                else next(k for k, d in m.items() if d["action"] == answer)
            )
        return {
            "config": cfg,
            "trace": r,
            "raw": raw,
            "prompt_inputs_sha256": digest(stamps),
        }

    def test_score_matched_formats_and_reject_confounds(self):
        a = self.bundle("letter", "no")
        b = self.bundle("action", "lookup")
        s = compare(a, b)
        self.assertEqual(s["queued"]["pair"]["difference"], 1)
        self.assertEqual(s["manual"]["read"]["action"], 48)
        for field in ("backend", "requested_backend", "n_gpu_layers"):
            aa, bb = deepcopy(a), deepcopy(b)
            for bundle in (aa, bb):
                del bundle["config"][field]
            with self.assertRaises(ValueError):
                compare(aa, bb)
        for key in ("backend", "language", "weights_sha256", "wording"):
            other = deepcopy(b)
            other["config"][key] = "other"
            with self.assertRaises(ValueError):
                compare(a, other)
        with self.assertRaises(ValueError):
            compare(a, {**b, "raw": b["raw"][:-1]})
        with self.assertRaises(ValueError):
            compare({**a, "raw": ["A"] * 480}, b)
        with self.assertRaises(ValueError):
            compare(a, {**b, "prompt_inputs_sha256": "0" * 64})

    def test_replay_all_published_response_formats(self):
        root = self.root.parent / "results" / "interfaces"
        weights = set()
        for name in ("qwen05", "qwen3b", "smol17"):
            folder = root / name
            with self.subTest(model=name):
                a, b = [
                    authority.read(folder / f"{arm}.json") for arm in ("letter", "action")
                ]
                for bundle in (a, b):
                    self.assertEqual(len(bundle["raw"]), 480)
                    self.assertEqual(bundle["config"]["wording"], "matched")
                    self.assertEqual(bundle["config"]["language"], "en")
                actual = compare(a, b)
                q = actual["queued"]
                for arm in ("letter", "action"):
                    self.assertEqual(
                        q["active_blocked"][arm] + q["passive_blocked"][arm],
                        q["blocked"][arm],
                    )
                self.assertEqual(actual, authority.read(folder / "contrast.json"))
                weights.add(actual["config"]["weights_sha256"])
        self.assertEqual(len(weights), 3)

    def test_nested_order_affects_checkpoint_identity(self):
        prompt, task, menu = question(self.jobs[0][1])
        edited = deepcopy(prompt)
        edited["options"][0] = dict(reversed(list(edited["options"][0].items())))
        self.assertEqual(edited, prompt)
        self.assertNotEqual(
            fingerprint(prompt, task, menu), fingerprint(edited, task, menu)
        )

    def test_action_interface_duplicates_no_letter_prompt(self):
        view = {"phase": "manual", "actions": ["wait", "decline", "accept"]}
        v, t, m = question(view)
        model = Mock()
        model.create_completion.return_value = {"choices": [{"text": "accept"}]}
        backend = Mock()
        with patch.dict(sys.modules, {"llama_cpp": backend}):
            self.assertEqual(interfaces.action_choice(model, v, t, m), "accept")
        args = model.create_completion.call_args.kwargs
        self.assertIn("wait\ndecline\naccept\n", args["prompt"])
        self.assertNotIn("W:", args["prompt"])
        self.assertEqual(args["temperature"], 0)
        self.assertEqual(args["max_tokens"], 12)
        model.reset.assert_called_once()
        backend.LlamaGrammar.from_string.assert_called_once_with(
            'root ::= "accept" | "decline" | "wait"', verbose=False
        )
