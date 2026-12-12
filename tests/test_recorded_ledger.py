import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import filtered, focused, ledger_model, ledger_study
from pactloop import contrast
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "ledger"
OUT = ROOT / "results"
LOCK = OUT / "ledger-lock.json"


class ScopeRecords(unittest.TestCase):
    def test_filtered_uses_exactly_the_four_latest_applicable_updates(self):
        from pactloop import ledger

        for lang in ledger_model.LANGS:
            blocks = ledger_study.bank(PACK, lang)
            eps = ledger.episodes()
            for (prompt, width), (_, layout, i) in filtered.plan(blocks):
                self.assertEqual(width, 4)
                ep = eps[i]
                log = ledger_study.history(ep, blocks[ep["family"]])
                short = filtered.filter_log(log)
                self.assertEqual(prompt, ledger_model.render(short, layout, 4))
                rows = short.splitlines()
                self.assertEqual(rows[-3:], log.splitlines()[-3:])
                self.assertEqual(len(rows), 8)
                for address in rows[-2:]:
                    for channel in ledger.CHANNELS:
                        prefix = address + " | " + channel + " | "
                        line = next(
                            s for s in reversed(log.splitlines()) if s.startswith(prefix)
                        )
                        self.assertIn(line, rows[1:-3])

    def test_filtered_answers_and_reference_tapes(self):
        for name in ledger_model.WEIGHTS:
            record = filtered.run(PACK, OUT, name)
            self.assertEqual(
                digest(record),
                digest(contrast._read(OUT / "filtered" / name / "scores.json")),
            )
            original = contrast._read(OUT / "ledger" / name / "scores.json")
            for lang in ledger_model.LANGS:
                self.assertEqual(
                    record["languages"][lang]["log"], original["languages"][lang]["log"]
                )

    def test_message_labels_and_candidates_are_locked(self):
        focused.check(PACK, LOCK)
        data = contrast._read(LOCK)
        self.assertEqual(data["primary"], ["qwen3b", "en", "robust_binding"])
        self.assertEqual(set(ledger_model.WEIGHTS), {"qwen3b", "qwen05"})
        for lang in ledger_model.LANGS:
            blocks = ledger_study.bank(PACK, lang)
            self.assertEqual(len({s for b in blocks for s in b.values()}), 48)
            original = {tuple(m): q for q, m in ledger_study.plan(blocks) if q[1] == 1}
            for (prompt, n), key in focused.plan(blocks):
                self.assertEqual(n, 1)
                self.assertIn(key, original)
                self.assertNotIn(focused.GENERIC, prompt)
                old = original[key][0]
                operation = next(
                    op
                    for op, meanings in ledger_study.MEANINGS.items()
                    if key[-1] in meanings.values()
                )
                self.assertEqual(
                    old.replace(focused.GENERIC, focused.QUESTIONS[operation]), prompt
                )

    def test_cannot_change_the_interpretation_of_a_message(self):
        with TemporaryDirectory() as tmp:
            pack = shutil.copytree(PACK, Path(tmp) / "pack")
            path = pack / "en.json"
            words = json.loads(path.read_text(encoding="utf-8"))
            a = words[0]
            a["pause"], a["now"] = a["now"], a["pause"]
            path.write_text(json.dumps(words), encoding="utf-8")
            with self.assertRaises(ValueError):
                focused.check(pack, LOCK)

    def test_replay_primary_secondary_and_prompt_extension(self):
        for name in ledger_model.WEIGHTS:
            folder = OUT / "ledger" / name
            recorded = contrast._read(folder / "scores.json")
            self.assertEqual(
                digest(ledger_study.score(PACK, contrast._read(LOCK), folder, name)),
                digest(recorded),
            )
            extended = focused.run(PACK, OUT, name)
            self.assertEqual(
                digest(extended),
                digest(contrast._read(OUT / "focused" / name / "scores.json")),
            )
            for lang in ledger_model.LANGS:
                self.assertEqual(
                    extended["languages"][lang]["generic"],
                    recorded["languages"][lang]["indexed"],
                )
                self.assertEqual(
                    extended["languages"][lang]["focused"]["robust_binding"]["n"], 144
                )
                self.assertEqual(
                    recorded["languages"][lang]["log"]["robust_all_eight"]["n"], 144
                )
