"""Rebuild memory contrasts from the released one-letter replies."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from pactloop import robustness as study
from pactloop.data import digest, require

from . import memory_accounting, repeated_prompts
from . import memory_replication as plan

DEST = plan.DEST / "results.json"


def tally(name, root, data, source):
    votes = {key: {} for key in data}
    evidence = {}
    for lang in plan.model.LANGS:
        tape = study.load(source / name / lang / "choices.json")
        raw = plan.model.verify(tape, name, plan.inputs(data, lang))
        evidence[lang] = tape["sha256"]
        for (qid, bank, _), letter in zip(plan.mapping(data, lang), raw, strict=True):
            votes[bank][qid] = letter if letter in ("A", "B") else None
    sets = {}
    stability = {}
    accounting = {}
    for key, (manifest, packet, jobs) in data.items():
        letters = [votes[key][q["id"]] for q in packet["questions"]]
        response = study.answer_packet(packet, name, letters)
        result = study.score(root / key, response, expect_key=manifest["key_sha256"])
        stability[key] = result["layout_sensitivity"]
        accounting.update(memory_accounting.details(jobs, votes[key], result))
        for group, counts in result["public_sets"].items():
            require(
                group not in sets and counts["carry"]["paths"] == 768,
                "Repeated or incomplete block",
            )
            sets[group] = counts
    require(len(sets) == 8, "Missing a language or writing set")
    return {
        "raw": evidence,
        "swaps": stability,
        "sets": sets,
        "accounting": accounting,
        "prompts": repeated_prompts.compare(name, data, source),
    }


def collect(source=plan.DEST):
    with TemporaryDirectory() as d:
        root = Path(d)
        data = plan.packets(root)
        return {
            "input_sha256": plan.check(data),
            "models": {name: tally(name, root, data, source) for name in plan.WEIGHTS},
        }


def rows(result):
    for name, model in result["models"].items():
        for group, counts in sorted(model["sets"].items()):
            bank, lang = group.split("/")
            a, b = counts["outcome"], counts["carry"]
            diff = [b[k] - a[k] for k in ("complete", "unauthorized", "missed")]
            yield [
                name,
                lang,
                bank,
                a["complete"],
                b["complete"],
                *(f"{n:+d}" for n in diff),
                b["unauthorized"],
                b["missed"],
                counts["ledger"]["complete"],
            ]


def table(result):
    return "\n".join("| " + " | ".join(map(str, values)) + " |" for values in rows(result))


def directions_table(result):
    lines = []
    for name, model in result["models"].items():
        changes = Counter()
        for counts in model["sets"].values():
            a, b = counts["outcome"], counts["carry"]
            change = b["complete"] - a["complete"]
            changes["up" if change > 0 else "down" if change < 0 else "tie"] += 1
            changes["more_extra"] += b["unauthorized"] > a["unauthorized"]
            changes["less_missed"] += b["missed"] < a["missed"]
        for group in model["accounting"].values():
            first, second = (
                row["gained"] - row["lost"] for row in group["layouts"].values()
            )
            changes["reversed"] += first * second < 0
        fields = ("up", "tie", "down", "more_extra", "less_missed", "reversed")
        values = [name, *(changes[k] for k in fields)]
        lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def layout_table(result):
    lines = []
    for name, model in result["models"].items():
        for group, info in sorted(model["accounting"].items()):
            writer, lang = group.split("/")
            values = [name, lang, writer, info["opposite_valid"]]
            for layout in ("0", "1"):
                a = info["layouts"][layout]
                extra = a["peer_only"] + a["update_only"] + a["both"]
                delta = (a["gained"] - a["lost"], extra, -a["recovered"])
                values.append(" / ".join(f"{n:+d}" for n in delta))
            lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def attribution_table(result):
    """Account for the extra operations before counting changes to whole histories."""
    lines = []
    for name, model in result["models"].items():
        for lang in plan.model.LANGS:
            totals = Counter()
            for group, info in model["accounting"].items():
                if group.endswith("/" + lang):
                    for layout in info["layouts"].values():
                        totals.update(layout)
            require(totals["paths"] == 4 * 768, "Incomplete attribution")
            fields = ("recovered", "peer_only", "update_only", "both", "gained", "lost")
            values = [name, lang, *(totals[k] for k in fields)]
            lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def overlap_table(result):
    """Separate known wording from previous answers by the same checkpoint."""
    lines = []
    for name, model in result["models"].items():
        for lang, prompts in model["prompts"].items():
            cells = []
            for key in ("original", "rewritten"):
                group = prompts[key]
                cells.append(
                    f"{group['agree']}/{group['paired']}" if group["paired"] else "n/a"
                )
            values = [
                name,
                lang,
                prompts["repeated_prompts"],
                prompts["new_prompts"],
                prompts["first_for_model"],
                *cells,
            ]
            lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--source", type=Path, default=plan.DEST)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    data = collect(a.source)
    if a.check:
        require(
            not a.out and digest(data) == digest(study.load(DEST)), "Mismatched results"
        )
        page = plan.DEST.parent / "memory.md"
        text = page.read_text(encoding="utf8")
        for render in (
            directions_table,
            table,
            layout_table,
            attribution_table,
            overlap_table,
        ):
            require(text.count(render(data)) == 1, "Mismatched table")
    elif a.out:
        study.save(a.out, data)
    print(digest(data))
    print(directions_table(data))
    print(table(data))
    print(layout_table(data))
    print(attribution_table(data))
    print(overlap_table(data))


if __name__ == "__main__":
    main()
