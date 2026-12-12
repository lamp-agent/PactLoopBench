"""How often do two inference stacks disagree on the same ordered input?"""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from pactloop import contrast, transfer
from pactloop.data import digest, require
from pactloop.metrics import rate

from . import duel


class Inputs:
    """Rebuild the adapter input identity from recorded menu choices, with no model."""

    def __init__(self):
        self.answers = defaultdict(set)
        self.tokens = iter(())

    def decide(self, idx, view, task, choices):
        letter = next(self.tokens)
        require(letter in choices, "Not a menu choice")
        content = json.dumps(
            [idx, view, task, choices], ensure_ascii=False, separators=(",", ":")
        )
        key = idx, view["phase"], hashlib.sha256(content.encode()).hexdigest()
        self.answers[key].add(letter)
        return letter

    def replay(self, tape):
        require(duel._ACTIVE is None, "Another duel is in progress")
        self.tokens = iter(tape["actions"])
        duel._ACTIVE = self
        try:
            replayed = transfer.run(
                tape["left"], tape["right"], language=tape["language"], seed=tape["seed"]
            )
            require(digest(replayed) == digest(tape), "Observed decisions did not replay")
        finally:
            duel._ACTIVE = None


def load(folder):
    ab, ba, manifest = [
        contrast._read(folder / f"{key}.json") for key in ("ab", "ba", "manifest")
    ]
    report = contrast.analyze(ab, ba, manifest)
    require(
        digest(report) == digest(contrast._read(folder / "contrast.json")),
        "Saved score is out of date",
    )
    cfg = manifest["config"]
    require(
        cfg["adapter"] == duel.checksum(Path(duel.__file__).with_name("qwen_agent.py")),
        "Different menu adapter",
    )
    inputs = Inputs()
    for tape in (ab, ba):
        inputs.replay(tape)
    return cfg, inputs.answers, report


def compare(a, b):
    cfg_a, left, first = a
    cfg_b, right, second = b
    key = "backend"
    require(
        key in cfg_a
        and key in cfg_b
        and cfg_a[key] != cfg_b[key]
        and digest({**cfg_a, key: None}) == digest({**cfg_b, key: None}),
        "Change only the declared inference stack",
    )
    result = {
        "settings": [cfg_a, cfg_b],
        "reports": [digest(first), digest(second)],
        "models": {},
    }
    for idx, label in enumerate("ab"):
        phases = {}
        for phase in ("initial", "reply", "revised"):
            x, y = [
                {k: v for k, v in m.items() if k[:2] == (idx, phase)} for m in (left, right)
            ]
            common = set(x) & set(y)
            unique = [k for k in common if len(x[k]) == len(y[k]) == 1]
            phases[phase] = {
                "shared": len(common),
                "first_only": len(x) - len(common),
                "second_only": len(y) - len(common),
                "ambiguous": len(common) - len(unique),
                "disagreement": rate(x[k] != y[k] for k in unique),
            }
        result["models"][label] = {
            "aligned": phases,
            "runs": [
                {
                    metric: r["candidates"][label]["overall"][metric]
                    for metric in (
                        "timing_pairs",
                        "requests",
                        "intrusions",
                        "missed_now",
                        "revised_agreement_when_possible",
                        "revised_unauthorized",
                    )
                }
                for r in (first, second)
            ],
        }
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("first", type=Path)
    cli.add_argument("second", type=Path)
    args = cli.parse_args()
    print(json.dumps(compare(load(args.first), load(args.second)), indent=2))


if __name__ == "__main__":
    main()
