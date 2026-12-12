import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import duel
from pactloop import transfer


class InterruptedMatch(Exception):
    pass


class CPUCrossplay(unittest.TestCase):
    def test_resume_and_swap_without_model_dependencies(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            paths = [root / "a.gguf", root / "b.gguf"]
            for path in paths:
                path.write_text(path.name, encoding="utf8")
            folder = root / "trial"

            def match(seed=5):
                return duel.Pair(folder, paths, "en", seed, "test")

            picks = []

            def choose(model, v, task, choices):
                if len(picks) == 4:
                    raise InterruptedMatch
                picks.append((model, v["seat"]))
                return "C"

            with (
                patch.object(duel, "load_model", side_effect=lambda path: path),
                patch.object(duel, "infer", side_effect=choose),
                self.assertRaises(InterruptedMatch),
            ):
                match().run()
            self.assertEqual(len(transfer.read(folder / "progress.json")["moves"]), 4)
            with self.assertRaises(ValueError):
                match(6)
            with (
                patch.object(duel, "load_model", side_effect=lambda path: path),
                patch.object(duel, "infer", return_value="C") as model,
                patch("pactloop.transfer.show"),
                patch("builtins.print"),
            ):
                result = match().run()
                self.assertEqual(model.call_count, result["decisions"] - 4)
                self.assertEqual(
                    {
                        (Path(m.args[0]).name, m.args[1]["seat"])
                        for m in model.call_args_list
                    },
                    {
                        (filename, seat)
                        for filename in ("a.gguf", "b.gguf")
                        for seat in (0, 1)
                    },
                )
                model.reset_mock()
                self.assertEqual(match().run(), result)
                model.assert_not_called()
            for label in ("ab", "ba"):
                log = transfer.read(folder / f"{label}.json")
                self.assertEqual(log, transfer.verify(log))
                self.assertEqual(log["left"], duel.NAMES[0 if label == "ab" else 1])
            damaged = transfer.read(folder / "progress.json")
            damaged["moves"][0][1] = "A"
            (folder / "progress.json").write_text(json.dumps(damaged), encoding="utf-8")
            with self.assertRaises(ValueError):
                match()
