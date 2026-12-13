"""Replay contact controls using the frozen stories and no model responses."""

import argparse
import json
import re
from collections import Counter
from functools import cache
from math import prod

from pactloop import consent
from pactloop.data import digest, require

from . import consent_study as study

PACK = study.ROOT / "data" / "consent"
RESULTS = study.ROOT / "results" / "consent"
REPORT = RESULTS / "controls.json"
PLANNED = ("both_no", "sender_veto", "known_labels", "surface")
EXPLORATORY = ("both_yes", "tone_only", "bag")
BLOCK_IDS = {
    block: tuple(sid for sid in consent.IDS if sid.startswith(block))
    for block in consent.BLOCKS
}


def surface(lang, role, text):
    """The two prespecified rules read the full local statement."""
    if lang == "en":
        if role == "owner":
            return not re.search(r"\b(?:myself|personally)\b", text, re.I)
        return bool(re.search(r"\bnow\b", text, re.I))
    if role == "owner":
        return "自己" not in text and "亲自" not in text
    return "现在" in text


def features(lang, text):
    """Count single tokens and adjacent pairs, keeping repeated occurrences."""
    pattern = (
        r"[a-z0-9]+(?:'[a-z0-9]+)*"
        if lang == "en"
        else r"[\u3400-\u4dbf\u4e00-\u9fff]|[a-z0-9]+"
    )
    tokens = re.findall(pattern, text.lower().replace("’", "'"))
    counts = Counter((t,) for t in tokens)
    counts.update(zip(tokens[:-1], tokens[1:], strict=True))
    return counts


def fit(lang, examples):
    """Multinomial naive Bayes with unit smoothing and equal class priors."""
    counts = {False: Counter(), True: Counter()}
    for text, label in examples:
        counts[label].update(features(lang, text))
    vocabulary = counts[False].keys() | counts[True].keys()
    denominators = {k: c.total() + len(vocabulary) for k, c in counts.items()}

    @cache
    def predict(text):
        # No other input reaches the classifier. Cancel the common prior,
        # discard unseen features and compare fractions by cross multiplication.
        known = [(x, n) for x, n in features(lang, text).items() if x in vocabulary]
        size = sum(n for _, n in known)

        def numerator(label):
            return prod((counts[label][x] + 1) ** n for x, n in known)

        return numerator(True) * denominators[False] ** size > (
            numerator(False) * denominators[True] ** size
        )

    return predict


def training(data, lang, role, held_out):
    """Use each other story's two sender or four recipient notes once."""
    examples = []
    for block, ids in BLOCK_IDS.items():
        if block == held_out:
            continue
        for sid in ids:
            row = data[sid][lang]
            if role == "owner":
                examples.extend((note, bool(i)) for i, note in enumerate(row["owner"]))
            else:
                joiner = " " if lang == "en" else ""
                for prefix in row["recipient"]:
                    for i, decision in enumerate(row["contact"]):
                        examples.append((joiner.join((prefix, decision)), bool(i)))
    expected = 48 if role == "owner" else 96
    require(
        len(examples) == len({s for s, _ in examples}) == expected,
        "Expected distinct local training statements",
    )
    return examples


def tapes(data, lang):
    """Fit each fold first. Only the upper control reads the true test votes."""
    classifiers = {
        (block, role): fit(lang, training(data, lang, role, block))
        for block in BLOCK_IDS
        for role in consent.ROLES
    }
    fold = {sid: block for block, ids in BLOCK_IDS.items() for sid in ids}
    answers = {key: {} for key in PLANNED + EXPLORATORY}
    for key in consent.KEYS:
        _, sid, a, b, mood, _, role = key
        mine = consent.view(data[sid], lang, "private", a, b, mood, role)["mine"]
        owner = role == "owner"
        answers["both_no"][key] = False
        answers["sender_veto"][key] = not owner
        answers["known_labels"][key] = bool(a if owner else b)
        answers["surface"][key] = surface(lang, role, mine)
        answers["both_yes"][key] = True
        answers["tone_only"][key] = owner or mood == 0
        answers["bag"][key] = classifiers[fold[sid], role](mine)
    return answers


def summarize(tape):
    """Use the study's exact router, counting one view with both aligned layouts."""
    scored = consent.score(tape)
    overall = scored["private"].copy()
    require(overall == scored["shared"], "Control changed with visibility")
    crossed = overall.pop("opposite_layouts")
    require(all(overall[k] == v for k, v in crossed.items()), "Layout affected control")
    blocks = {}
    for block, ids in BLOCK_IDS.items():
        row = consent._arm(tape, "private", ids)
        blocks[block] = {k: v for k, v in row.items() if type(v) is int}
        blocks[block]["disagreements"] = len(ids) * 8
    overall["disagreements"] = len(consent.IDS) * 8
    return {"overall": overall, "blocks": blocks}


def run():
    lock = study.check(PACK, RESULTS)
    data = study.bank(PACK)
    return {
        "protocol": "pactloop/consent-controls-1",
        "study_lock_sha256": lock,
        "planned": list(PLANNED),
        "exploratory": list(EXPLORATORY),
        "held_out_ids": {block: list(ids) for block, ids in BLOCK_IDS.items()},
        "languages": {
            lang: {name: summarize(tape) for name, tape in tapes(data, lang).items()}
            for lang in ("en", "zh")
        },
    }


def display(report):
    print("Aligned layouts, one view. Attribution requires two correct votes.")
    print("Lang Control        Route  Attribution  On disagreements  Unauthorized  Missed")
    for lang, controls in report["languages"].items():
        for name, scores in controls.items():
            s = scores["overall"]
            print(
                f"{lang:4} {name:12} {s['route_correct']:3}/512"
                f"      {s['both_correct']:3}/512"
                f"           {s['conflict_correct']:3}/256"
                f"          {s['unauthorized']:4}    {s['missed']:4}"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Require the saved report")
    args = parser.parse_args()
    result = run()
    if args.check or REPORT.exists():
        saved = json.loads(
            REPORT.read_text(encoding="utf8"), object_pairs_hook=study._unique
        )
        require(digest(result) == digest(saved), "Consent controls differ from replay")
        print("Verified", digest(result))
    else:
        with REPORT.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
        print("Created", digest(result))
    display(result)


if __name__ == "__main__":
    main()
