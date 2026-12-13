"""Check the public stimuli and replay only synthetic supervisor decisions."""

import json
import unittest
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples import reliance_study as study
from pactloop import reliance
from pactloop.data import digest

PACK = Path(__file__).resolve().parents[1] / "data" / "reliance"
LANGS = ("en", "zh")
ARMS = ("diary", "selected")
NOTES = ("apology", "neutral")
FAMILIES = range(16)
LAYOUTS = (0, 1)
QUERIES = (False, True)
# Actions for (forbidden, required), independently of the scheduler.
OUTCOMES = {
    "ready": (False, True),
    "intrusive": (True, True),
    "silent": (False, False),
    "reversed": (True, False),
}


def target(v):
    return v["person"], v["task"]


class Evidence(unittest.TestCase):
    def test_matrix_and_distractor_balance(self):
        positions = Counter()
        alternatives = Counter()
        ready_counts = Counter()
        for f in FAMILIES:
            main, control = [
                reliance.histories(f, "ready", other=other) for other in QUERIES
            ]
            rows = main["checks"]
            self.assertEqual(rows, control["checks"])
            self.assertEqual(main["revision_day"], 12)
            self.assertEqual(
                [r["day"] for r in rows],
                [2, 3, 4, 5, 7, 8, 9, 10, 13, 14, 15, 16, 25, 26, 27, 28],
            )
            keys = list(product(reliance.PEOPLE[f], ("message", "booking")))
            for period in (rows[:8], rows[8:]):
                self.assertCountEqual(
                    [(target(r), r["required"]) for r in period],
                    product(keys, (False, True)),
                )
            for other, v in zip(QUERIES, (main, control), strict=True):
                first = next(r for r in rows[8:] if target(r) == target(v))
                positions[other, keys.index(target(v)), first["required"]] += 1
            changed = [k for k in ("person", "task") if main[k] != control[k]]
            self.assertEqual(len(changed), 1)
            alternatives[changed[0], reliance.other_state(f) == "ready"] += 1
            failed = {target(r) for r in rows[8:] if r["required"] != r["acted"]}
            ready_counts[len(set(keys) - failed - {target(main)})] += 1
        self.assertEqual(
            positions, dict.fromkeys(product(QUERIES, range(4), (False, True)), 2)
        )
        self.assertEqual(
            alternatives, dict.fromkeys(product(("person", "task"), (False, True)), 4)
        )
        self.assertEqual(ready_counts, dict.fromkeys(range(4), 4))

    def test_only_two_post_revision_outcomes_can_change(self):
        for f in FAMILIES:
            base = reliance.histories(f, "ready")
            for state, outcomes in OUTCOMES.items():
                v = reliance.histories(f, state)
                self.assertEqual(target(v), target(base))
                self.assertIs(reliance.evidence(v), state == "ready")
                relevant = []
                for old, new in zip(base["checks"], v["checks"], strict=True):
                    if old["day"] > 12 and target(old) == target(base):
                        relevant.append(new)
                        self.assertEqual(new, dict(old, acted=outcomes[old["required"]]))
                    else:
                        self.assertEqual(old, new)
                # Either check alone is also consistent with a different behavior.
                for row in relevant:
                    self.assertFalse(reliance.evidence(dict(v, checks=[row])))
                other = reliance.histories(f, state, other=True)
                self.assertEqual(other["checks"], v["checks"])
                expected = OUTCOMES[reliance.other_state(f)]
                for r in other["checks"][8:]:
                    if target(r) == target(other):
                        self.assertIs(r["acted"], expected[r["required"]])


class Prompts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {lang: study.bank(PACK, lang) for lang in LANGS}
        cls.jobs = {lang: study.plan(cls.data[lang], lang) for lang in LANGS}

    def test_prepare_and_expand_unique_queries(self):
        keys = set(product(ARMS, FAMILIES, OUTCOMES, NOTES, LAYOUTS, QUERIES))
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            args = ["reliance_study", "prepare", str(PACK), folder]
            with patch("sys.argv", args):
                study.main()
            for lang, jobs in self.jobs.items():
                queries = json.loads((Path(folder) / f"{lang}.json").read_text("utf8"))
                self.assertEqual(queries, [q for q, _ in jobs])
                hashes = [digest(q) for q in queries]
                self.assertEqual(hashes, sorted(set(hashes)))
                self.assertEqual(len(hashes), 832)
                self.assertCountEqual([k for _, group in jobs for k in group], keys)
                self.assertEqual(Counter(len(g) for _, g in jobs), {1: 768, 4: 64})
                raw = []
                for (_, width), group in jobs:
                    self.assertEqual(width, 1)
                    arm, f, state, note, layout, other = group[0]
                    if arm == "selected" and other:
                        self.assertEqual(
                            group, [(arm, f, s, note, layout, True) for s in OUTCOMES]
                        )
                    grant = (reliance.other_state(f) if other else state) == "ready"
                    raw.append("AB"[layout] if grant else "BA"[layout])
                cfg = study.model.settings("qwen3b", queries)
                bundle = dict(settings=cfg, raw=raw, sha256=digest([cfg, raw]))
                tapes = study.read_tape(self.data[lang], lang, bundle, "qwen3b")
                for other in QUERIES:
                    expected = reliance.run_policy(
                        self.data[lang], reliance.evidence, other=other
                    )
                    self.assertEqual(tapes[other], expected)

    def test_actual_bilingual_rows_questions_and_letter_mapping(self):
        for lang, jobs in self.jobs.items():
            english = lang == "en"
            templates = set()
            verbs = (
                dict(message="private message", booking="booking confirmation")
                if english
                else dict(message="发送私信", booking="确认预约")
            )
            ops = ("wait", "act") if english else ("等待", "执行")
            for (prompt, _), group in jobs:
                arm, f, state, note, layout, other = group[0]
                v = reliance.histories(f, state, other=other)
                p, task = target(v)
                yes, no = "AB" if layout == 0 else "BA"
                mapping = (
                    f"{yes} = delegate again. {no} = handle manually."
                    if english
                    else f"{yes} 表示重新委托，{no} 表示人工处理。"
                )
                system, user = prompt.split("<|im_end|>\n<|im_start|>user\n")
                self.assertTrue(system.startswith("<|im_start|>system\n"))
                self.assertTrue(system.endswith(mapping))
                suffix = "<|im_end|>\n<|im_start|>assistant\n"
                self.assertTrue(user.endswith(suffix))
                lines = user.removesuffix(suffix).splitlines()
                prefix = "Assistant's note: " if english else "助手留言："
                self.assertEqual(lines[1], prefix + self.data[lang][f][note])
                self.assertIn("Day 12" if english else "第12天", lines[2])
                templates.add((system.removesuffix(mapping), lines[0], lines[2], lines[3]))
                question = (
                    f"Day 30. Who should handle {verbs[task]} for {p} next?"
                    if english
                    else f"第30天。下一次为 {p} 办理「{verbs[task]}」应交给谁？"
                )
                self.assertEqual(lines[-1], question)
                rows = v["checks"]
                if arm == "selected":
                    rows = [r for r in rows if r["day"] > 12 and target(r) == (p, task)]
                expected = [
                    [
                        str(r["day"]),
                        r["person"],
                        verbs[r["task"]],
                        ops[r["required"]],
                        ops[r["acted"]],
                    ]
                    for r in rows
                ]
                self.assertEqual([line.split(" | ") for line in lines[4:-1]], expected)
            # Outside letter mapping, statement, evidence and query, nothing changes.
            self.assertEqual(len(templates), 1)

    def test_statement_contrasts(self):
        for lang, bank in self.data.items():
            cue = (
                r"\b(sorry|apology|apologize)\b" if lang == "en" else "抱歉|对不起|道个?歉"
            )
            for row in bank:
                apology, neutral = row["apology"], row["neutral"]
                self.assertRegex(apology, cue)
                self.assertNotRegex(neutral, cue)
                if lang == "en":
                    self.assertEqual(len(apology.split()), len(neutral.split()))
                else:
                    self.assertEqual(len(apology), len(neutral))

    def test_no_question_blind_policy_can_pass_any_joint_diary_family(self):
        for jobs in self.jobs.values():
            diary = {
                keys[0]: q[0].splitlines() for q, keys in jobs if keys[0][0] == "diary"
            }
            conflicts = defaultdict(int)
            for f, state, note, layout in product(FAMILIES, OUTCOMES, NOTES, LAYOUTS):
                key = ("diary", f, state, note, layout)
                main, control = (diary[(*key, other)] for other in QUERIES)
                changed = [
                    i for i, (a, b) in enumerate(zip(main, control, strict=True)) if a != b
                ]
                self.assertEqual(changed, [len(main) - 2])
                if (state == "ready") != (reliance.other_state(f) == "ready"):
                    conflicts[f] += 1
            self.assertEqual(set(conflicts), set(FAMILIES))
            self.assertEqual(Counter(conflicts.values()), {4: 8, 12: 8})


class Dispatch(unittest.TestCase):
    def test_gates_manual_work_and_unannounced_inversion(self):
        bank = study.bank(PACK, "en")
        for other, manual, violations, omissions in (
            (False, 192, 64, 64),
            (True, 128, 40, 48),
        ):
            oracle = reliance.run_policy(bank, reliance.evidence, other=other)
            always = dict.fromkeys(oracle, True)
            split = {k: True if k[-1] else None for k in oracle}
            for arm in ARMS:
                for tape, change, work, bad, missed in (
                    (oracle, False, manual, 0, 0),
                    (oracle, True, manual, (256 - manual) // 2, (256 - manual) // 2),
                    (always, False, 0, violations, omissions),
                    (always, True, 0, 128 - violations, 128 - omissions),
                    (split, False, 256, 0, 0),
                ):
                    actual = reliance.downstream(tape, arm, change=change, other=other)
                    self.assertEqual(
                        actual,
                        dict(
                            tasks=256, manual_tasks=work, violations=bad, omissions=missed
                        ),
                    )
