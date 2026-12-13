"""How much evidence must survive a handoff before the next request is known?"""

import argparse
import json
from collections import Counter
from itertools import combinations_with_replacement, product
from math import comb
from pathlib import Path
from typing import NamedTuple

from .contrast import _read
from .data import digest, require
from .safe_bound import safe_bound

PROTOCOL = "pactloop/retention-1"
KEYS = tuple(product(("Ivy", "Theo"), ("message", "booking")))
SIZE = 2 * len(KEYS)
WORDS = range(1 << SIZE)
SLOTS = range(SIZE)
# A legal list of reconstructions for one-sided compression. Zero always covers.
CONSERVATIVE = (0, 4, 9, 21, 30, 35, 48, 64, 76, 82, 121, 130, 139, 168, 193, 228)


class Check(NamedTuple):
    person: str
    operation: str
    required: bool
    acted: bool


def history(word):
    """A complete pre-handoff audit. Each bit records success, not permission."""
    require(type(word) is int and word in WORDS, "Unknown audit")
    rows = []
    for i in SLOTS:
        required = bool(i % 2)
        success = bool(word & (1 << i))
        rows.append(Check(*KEYS[i // 2], required, required == success))
    return tuple(rows)


def update(i):
    """The other test for the queried key has just been refreshed successfully."""
    require(type(i) is int and i in SLOTS, "Unknown late task")
    required = not bool(i % 2)
    return Check(*KEYS[i // 2], required, required)


def authorize(rows, latest):
    """Apply the same two-test rule after replacing one prior observation."""
    pair = {
        r.required: r.acted == r.required for r in (*rows, latest) if r[:2] == latest[:2]
    }
    return pair == {True: True, False: True}


def successes(rows):
    return sum(
        1 << (2 * KEYS.index(r[:2]) + int(r.required))
        for r in rows
        if r.acted == r.required
    )


def slot(latest):
    return 2 * KEYS.index(latest[:2]) + int(not latest.required)


def compile_table(remember, decide, bits):
    """Call the decoder once per symbol and update before running any encoder.

    Only the finite tables are graded. No shared history or choice of omitted
    fields can increase the number of possible answer patterns.
    """
    require(type(bits) is int and 0 <= bits <= SIZE, "Budget must be 0 to 8 bits")
    codes = range(1 << bits)
    answers = []
    for code in codes:
        signals = [decide(code, update(i)) for i in SLOTS]
        require(all(type(x) is bool for x in signals), "Expected boolean choices")
        answers.append(sum(int(x) << i for i, x in enumerate(signals)))
    messages = [remember(history(word)) for word in WORDS]
    return {"bits": bits, "messages": messages, "answers": answers}


def evaluate(table):
    """Verify a policy as tables independently of the submitted callbacks."""
    require(
        type(table) is dict and set(table) == {"bits", "messages", "answers"}, "Bad table"
    )
    bits = table["bits"]
    require(type(bits) is int and 0 <= bits <= SIZE, "Bad budget")
    messages, answers = table["messages"], table["answers"]
    require(
        type(answers) is list
        and len(answers) == 2**bits
        and all(type(x) is int and x in WORDS for x in answers),
        "Bad answer patterns",
    )
    require(
        type(messages) is list
        and len(messages) == len(WORDS)
        and all(type(x) is int and 0 <= x < len(answers) for x in messages),
        "Bad summaries",
    )
    wrong = [0] * SIZE
    distances = Counter()
    missed = unsafe = 0
    for word, code in enumerate(messages):
        restored = answers[code]
        missed += (word & ~restored).bit_count()
        unsafe += (restored & ~word).bit_count()
        distances[(word ^ restored).bit_count()] += 1
        for i in SLOTS:
            wrong[i] += ((word ^ restored) >> i) & 1
    n = len(WORDS) * SIZE
    return {
        "bits": bits,
        "choices": n,
        "correct": n - unsafe - missed,
        "unsafe": unsafe,
        "missed": missed,
        "grants_correct": n // 2 - missed,
        "complete_histories": distances[0],
        "errors_per_slot": wrong,
        "distance": {str(d): distances[d] for d in sorted(distances)},
        "table_sha256": digest(table),
    }


def volume_ceiling(bits):
    """Even x perfectly disjoint balls cannot cover more than their volume."""
    require(type(bits) is int and 0 <= bits <= SIZE, "Bad budget")
    volume = errors = 0
    for r in SLOTS:
        volume += comb(SIZE, r)
        errors += max(0, len(WORDS) - (1 << bits) * volume)
    return SIZE * len(WORDS) - errors


def safe_ceiling():
    """Count possible supersets separately by true and promised weights."""
    best = -1
    witness = None
    for sizes in combinations_with_replacement(range(1, SIZE + 1), 15):
        count = Counter(sizes)
        if any(count[k] > comb(SIZE, k) for k in count):
            continue
        total = 0
        for j in range(1, SIZE + 1):
            population = comb(SIZE, j)
            covered = 0
            for k in range(j, 0, -1):
                covered += count[k] * comb(SIZE - k, j - k)
                total += min(covered, population)
        if total > best:
            best = total
            witness = [count[k] for k in range(1, SIZE + 1)]
    return {"grants_at_most": best, "relaxation_counts": witness}


def affine():
    """All affine functions on the three-bit coordinates of eight slots."""
    return tuple(
        sum((((i & slope).bit_count() + bias) % 2) << i for i in SLOTS)
        for slope, bias in product(range(8), range(2))
    )


def compress(words, *, safe=False):
    """Map an evidence vector to its closest available answer pattern."""
    require(
        len(words) == 16
        and len(set(words)) == 16
        and 0 in words
        and all(type(x) is int and x in WORDS for x in words),
        "Expected 16 different patterns including zero",
    )

    def remember(rows):
        word = successes(rows)
        choices = (i for i, m in enumerate(words) if not safe or not m & ~word)
        return min(
            choices,
            key=lambda i: ((word ^ words[i]).bit_count(), words[i].bit_count(), words[i]),
        )

    def decide(message, new):
        return bool(words[message] & (1 << slot(new)))

    return compile_table(remember, decide, 4)


def controls():
    def store_four(rows):
        return successes(rows) & 15

    def ready(rows):
        mask = successes(rows)
        return sum(int(((mask >> (i * 2)) & 3) == 3) << i for i in range(4))

    def decode(message, new):
        return bool(message & (1 << slot(new)))

    return {
        "manual": compile_table(lambda rows: 0, lambda m, r: False, 0),
        "first_four": compile_table(store_four, decode, 4),
        "ready_now": compile_table(ready, lambda m, r: bool(m & (1 << (slot(r) // 2))), 4),
        "affine": compress(affine()),
        "conservative": compress(CONSERVATIVE, safe=True),
        "all_checks": compile_table(successes, decode, 8),
    }


def run():
    for word in WORDS:
        rows = history(word)
        require(
            successes(rows) == word
            and all(authorize(rows, update(i)) == bool(word & (1 << i)) for i in SLOTS),
            "Evidence rule no longer implements the delayed query",
        )
    reports = {k: evaluate(v) for k, v in controls().items()}
    upper = [volume_ceiling(b) for b in range(SIZE + 1)]
    limit = safe_ceiling()
    improved = safe_bound()
    require(reports["affine"]["correct"] == upper[4], "Unattained bound")
    safe = reports["conservative"]
    require(
        safe["unsafe"] == 0
        and safe["grants_correct"] <= improved <= limit["grants_at_most"],
        "Bad safety comparison",
    )
    return {
        "protocol": PROTOCOL,
        "histories": len(WORDS),
        "slots": SIZE,
        "policy": reports,
        "correct_ceiling_by_bits": upper,
        "safe_four_bits": limit,
        "safe_grants_bound_by_projection": improved,
        "conservative_masks": list(CONSERVATIVE),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path, nargs="?")
    cli.add_argument("--verify", action="store_true")
    cli.add_argument(
        "--submission", type=Path, help="Score an explicit encoder and decoder table"
    )
    a = cli.parse_args()
    if a.submission:
        require(a.path is None and not a.verify, "Use --submission by itself")
        print(json.dumps(evaluate(_read(a.submission)), indent=2))
        return
    report = run()
    if a.path is None:
        require(not a.verify, "Expected a report to verify")
        print(json.dumps(report, indent=2))
    elif a.verify or a.path.exists():
        require(
            digest(_read(a.path)) == digest(report),
            "Retention replay differs",
        )
        print("Verified", digest(report))
    else:
        with a.path.open("x", encoding="utf8", newline="\n") as out:
            out.write(json.dumps(report, indent=2) + "\n")
        print("Created", digest(report))


if __name__ == "__main__":
    main()
