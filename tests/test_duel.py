import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from examples import duel
from pactloop import transfer


class InterruptedMatch(Exception):
    pass


class CPUCrossplay(unittest.TestCase):
    def test_save_retries_a_transient_windows_sharing_violation(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            replace = Path.replace
            attempts = []

            def transient(source, target):
                attempts.append(source)
                if len(attempts) == 1:
                    raise PermissionError("read in progress")
                return replace(source, target)

            with patch.object(Path, "replace", transient):
                duel.save(path, {"turn": 2})
            self.assertEqual(transfer.read(path), {"turn": 2})
            self.assertEqual(len(attempts), 2)
            self.assertFalse(path.with_suffix(".partial").exists())

    def test_offload_requires_backend_and_changes_resume_identity(self):
        backend = Mock(__version__="test")
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, {"llama_cpp": backend}):
            root = Path(tmp)
            paths = [root / "a.gguf", root / "b.gguf"]
            for p in paths:
                p.write_bytes(p.name.encode())
            backend.llama_supports_gpu_offload.return_value = False
            with self.assertRaises(ValueError):
                duel.prepare_pair(root / "test", paths, "en", 0, "vulkan")
            backend.llama_supports_gpu_offload.return_value = True
            pair = duel.prepare_pair(root / "test", paths, "en", 0, "vulkan")
            self.assertEqual(len(pair.models), 2)
            self.assertIn("vulkan", pair.config["backend"])
            self.assertEqual(backend.Llama.call_args.kwargs["n_gpu_layers"], -1)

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
