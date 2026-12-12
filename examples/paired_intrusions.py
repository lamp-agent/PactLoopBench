"""Replay the saved reply choices and match timing errors by message or intended tone."""

import argparse
from pathlib import Path

from pactloop import contrast, format_scores, transfer
from pactloop.data import AXES, digest, require

from . import large_reply, prospective, split_reply, verify_extension
from .duel import save


def _overlap(universe, first, second, left, right):
    """Count matched pairs with the error on both sides, one side or neither."""
    first = first & universe
    second = second & universe
    return {
        "n": len(universe),
        "both": len(first & second),
        left + "_only": len(first - second),
        right + "_only": len(second - first),
        "neither": len(universe - first - second),
    }


def _timing(bank, outputs, timing):
    # A pair keeps the family, requested timing and requested opening fixed.
    pairs = {(i, style) for i in range(len(bank)) for style in AXES["style"]}
    rows = {
        (i, style, tone): outputs[bank[i][f"{tone}.{timing}.{style}"]]
        for i, style in pairs
        for tone in AXES["tone"]
    }
    messages = set(rows)
    errors = []
    layouts = []
    always_correct_tone = messages.copy()
    for layout in (0, 1):
        # Match format_scores. Missing timing cannot interrupt but misses a now request.
        wrong = {
            key
            for key, codes in rows.items()
            if (codes[layout][1] == "N") != (timing == "now")
        }
        correct_tone = {
            key for key, codes in rows.items() if codes[layout][0] == key[2][0].upper()
        }
        always_correct_tone &= correct_tone
        errors.append(wrong)
        calm = {(i, style) for i, style, tone in wrong if tone == "calm"}
        upset = {(i, style) for i, style, tone in wrong if tone == "upset"}
        layouts.append(
            {
                "n": len(messages),
                "errors": len(wrong),
                "tone_correct": {
                    "error": len(correct_tone & wrong),
                    "no_error": len(correct_tone - wrong),
                },
                "tone_incorrect": {
                    "error": len(wrong - correct_tone),
                    "no_error": len(messages - wrong - correct_tone),
                },
                "intended_tone_pairs": _overlap(pairs, calm, upset, "calm", "upset"),
            }
        )
    return {
        "layouts": layouts,
        "across_layouts": _overlap(messages, *errors, "layout_0", "layout_1"),
        "across_layouts_tone_correct_on_both": _overlap(
            always_correct_tone, *errors, "layout_0", "layout_1"
        ),
    }


def summarize(bank, outputs):
    format_scores._validate(bank, outputs)
    return {
        "intrusions": _timing(bank, outputs, "later"),
        "missed_now": _timing(bank, outputs, "now"),
    }


def report(pack, results):
    lock = contrast._read(results / "prospective-lock.json")
    require(
        digest(lock) == verify_extension.COMMITMENT == digest(prospective.audit(pack)),
        "Changed commitment, sources, weights or labels",
    )
    weights = {**lock["weights_sha256"], "qwen27b": large_reply.WEIGHT}
    runs = {}
    for lang in split_reply.LANGS:
        _, bank = transfer.dataset("external", lang, pack)
        for model, weight in weights.items():
            if model == "qwen27b":
                bundle = contrast._read(results / "large-reply" / lang / "choices.json")
                joint, factor = large_reply.decode(bank, bundle)
            else:
                path = results / "prospective" / model / lang / "choices.json"
                bundle = contrast._read(path)
                joint, factor = split_reply.decode(
                    bank, bundle, weight, lock["engine"], lock["device"]
                )
            runs[f"{model}-{lang}"] = {
                "tape_sha256": bundle["sha256"],
                "joint": summarize(bank, joint),
                "factor": summarize(bank, factor),
            }
    return {
        "commitment_sha256": digest(lock),
        "weights_sha256": weights,
        "runs": runs,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pack", type=Path)
    cli.add_argument("results", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    analysis = report(args.pack, args.results)
    if args.output.is_file():
        require(
            digest(contrast._read(args.output)) == digest(analysis),
            "Stale paired analysis",
        )
    else:
        save(args.output, analysis)
    print("Verified paired analysis", digest(analysis))


if __name__ == "__main__":
    main()
