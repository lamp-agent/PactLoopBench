"""Score the frozen isolated-note readers on three new writing sets."""

import argparse
from itertools import product

from pactloop import contrast
from pactloop.data import digest, require
from pactloop.pact_notes import note

from . import pact_inputs as source
from . import pact_variants as variants
from .duel import save
from .pact_agent import text_agent
from .pact_models import REPORT, evaluate

NAMES = ("phrases", *source.MODELS)
SETS = ("original", *variants.VOICES)
DEST = variants.FOLDER / "results.json"


def score(answers, lang):
    require(len(answers) == 48, "Incomplete note decisions")
    # The frozen keys describe roles, item IDs and requested operations.
    # Ledger consumes the votes on those keys, never a second language judgment.
    stats = evaluate(answers, lang, "ledger")["all"]
    return {
        "local_correct": sum(v == k[3][0][1] for k, v in answers.items()),
        "invalid_letters": sum(v == "invalid" for v in answers.values()),
        **stats,
    }


def collect():
    output = {"lock": variants.check(), "raw": {}, "scores": {}}
    bank = variants.bank()
    base = contrast._read(REPORT)["models"]
    for lang in variants.LANGS:
        jobs = variants.plan(lang)
        scores = {name: {} for name in NAMES}
        output["scores"][lang] = scores
        output["raw"][lang] = {}
        for name in source.MODELS:
            original, _ = source.votes(name, lang)
            isolated = {k: v for k, v in original.items() if len(k[3]) == 1}
            old = score(isolated, lang)
            require(
                all(old[k] == v for k, v in base[name][lang]["ledger"]["all"].items()),
                "Different original Ledger score",
            )
            scores[name]["original"] = old
            bundle = contrast._read(variants.FOLDER / name / lang / "choices.json")
            raw = source.model.verify(bundle, name, [q for q, _ in jobs])
            output["raw"][lang][name] = bundle["sha256"]
            answers = {v: {} for v in variants.VOICES}
            for (_, full), token in zip(jobs, raw, strict=True):
                voice, *key = full
                value = source.model.decode(token, 1, key[2])[0]
                answers[voice][tuple(key)] = {None: "invalid", True: "yes", False: "no"}[
                    value
                ]
            for v, decisions in answers.items():
                scores[name][v] = score(decisions, lang)
        for voice in SETS:
            predictions = {}
            for domain, seat, layout, ev, item in isolated:
                value = ev[0][1]
                text = (
                    note(domain, seat, item, value, lang)
                    if voice == "original"
                    else bank[voice, lang, domain, item, seat, value]
                )
                data = {
                    "events": [{"item": item, "text": text}],
                    "memory": None,
                    "phase": "prepare",
                }
                predictions[domain, seat, layout, ev, item] = text_agent(data)["votes"][
                    item
                ]
            scores["phrases"][voice] = score(predictions, lang)
    return output


def table(data):
    lines = []
    for lang, name, voice in product(variants.LANGS, NAMES, SETS):
        results = data["scores"][lang][name]
        score = results[voice]
        delta = score["complete"] - results["original"]["complete"]
        line = [
            lang,
            name,
            voice,
            score["local_correct"],
            score["complete"],
            f"{delta:+d}",
            score["unauthorized"],
            score["missed"],
            score["paired_pass"],
        ]
        lines.append("| " + " | ".join(map(str, line)) + " |")
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    data = collect()
    if args.check or DEST.exists():
        require(digest(contrast._read(DEST)) == digest(data), "Changed transfer results")
    else:
        save(DEST, data)
    text = table(data)
    if args.check:
        document = source.RESULTS.parent / "pact-reword.md"
        require(
            document.read_text(encoding="utf8").count(text) == 1, "Changed transfer table"
        )
    print(digest(data))
    print(text)


if __name__ == "__main__":
    main()
