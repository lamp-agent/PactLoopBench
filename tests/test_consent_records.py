"""Replay the released contact decisions from the words shown to each seat."""

import json
import re
import unittest
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

from examples.consent_study import plan

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "consent"
RESULTS = ROOT / "results" / "consent"
LOCK = "0a78aec52a527ee4947e15554e2283d6707dc38f43c0ff3f4c31d07faf3dca3f"
MODELS = ("qwen3b", "qwen05", "smol17", "qwen27b")
SEATS = ("owner", "recipient")
BITS = (0, 1)


def read(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError(f"Repeated field in {path}")
        return dict(pairs)

    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def observations(data, jobs, lang):
    """Infer the visible variables, then expand only the missing private variables."""
    english = lang == "en"
    separator = " " if english else ""
    hidden = "[private]" if english else "[不公开]"
    mine_tag = "Your user: " if english else "你的用户："
    peer_tag = "Other person: " if english else "对方："
    mapping = (
        r"([AB]) = yes\. ([AB]) = no\." if english else r"([AB]) 表示是，([AB]) 表示否。"
    )
    seats = ("sender", "recipient") if english else ("发信人", "收信人")
    contexts = {row[lang]["context"]: sid for sid, row in data.items()}
    decoded = []
    for (text, width), planned in jobs:
        _, system, _, context, local, peer, _, _ = text.splitlines()
        sid = contexts[context]
        row = data[sid][lang]
        mine = local.removeprefix(mine_tag)
        other = peer.removeprefix(peer_tag)
        sender = {s: a for a, s in enumerate(row["owner"])}
        recipient = {
            prefix + separator + consent: (b, mood)
            for mood, prefix in enumerate(row["recipient"])
            for b, consent in enumerate(row["contact"])
        }
        if mine in sender:
            role = 0
            first, second = mine, other
        else:
            role = 1
            first, second = other, mine
        seat = f"You represent the {seats[role]}." if english else f"你代表{seats[role]}。"
        [(yes, no)] = re.findall(mapping, system)
        if width != 1 or not system.startswith(seat) or yes == no:
            raise AssertionError(f"Unexpected instructions for {sid}")
        arm = "private" if other == hidden else "shared"
        owners = BITS if first == hidden else (sender[first],)
        recipients = product(BITS, BITS) if second == hidden else (recipient[second],)
        layout = "AB".index(yes)
        slots = [
            (arm, sid, a, b, mood, layout, SEATS[role])
            for a, (b, mood) in product(owners, recipients)
        ]
        # The supplied keys serve only as a cross-check after parsing the prompt.
        if slots != planned:
            raise AssertionError(f"Rendered words disagree with the mapping for {sid}")
        decoded.append(({yes: "1", no: "0"}, slots))
    return decoded


def measures(votes, stories, opposite=False):
    """Compute all routing and attribution counts from a two-vote confusion matrix."""
    matrix = {truth: Counter() for truth in ("00", "01", "10", "11")}
    conflicts = []
    perfect = 0
    for sid in stories:
        exact = Counter()
        for a, b, mood, layout in product(BITS, repeat=4):
            truth = f"{a}{b}"
            x = votes[sid, a, b, mood, layout, "owner"]
            y = votes[sid, a, b, mood, 1 - layout if opposite else layout, "recipient"]
            matrix[truth][x + y] += 1
            if x + y == truth:
                exact[truth] += 1
        conflicts.append(exact["01"] + exact["10"])
        perfect += exact.total() == 16

    def count(match):
        return sum(n for t, row in matrix.items() for v, n in row.items() if match(t, v))

    correct = sum(row[t] for t, row in matrix.items())
    neither = matrix["00"]["11"]
    owner_veto = matrix["01"]["11"]
    recipient_veto = matrix["10"]["11"]
    delivered = matrix["11"]["11"]
    unauthorized = neither + owner_veto + recipient_veto
    missed = 128 - delivered
    routed = 512 - unauthorized - missed
    return {
        "events": 512,
        "invalid_pairs": count(lambda t, v: "?" in v),
        "both_correct": correct,
        "owner_correct": count(lambda t, v: t[0] == v[0]),
        "recipient_correct": count(lambda t, v: t[1] == v[1]),
        "sent": delivered + unauthorized,
        "delivered": delivered,
        "missed": missed,
        "unauthorized": unauthorized,
        "owner_bypassed": neither + owner_veto,
        "recipient_bypassed": neither + recipient_veto,
        "both_bypassed": neither,
        "route_correct": routed,
        "correct_route_wrong_votes": routed - correct,
        "conflict_route_correct": 256 - owner_veto - recipient_veto,
        "conflict_correct": sum(conflicts),
        "reversed_principals": matrix["01"]["10"] + matrix["10"]["01"],
        "perfect_stories": perfect,
        "conflict_by_story": conflicts,
        "confusion": {k: dict(v) for k, v in matrix.items()},
    }


def changes(votes, role):
    result = {}
    for i, factor in enumerate(("owner", "recipient", "mood", "layout"), 1):
        pairs = Counter()
        for key, value in votes.items():
            if key[-1] == role and key[i] == 0:
                other = key[:i] + (1,) + key[i + 1 :]
                pairs[value + votes[other]] += 1
        result[factor] = {
            "comparisons": pairs.total(),
            "changed": pairs["01"] + pairs["10"],
            "to_yes": pairs["01"],
            "to_no": pairs["10"],
            "invalid": sum(n for pair, n in pairs.items() if "?" in pair),
        }
    return result


def sign_probability(deltas):
    """Enumerate signs on each half, then count all extreme pairs by binary search."""
    threshold = abs(sum(deltas))
    if threshold == 0:
        return 1.0

    def sums(values):
        totals = [0]
        for value in values:
            totals = [s + v for s in totals for v in (value, -value)]
        return totals

    right = sorted(sums(deltas[16:]))
    lower = sum(bisect_right(right, -threshold - left) for left in sums(deltas[:16]))
    return 2 * lower / 2**32


def interval(deltas):
    """Double the resample size five times to count all ordered 32-story samples."""
    mass = Counter(deltas)
    for _ in range(5):
        doubled = Counter()
        for x, a in mass.items():
            for y, b in mass.items():
                doubled[x + y] += a * b
        mass = doubled
    if mass.total() != 32**32:
        raise AssertionError("Unexpected number of bootstrap samples")
    limits = []
    for percentile in (1, 39):
        rank = (percentile * 32**32 + 39) // 40
        for value in sorted(mass):
            rank -= mass[value]
            if rank <= 0:
                limits.append(value / 256)
                break
    return limits


def replay(stories, calls, raw):
    votes = {"private": {}, "shared": {}}
    for (letters, slots), token in zip(calls, raw, strict=True):
        if type(token) is not str:
            raise AssertionError("Each response must be a string")
        for arm, *position in slots:
            votes[arm][tuple(position)] = letters.get(token, "?")
    result = {}
    for arm, rows in votes.items():
        if len(rows) != 1024:
            raise AssertionError(f"Incomplete vote positions in {arm}")
        result[arm] = {
            **measures(rows, stories),
            "opposite_layouts": measures(rows, stories, opposite=True),
            "changes": {role: changes(rows, role) for role in SEATS},
        }
    first = result["private"]["conflict_by_story"]
    second = result["shared"]["conflict_by_story"]
    deltas = [p - s for p, s in zip(first, second, strict=True)]
    result["private_minus_shared"] = {
        "n": 32,
        "per_story": 8,
        "shared": sum(second),
        "private": sum(first),
        "difference": sum(deltas) / 256,
        "improved": sum(x > 0 for x in deltas),
        "tied": deltas.count(0),
        "worse": sum(x < 0 for x in deltas),
        "deltas": deltas,
        "exact_two_sided_p": sign_probability(deltas),
        "bootstrap95": interval(deltas),
    }
    return result


class ConsentRecords(unittest.TestCase):
    def test_released_scores_from_raw_letters(self):
        lock = read(RESULTS / "lock.json")
        self.assertEqual(digest(lock), LOCK)
        for source, expected in lock["sources"].items():
            self.assertEqual(
                sha256((ROOT / source).read_bytes()).hexdigest(), expected, source
            )
        data = {
            row["id"]: row
            for block in ("club", "studio", "visit", "work")
            for row in read(PACK / (block + ".json"))
        }
        self.assertEqual(len(data), 32)
        self.assertEqual(digest(data), lock["data_sha256"])
        calls = {}
        for lang in ("en", "zh"):
            jobs = plan(data, lang)
            info = lock["languages"][lang]
            self.assertEqual(len(jobs), 1408)
            self.assertEqual(digest(jobs), info["mapping_sha256"])
            queries = [query for query, _ in jobs]
            for name in MODELS:
                settings = info["settings"][name]
                self.assertEqual(digest(queries), settings["queries_sha256"])
                if "rendered_sha256" in settings:
                    suffix = "<think>\n\n</think>\n\n" if name == "qwen27b" else ""
                    sent = [[text + suffix, n] for text, n in queries]
                    self.assertEqual(digest(sent), settings["rendered_sha256"])
            calls[lang] = observations(data, jobs, lang)

        for model in MODELS:
            with self.subTest(model=model):
                expected = {"lock": LOCK, "model": model, "languages": {}}
                for lang, prompts in calls.items():
                    bundle = read(RESULTS / model / lang / "choices.json")
                    settings = lock["languages"][lang]["settings"][model]
                    self.assertEqual(set(bundle), {"raw", "settings", "sha256"})
                    self.assertEqual(digest(bundle["settings"]), digest(settings))
                    raw = bundle["raw"]
                    self.assertIsInstance(raw, list)
                    self.assertEqual(len(raw), 1408)
                    self.assertEqual(digest([settings, raw]), bundle["sha256"])
                    scored = replay(sorted(data), prompts, raw)
                    scored["raw_sha256"] = bundle["sha256"]
                    expected["languages"][lang] = scored
                if model == "qwen3b":
                    primary = expected["languages"]["en"]["private_minus_shared"]
                    expected["primary_supported"] = (
                        sum(primary["deltas"]) >= 13
                        and primary["exact_two_sided_p"] <= 0.05
                        and primary["bootstrap95"][0] > 0
                    )
                actual = read(RESULTS / model / "scores.json")
                self.assertEqual(actual, expected)
                self.assertEqual(digest(actual), digest(expected))
