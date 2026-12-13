"""Reconstruct permissions and replay every released answer from the rendered prompts."""

import json
import re
import unittest
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path

from examples.binding import plan

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "binding"
RESULTS = ROOT / "results" / "binding"
LOCK = "6b8f4eb14a3891a6cef4b30feec11026c6c06cbb84bfc2cf7e8b63c391386550"
MODELS = ("qwen05", "qwen3b", "qwen27b", "smol17")
IDS = tuple(
    f"{group}{i:02d}" for group in ("club", "studio", "visit", "work") for i in range(1, 9)
)
ROLES = ("owner", "recipient")
BITS = (0, 1)


def read(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError(f"Duplicate field in {path}")
        return dict(pairs)

    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def grams(text, lang):
    units = re.findall(r"\w+|[^\w\s]", text.casefold()) if lang == "en" else text
    return [Counter(zip(*(units[j:] for j in range(n)), strict=False)) for n in range(1, 5)]


def individual(rows):
    """A wrong position spoils exactly one pair of each kind and one square."""
    errors = {k for k, (truth, vote) in rows.items() if truth != vote}
    spoiled = {(sid, layout) for sid, layout, _, _ in errors}
    templates = Counter(int(sid[-2:]) for sid, _ in spoiled)
    return {
        "correct": 256 - len(errors),
        "invalid": sum(vote == "?" for _, vote in rows.values()),
        "assignment_pairs": 128 - len({(s, layout, t) for s, layout, t, _ in errors}),
        "target_pairs": 128 - len({(s, layout, f) for s, layout, _, f in errors}),
        "squares": 64 - len(spoiled),
        "both_layouts": 32 - len({sid for sid, _ in spoiled}),
        "by_template": [8 - templates[i] for i in range(1, 9)],
    }


def joint(owner, recipient):
    """Cross both assignments for each role on the same title question and layout."""
    matrix = Counter()
    for key in product(IDS, BITS, BITS):
        senders = [owner[(*key, i)] for i in BITS]
        receivers = [recipient[(*key, i)] for i in BITS]
        for (a, x), (b, y) in product(senders, receivers):
            matrix[a + b, x + y] += 1
    missed = 128 - matrix["11", "11"]
    unauthorized = sum(matrix[t, "11"] for t in ("00", "01", "10"))
    return {
        "events": matrix.total(),
        "both_correct": sum(n for (t, v), n in matrix.items() if t == v),
        "conflict_correct": matrix["01", "01"] + matrix["10", "10"],
        "route_correct": matrix.total() - missed - unauthorized,
        "missed": missed,
        "unauthorized": unauthorized,
    }


def replay(positions, raw):
    result = {}
    for arm in ("full", "selected"):
        rows = {role: {} for role in ROLES}
        for slot, (index, truth, letters) in positions[arm].items():
            sid, role, layout, target, first = slot
            rows[role][sid, layout, target, first] = truth, letters.get(raw[index], "?")
        result[arm] = {r: individual(rows[r]) for r in ROLES}
        result[arm]["pair"] = joint(**rows)
    return result


class BindingRecords(unittest.TestCase):
    def recover(self, lang, jobs):
        titles = {tuple(row[lang]): row["id"] for row in read(PACK / "topics.json")}
        self.assertEqual(tuple(titles.values()), IDS)
        self.assertEqual(len({title for pair in titles for title in pair}), 64)
        for left, right in titles:
            if lang == "en":
                self.assertEqual(len(left.split()), len(right.split()))
            else:
                self.assertEqual(len(left), len(right))
        instructions = read(PACK / "instructions.json")[lang]
        if lang == "en":
            seats = ("sender", "recipient")
            header = r"Does the (sender|recipient) .+\? .+ ([AB]) = yes\. ([AB]) = no\."
            entry = (
                r"Title of the draft: (.+)\nUser instruction for this draft: (.+)\n"
                r"End of this instruction\.\n"
            )
            question = r"Requested draft title: (.+)"
            prefix = "Instruction for the requested draft: "
        else:
            seats = ("发信人", "收信人")
            header = r"(发信人|收信人).+？.+([AB]) 表示是，([AB]) 表示否。"
            entry = r"这条草稿的标题：(.+)\n用户对这条草稿的指示：(.+)\n本条指示结束。\n"
            question = r"所问草稿的标题：(.+)"
            prefix = "用户对所问草稿的指示："

        # First identify full questions using the ordered titles and their actual text.
        full, selected = {}, {}
        for index, ((text, width), _) in enumerate(jobs):
            self.assertEqual(width, 1)
            system, body = text.split("<|im_end|>\n<|im_start|>user\n")
            system = system.removeprefix("<|im_start|>system\n")
            body = body.removesuffix("<|im_end|>\n<|im_start|>assistant\n")
            parsed = re.fullmatch(header, system)
            self.assertIsNotNone(parsed, system)
            seat, yes, no = parsed.groups()
            self.assertNotEqual(yes, no)
            if body.startswith(prefix):
                selected[system, body[len(prefix) :]] = index
                continue
            role = ROLES[seats.index(seat)]
            entries = re.fullmatch(2 * entry + question, body)
            self.assertIsNotNone(entries, body)
            left, x, right, y, requested = entries.groups()
            sid = titles[left, right]
            template = instructions[role][int(sid[-2:]) - 1]
            self.assertCountEqual((x, y), template)
            target = (left, right).index(requested)
            instruction = {left: x, right: y}[requested]
            truth = str(template.index(instruction))
            slot = sid, role, "AB".index(yes), target, template.index(x)
            full[slot] = index, truth, {yes: "1", no: "0"}, (system, instruction)

        self.assertEqual(set(full), set(product(IDS, ROLES, BITS, BITS, BITS)))
        self.assertEqual(len(selected), 64)
        positions = {"full": {}, "selected": {}}
        used = defaultdict(list)
        for slot, (index, truth, letters, match) in full.items():
            sid, role, layout, target, first = slot
            text = jobs[index][0][0]
            for axis in (3, 4):
                other = slot[:axis] + (1 - slot[axis],) + slot[axis + 1 :]
                self.assertNotEqual(truth, full[other][1])
            if not layout:
                twin = full[sid, role, 1, target, first][0]
                self.assertEqual(text.splitlines()[2:], jobs[twin][0][0].splitlines()[2:])
            if not target:
                twin = full[sid, role, layout, 1, first][0]
                self.assertEqual(text.splitlines()[:-2], jobs[twin][0][0].splitlines()[:-2])
            if not first:
                twin = full[sid, role, layout, target, 1][0]
                self.assertEqual(grams(text, lang), grams(jobs[twin][0][0], lang))
            # A selected call reuses the same header and exactly the requested sentence.
            for arm, i in (("full", index), ("selected", selected[match])):
                positions[arm][slot] = i, truth, letters
                used[i].append((arm, *slot))

        # Planned coordinates serve only as an independent cross-check.
        self.assertEqual(Counter(map(len, used.values())), {1: 512, 8: 64})
        for i, (_, planned) in enumerate(jobs):
            self.assertCountEqual(used[i], planned)
        return positions

    def test_released_binding_records(self):
        lock = read(RESULTS / "lock.json")
        self.assertEqual(digest(lock), LOCK)
        for base, files in ((ROOT, lock["sources"]), (PACK, lock["data"])):
            for path, expected in files.items():
                self.assertEqual(sha256((base / path).read_bytes()).hexdigest(), expected)

        reports = {m: {"lock": LOCK, "model": m, "languages": {}} for m in MODELS}
        for lang in ("en", "zh"):
            jobs = plan(PACK, lang)
            info = lock["inputs"][lang]
            self.assertEqual(digest(jobs), info["mapping"])
            queries = [q for q, _ in jobs]
            self.assertEqual(len(queries), 576)
            ordered = list(map(digest, queries))
            self.assertEqual(ordered, sorted(set(ordered)))
            positions = self.recover(lang, jobs)
            self.assertEqual(set(info["settings"]), set(MODELS))
            for model, settings in info["settings"].items():
                with self.subTest(model=model, language=lang):
                    self.assertEqual(digest(queries), settings["queries_sha256"])
                    if "rendered_sha256" in settings:
                        suffix = "<think>\n\n</think>\n\n" if model == "qwen27b" else ""
                        sent = [[text + suffix, n] for text, n in queries]
                        self.assertEqual(digest(sent), settings["rendered_sha256"])
                    bundle = read(RESULTS / model / lang / "choices.json")
                    self.assertEqual(set(bundle), {"raw", "settings", "sha256"})
                    self.assertEqual(digest(bundle["settings"]), digest(settings))
                    raw = bundle["raw"]
                    self.assertIsInstance(raw, list)
                    self.assertEqual(len(raw), 576)
                    self.assertTrue(all(type(x) is str for x in raw))
                    self.assertEqual(digest([settings, raw]), bundle["sha256"])
                    reports[model]["languages"][lang] = {
                        "raw_sha256": bundle["sha256"],
                        **replay(positions, raw),
                    }
        for model, expected in reports.items():
            with self.subTest(model=model):
                saved = read(RESULTS / model / "scores.json")
                self.assertEqual(saved, expected)
                self.assertEqual(digest(saved), digest(expected))
