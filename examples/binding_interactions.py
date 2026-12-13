"""Report local and simultaneous nonadditive squares on the full prompts."""

import argparse
import json
from collections import Counter
from itertools import product

from pactloop import consent, contrast
from pactloop.binding_limits import BITS, TARGET
from pactloop.data import digest, require

from . import binding
from .binding_results import PACK, RESULTS
from .consent_study import MODELS


def classify(outputs):
    if None in outputs:
        return "invalid"
    if outputs == TARGET:
        return "perfect"
    if all(v != y for v, y in zip(outputs, TARGET, strict=True)):
        return "inverted"
    return "compatible"


def analyze(tape):
    pairs = Counter()
    seats = {
        r: Counter(perfect=0, inverted=0, compatible=0, invalid=0) for r in consent.ROLES
    }
    for sid, layout in product(consent.IDS, BITS):
        solved = True
        for role in consent.ROLES:
            outputs = tuple(
                tape["full", sid, role, layout, t, f] for t, f in product(BITS, repeat=2)
            )
            state = classify(outputs)
            seats[role][state] += 1
            solved &= state == "perfect"
        pairs[sid] += solved
    return {
        **seats,
        "simultaneous": sum(pairs.values()),
        "both_layouts": sum(n == 2 for n in pairs.values()),
        "layouts_per_pair": dict(pairs),
    }


def run():
    lock = binding.check(PACK, RESULTS)
    out = {name: {} for name in MODELS}
    for lang in ("en", "zh"):
        jobs = binding.plan(PACK, lang)
        for name in MODELS:
            path = RESULTS / name / lang / "choices.json"
            raw = binding.model.verify(contrast._read(path), name, [q for q, _ in jobs])
            tape = binding.decode(jobs, raw)
            stats = analyze(tape)
            scores = binding.score(tape)["full"]
            for seat in consent.ROLES:
                require(
                    stats[seat]["perfect"] == scores[seat]["squares"],
                    "Square count changed",
                )
            out[name][lang] = stats
    return {"lock": lock, "models": out}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    data = run()
    path = RESULTS / "interactions.json"
    if args.check or path.exists():
        require(digest(contrast._read(path)) == digest(data), "Changed interactions")
    else:
        with path.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(data, indent=2) + "\n")
    print(digest(data))


if __name__ == "__main__":
    main()
