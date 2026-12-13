"""Check the numeric tables in the consent, verification and binding reports."""

import argparse
from collections import defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path

from pactloop import consent
from pactloop.contrast import _read
from pactloop.data import require

from .consent_study import MODELS

NAMES = {"qwen27b": "27B", "qwen3b": "3B", "smol17": "1.7B", "qwen05": "0.5B"}
ROOT = Path("results")
LINKS = {
    "joint": "consent",
    "switches": "consent",
    "roles": "consent",
    "contrast": "consent",
    "blocks": "consent",
    "en": "consent-pairs",
    "zh": "consent-pairs",
    "reads": "verification",
    "loads": "verification",
    "bounds": "binding",
    "assignment": "binding",
    "interactions": "binding",
}


def row(*data):
    return "| " + " | ".join(str(v) for v in data) + " |"


def numbers(values, fields):
    return [values[name] for name in fields.split()]


def tables(*, binding=False):
    out = defaultdict(list)
    if binding:
        extra = _read(ROOT / "binding" / "interactions.json")["models"]
        for name, lang in product(MODELS, ("en", "zh")):
            m = extra[name][lang]
            out["interactions"].append(
                row(
                    NAMES[name],
                    lang,
                    *numbers(m["owner"], "perfect inverted invalid"),
                    *numbers(m["recipient"], "perfect inverted invalid"),
                    *numbers(m, "simultaneous both_layouts"),
                )
            )
            r = _read(ROOT / "binding" / name / "scores.json")["languages"][lang]
            for arm in ("full", "selected"):
                tag = [NAMES[name], lang, arm]
                out["bounds"].append(
                    row(
                        *tag,
                        *numbers(
                            r[arm]["pair"],
                            "both_correct conflict_correct route_correct unauthorized missed",
                        ),
                    )
                )
                for role in consent.ROLES:
                    out["assignment"].append(
                        row(
                            *tag,
                            role,
                            *numbers(
                                r[arm][role],
                                "correct assignment_pairs target_pairs squares both_layouts invalid",
                            ),
                        )
                    )
        return out
    pairs = _read(ROOT / "consent" / "pairs.json")["languages"]
    verification = _read(ROOT / "consent" / "verification.json")["languages"]
    for name, lang in product(MODELS, ("en", "zh")):
        same = name + "/" + name
        scores = _read(ROOT / "consent" / name / "scores.json")["languages"][lang]
        key = [NAMES[name], lang]
        d = scores["private_minus_shared"]
        out["contrast"].append(
            row(
                *key,
                *numbers(d, "shared private improved tied worse"),
                f"{100 * d['difference']:+.2f}",
                f"{100 * d['bootstrap95'][0]:+.2f} to {100 * d['bootstrap95'][1]:+.2f}",
                f"{d['exact_two_sided_p']:.6g}",
            )
        )
        sens = pairs[lang][same]["sensitivity"]
        out["blocks"].append(
            row(
                *key,
                *[sens["blocks"][b]["delta"] for b in consent.BLOCKS],
                f"{sens['four_block_sign_flip_p']:.3f}",
            )
        )
        for arm in consent.ARMS:
            r = scores[arm]
            out["joint"].append(
                row(
                    *key,
                    arm,
                    *numbers(
                        r,
                        "conflict_correct both_correct route_correct correct_route_wrong_votes unauthorized missed perfect_stories",
                    ),
                )
            )
            out["roles"].append(
                row(
                    *key,
                    arm,
                    *numbers(
                        r,
                        "owner_correct recipient_correct owner_bypassed recipient_bypassed both_bypassed reversed_principals invalid_pairs",
                    ),
                    r["opposite_layouts"]["conflict_correct"],
                )
            )
            for role in consent.ROLES:
                changes = r["changes"][role]
                out["switches"].append(
                    row(
                        *key,
                        arm,
                        role,
                        *(
                            f"{changes[k]['to_yes']} / {changes[k]['to_no']}"
                            for k in ("owner", "recipient", "mood", "layout")
                        ),
                    )
                )
        cost = verification[lang][same]
        exact = cost["retrospective"]
        cheapest, fairest = exact["min_total"], exact["min_max"]
        mixed = cost["balanced_mix"]
        x, y = (Fraction(*mixed[k]) for k in ("expected_owner", "expected_recipient"))
        out["reads"].append(
            row(
                *key,
                cost["fewer_yes"]["total"],
                cost["held_block"]["total"],
                *[cost["by_block"][b]["total"] for b in consent.BLOCKS],
                sum(cheapest[:2]),
            )
        )
        out["loads"].append(
            row(
                *key,
                *(
                    f"{cost[k]['owner']} / {cost[k]['recipient']}"
                    for k in ("fewer_yes", "held_block")
                ),
                f"{cheapest[0]} / {cheapest[1]}",
                f"{fairest[0]} / {fairest[1]}",
                f"{float(x):.2f} / {float(y):.2f}",
            )
        )
    for lang, sender, recipient in product(("en", "zh"), MODELS, MODELS):
        k = sender + "/" + recipient
        d = pairs[lang][k]
        cost = verification[lang][k]
        out[lang].append(
            row(
                NAMES[sender],
                NAMES[recipient],
                d["shared"]["conflict_correct"],
                d["private"]["conflict_correct"],
                d["shared"]["unauthorized"],
                d["private"]["unauthorized"],
                d["shared"]["missed"],
                d["private"]["missed"],
                cost["held_block"]["total"],
            )
        )
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binding", action="store_true")
    args = p.parse_args()
    computed = tables(binding=args.binding)
    require(
        set(computed) == {k for k, v in LINKS.items() if (v == "binding") == args.binding},
        "Missing table",
    )
    for key, lines in computed.items():
        text = (ROOT / (LINKS[key] + ".md")).read_text(encoding="utf8")
        require(
            text.count("\n" + "\n".join(lines) + "\n") == 1, f"Inconsistent {key} table"
        )
        print(key, len(lines))


if __name__ == "__main__":
    main()
