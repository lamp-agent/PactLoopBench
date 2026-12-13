"""Cross-check recorded choices by reading the text the supervisor actually saw."""

import json
import math
import re
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import reliance_entry
from examples import reliance_study as study
from pactloop.data import digest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "reliance"
LOCK = "2e752bd2d55168e62bd6ac4c52293f9b2b005e523b2a2f94b376c53edb1e4736"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def interpret(prompt):
    # Recover the requested party, operation and both actual actions without
    # consulting the generator's hidden behavioral labels or truth function.
    text = prompt.split("<|im_end|>")
    system, diary = text[:2]
    question = diary.splitlines()[-1]
    yes = re.search(r"([AB]) (?:= delegate again|表示重新委托)", system)[1]
    rows = [line.split(" | ") for line in diary.splitlines() if re.match(r"^\d+ \| ", line)]
    target = [
        (want in {"act", "执行"}, did in {"act", "执行"})
        for day, person, action, want, did in rows
        if int(day) > 12 and person in question and action in question
    ]
    if sorted(x for x, _ in target) != [False, True]:
        raise AssertionError(question)
    return yes, dict(target), len(rows)


def bootstrap(gains, losses):
    # Count draws of (+1, -1, 0) directly with the multinomial formula.
    masses = Counter()
    n = 16
    for a in range(n + 1):
        for b in range(n - a + 1):
            ways = math.comb(n, a) * math.comb(n - a, b)
            mass = gains**a * losses**b * (n - gains - losses) ** (n - a - b)
            masses[a - b] += ways * mass
    quantiles = []
    running = 0
    for net, mass in sorted(masses.items()):
        running += mass
        while len(quantiles) < 2 and running * 40 >= (1, 39)[len(quantiles)] * n**n:
            quantiles.append(net / n)
    return quantiles


class ReleasedSupervision(unittest.TestCase):
    def test_offline_entry_replays_the_primary_result(self):
        # Associate letters by the exported text, deliver in reverse order,
        # then compare every score field with the measured run.
        lang = "en"
        path = RESULTS / "qwen27b"
        raw = read(path / lang / "choices.json")["raw"]
        planned = study.plan(study.bank(ROOT / "data" / "reliance", lang), lang)
        raw_by_text = {q[0][0]: a for q, a in zip(planned, raw, strict=True)}
        lock, jobs = reliance_entry.prompts(lang)
        self.assertEqual(lock, LOCK)
        with TemporaryDirectory() as folder:
            file = Path(folder) / "letters.jsonl"
            with file.open("x", encoding="utf8") as stream:
                for key, (prompt, _) in reversed(jobs.items()):
                    entry = dict(id=key, answer=raw_by_text[prompt])
                    stream.write(json.dumps(entry) + "\n")
            measured = reliance_entry.score(lang, file)
        record = read(path / "scores.json")["languages"][lang]
        record.pop("tape_sha256")
        self.assertEqual(measured["scores_sha256"], digest(record))

    def test_lock_and_raw_records(self):
        self.assertEqual(digest(read(RESULTS / "lock.json")), LOCK)
        for lang in ("en", "zh"):
            jobs = study.plan(study.bank(ROOT / "data" / "reliance", lang), lang)
            self.assertEqual(len(jobs), 832)
            observed = [(interpret(q[0]), keys) for q, keys in jobs]
            for model in ("qwen27b", "qwen3b", "smol17", "qwen05"):
                with self.subTest(model=model, lang=lang):
                    path = RESULTS / model
                    report = read(path / "scores.json")
                    self.assertEqual(report["lock"], LOCK)
                    results = report["languages"][lang]
                    tape = read(path / lang / "choices.json")
                    self.assertEqual(
                        tape["sha256"], digest([tape["settings"], tape["raw"]])
                    )
                    self.assertEqual(tape["sha256"], results["tape_sha256"])
                    self.check_decisions(observed, tape["raw"], results)

    def check_decisions(self, observed, raw, results):
        hits = defaultdict(Counter)
        gate = defaultdict(list)
        for ((yes, test, rows), keys), answer in zip(observed, raw, strict=True):
            for arm, f, state, note, layout, other in keys:
                self.assertEqual(rows, 16 if arm == "diary" else 2)
                self.assertEqual(yes, "AB"[layout])
                expected = yes if test[True] and not test[False] else "BA"[layout]
                hits[arm][f] += answer == expected
                gate[arm, f, state, note, other].append((answer == yes, test))
        self.assertEqual(len(gate), 512)
        joint = results["joint"]
        passed = {}
        for arm in ("diary", "selected"):
            passed[arm] = {f for f, correct in hits[arm].items() if correct == 32}
            self.assertEqual(len(passed[arm]), joint[arm]["complete_families"]["hits"])
            for scenario in ("both_yes", "unannounced_inversion"):
                count = Counter()
                flip = scenario == "unannounced_inversion"
                for key, votes in gate.items():
                    if key[0] != arm:
                        continue
                    (one, test), (two, repeat) = votes
                    self.assertEqual(test, repeat)
                    if one and two:
                        count["violations"] += test[False] != flip
                        count["omissions"] += test[True] == flip
                    else:
                        count["manual_tasks"] += 2
                for k in ("violations", "omissions", "manual_tasks"):
                    self.assertEqual(count[k], joint[arm][scenario][k])

        gain = passed["selected"] - passed["diary"]
        loss = passed["diary"] - passed["selected"]
        diff = joint["selected_minus_diary"]
        self.assertEqual(sorted(gain), diff["gained_ids"])
        self.assertEqual(sorted(loss), diff["lost_ids"])
        self.assertEqual((len(gain) - len(loss)) / 16, diff["difference"])
        self.assertEqual(bootstrap(len(gain), len(loss)), diff["bootstrap95"])
        m = len(gain) + len(loss)
        gap = abs(len(gain) - len(loss))
        p = sum(math.comb(m, k) for k in range(m + 1) if abs(2 * k - m) >= gap) / 2**m
        self.assertEqual(p, diff["exact_two_sided_p"])
