"""Replay title binding with the released tapes and a lexical transfer control."""

import argparse
import json
from pathlib import Path

from pactloop import consent, contrast
from pactloop.data import digest, require

from . import binding
from . import consent_controls as controls
from . import consent_study as study

PACK = Path("data/binding")
RESULTS = Path("results/binding")


def lexical(data, jobs, lang):
    """Fit on both principal statements in all earlier stories. No new labels."""
    learners = {}
    for role in consent.ROLES:
        # Recover one copy of every distinct labeled training utterance.
        corpus = {
            ex
            for block in consent.BLOCKS
            for ex in controls.training(data, lang, role, block)
        }
        require(len(corpus) == (64 if role == "owner" else 128), "Wrong transfer corpus")
        learners[role] = controls.fit(lang, sorted(corpus))
    tape = {}
    seen = {}
    for (text, _), keys in jobs:
        body = text.split("<|im_start|>user\n", 1)[1].split("<|im_end|>", 1)[0]
        role = keys[0][2]
        vote = learners[role](body)
        for k in keys:
            arm, sid, r, layout, target, _ = k
            require(r == role, "Multiple speakers in one prompt")
            if arm == "full":
                identity = sid, r, layout, target
                bag = controls.features(lang, body)
                require(
                    seen.setdefault(identity, bag) == bag,
                    "Distinct unigram or bigram counts",
                )
            tape[k] = vote
    result = binding.score(tape)
    for role in consent.ROLES:
        full = result["full"][role]
        require(full["correct"] == 128 and not full["assignment_pairs"], "Shortcut escaped")
    require(result["full"]["pair"]["both_correct"] == 128, "Wrong joint ceiling")
    return result


def check_models(h):
    for name in study.MODELS:
        result = binding.report(PACK, RESULTS, name, h)
        require(
            digest(result) == digest(contrast._read(RESULTS / name / "scores.json")),
            f"Binding scores differ for {name}",
        )
        print(name, digest(result))


def control():
    h = binding.check(PACK, RESULTS)
    lock = study.check(controls.PACK, controls.RESULTS)
    data = study.bank(controls.PACK)
    return {
        "lock": h,
        "training_lock": lock,
        "languages": {
            lang: lexical(data, binding.plan(PACK, lang), lang)
            for lang in study.model.LANGS
        },
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = control()
    path = RESULTS / "lexical.json"
    if args.check or path.exists():
        require(
            digest(result) == digest(contrast._read(path)), "Lexical comparison differs"
        )
    else:
        with path.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(result, indent=2) + "\n")
    print("Control", digest(result))
    if args.check:
        check_models(result["lock"])


if __name__ == "__main__":
    main()
