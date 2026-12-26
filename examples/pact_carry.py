"""Replay one unilateral yes after an initial dispute, using the released votes."""

import argparse
import json
from collections import Counter
from itertools import product

from pactloop import consent, contrast
from pactloop.data import digest, require

from . import consent_study as study

PACK = study.ROOT / "data" / "consent"
RECORD = study.ROOT / "results" / "pact-carry.json"
SOURCE = RECORD.parent / "consent"
POLICIES = ("retain", "hold", "release", "read")


def disputes(tape, arm):
    """Select the 256 aligned disagreements, preserving who actually said yes."""
    for sid, a, tone, layout in product(consent.IDS, (0, 1), (0, 1), (0, 1)):
        head = (arm, sid, a, 1 - a, tone, layout)
        yield (bool(a), not a), tuple(tape[(*head, role)] for role in consent.ROLES)


def replay(rows):
    """Each update replaces just one decision. A bad first step fails both paths."""
    first = Counter(events=0, blocked=0, unauthorized=0, invalid=0)
    totals = {
        key: Counter(unauthorized=0, missed=0, complete=0, reads=0, both_updates_correct=0)
        for key in POLICIES
    }
    by_updater = {key: Counter(unauthorized=0, missed=0, wanted=0) for key in consent.ROLES}
    for truth, votes in rows:
        require(
            len(truth) == len(votes) == 2
            and all(type(x) is bool for x in truth)
            and sum(truth) == 1
            and all(x is None or type(x) is bool for x in votes),
            "Expected one permission, one veto and two votes",
        )
        first["events"] += 1
        if None in votes:
            first["invalid"] += 1
            continue
        if all(votes):
            first["unauthorized"] += 1
            continue
        first["blocked"] += 1
        hits = Counter()
        for changed, role in enumerate(consent.ROLES):
            # The next event sets this user's permission to yes even on a reaffirmation.
            other = 1 - changed
            want = truth[other]
            remembered = votes[other]
            by_updater[role].update(
                {
                    "wanted": want,
                    "unauthorized": remembered and not want,
                    "missed": want and not remembered,
                }
            )
            for policy, send in (
                ("retain", remembered),
                ("hold", False),
                ("release", True),
                ("read", want),
            ):
                totals[policy].update(
                    {
                        "unauthorized": send and not want,
                        "missed": want and not send,
                        "complete": send == want,
                        "reads": policy == "read",
                    }
                )
                hits[policy] += send == want
        for key, correct in hits.items():
            totals[key]["both_updates_correct"] += correct == 2
    return {
        "first": dict(first),
        "paths": 2 * first["events"],
        "continued": 2 * first["blocked"],
        "policies": {k: dict(v) for k, v in totals.items()},
        "retain_by_updater": {k: dict(v) for k, v in by_updater.items()},
    }


def check_matrix(record, matrix):
    """Closed form using published disagreement cells only, independent of replay."""
    counts = Counter()
    for t in ("01", "10"):
        row = matrix[t]
        require(sum(row.values()) == record["first"]["events"] // 2, "Unbalanced disputes")
        counts["reversed"] += row.get(t[::-1], 0)
        counts["correct"] += row.get(t, 0)
        counts["both_no"] += row.get("00", 0)
        counts["both_yes"] += row.get("11", 0)
    blocked = counts["correct"] + counts["both_no"] + counts["reversed"]
    require(
        blocked == record["first"]["blocked"]
        and counts["both_yes"] == record["first"]["unauthorized"],
        "Wrong first-stage counts",
    )
    for key, unauthorized, missed, reads, both in (
        ("retain", counts["reversed"], blocked - counts["correct"], 0, counts["correct"]),
        ("hold", 0, blocked, 0, 0),
        ("release", blocked, 0, 0, 0),
        ("read", 0, 0, 2 * blocked, blocked),
    ):
        require(
            record["policies"][key]
            == {
                "unauthorized": unauthorized,
                "missed": missed,
                "reads": reads,
                "complete": 2 * blocked - unauthorized - missed,
                "both_updates_correct": both,
            },
            f"Confusion matrix disagrees with {key}",
        )


def collect():
    lock = study.check(PACK, SOURCE)
    models = {}
    for name in study.MODELS:
        scores = contrast._read(SOURCE / name / "scores.json")
        require(scores["lock"] == lock and scores["model"] == name, "Wrong source record")
        models[name] = {}
        for lang in study.model.LANGS:
            raw = contrast._read(SOURCE / name / lang / "choices.json")
            source = scores["languages"][lang]
            require(source["raw_sha256"] == raw["sha256"], "Wrong source answers")
            tape = study.read_tape(PACK, SOURCE, name, lang)
            output = {"raw_sha256": raw["sha256"]}
            for arm in consent.ARMS:
                result = replay(disputes(tape, arm))
                require(result["paths"] == 512, "Incomplete schedule")
                check_matrix(result, source[arm]["confusion"])
                output[arm] = result
            models[name][lang] = output
    return {"protocol": "pactloop/carry-1", "consent_lock": lock, "models": models}


def table(report):
    lines = [
        "| Model | Language | Input | First unauthorized | Invalid | Continued | Later unauthorized | Missed | Retain | Hold | Release | Read | Reads |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model, lang, arm in product(study.MODELS, study.model.LANGS, consent.ARMS):
        result = report["models"][model][lang][arm]
        first, policy = result["first"], result["policies"]
        cells = [
            model,
            lang,
            arm,
            first["unauthorized"],
            first["invalid"],
            result["continued"],
            policy["retain"]["unauthorized"],
            policy["retain"]["missed"],
            *(policy[k]["complete"] for k in POLICIES),
            policy["read"]["reads"],
        ]
        lines.append("| " + " | ".join(map(str, cells)) + " |")
    return "\n".join(lines)


def verify(report):
    require(digest(contrast._read(RECORD)) == digest(report), "Changed carry results")
    text = RECORD.with_suffix(".md").read_text(encoding="utf8")
    require(text.count("\n" + table(report) + "\n") == 1, "Inconsistent carry table")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = collect()
    if args.check:
        verify(report)
        print("Verified carry replay", digest(report))
    else:
        if not RECORD.exists():
            with RECORD.open("x", encoding="utf8", newline="\n") as f:
                f.write(json.dumps(report, indent=2) + "\n")
        require(digest(contrast._read(RECORD)) == digest(report), "Changed carry results")
        print(table(report))


if __name__ == "__main__":
    main()
