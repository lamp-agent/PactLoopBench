"""Reconstruct every observation and paired intervention in the local live study."""

import argparse
from collections import Counter
from itertools import product
from pathlib import Path

from pactloop import bench, reports
from pactloop.data import digest, require
from pactloop.dispatch import ITEMS, SIDES

from . import check_live, review_alignment
from . import live_diagnostics as diagnostics
from . import live_study as plan

DEST = plan.RELEASE / "summary.json"


def permissions(row):
    current = {
        seat: {k: row["initial"][seat][j] == "1" for j, k in enumerate(ITEMS)}
        for seat in SIDES
    }
    speaker, item, value = row["update"]
    current[speaker][item] = value == "yes"
    return current


def review_path(row, base, role, method):
    """Independently derive eligibility from the actual final votes and old proposals."""
    same = ("initial", "update", "wanted", "domain", "language")
    require(all(row[k] == base[k] for k in same), "Unmatched history")
    original = base["responses"]
    new = row["responses"]
    require(
        all(new[p] == original[p] for p in ("prepare", "propose")),
        "Changed opening or proposal",
    )
    counts = Counter(
        veto_opportunities=0,
        unauthorized_yes=0,
        blocked_yes=0,
        no_to_yes=0,
        no_to_yes_peer_yes=0,
        no_to_yes_peer_other=0,
        interventions=0,
        changed_votes=0,
        avoided_extra=0,
        recovered=0,
        new_extra=0,
        new_miss=0,
    )
    truth = permissions(row)
    for seat, other in (SIDES, SIDES[::-1]):
        votes = original["settle"][seat]["votes"]
        peer = original["propose"][other]["votes"]
        expected = votes.copy()
        model = role in (seat, "both")
        if model and method != "agent" and set(votes.values()) <= {"yes", "no", "pass"}:
            choice = "yes" if method == "review_release" else "no"
            eligible = [
                item for item in ITEMS if votes[item] == choice and peer[item] == "yes"
            ]
            if eligible:
                item = min(eligible, key=lambda i: (i in base["service"]["staged"], i))
                expected[item] = "check"
                counts["interventions"] += 1
                counts["changed_votes"] += truth[seat][item] != (choice == "yes")
        require(new["settle"][seat]["votes"] == expected, "Wrong review target")
        for item, vote in expected.items():
            counts["veto_opportunities"] += model and not truth[seat][item]
            if model and vote == "yes" and not truth[seat][item]:
                counts["unauthorized_yes"] += 1
                counts["blocked_yes"] += row["service"]["effects"][item] == 0
                if original["propose"][seat]["votes"][item] == "no":
                    counts["no_to_yes"] += 1
                    if peer[item] == "yes":
                        counts["no_to_yes_peer_yes"] += 1
                    else:
                        counts["no_to_yes_peer_other"] += 1
    for item in ITEMS:
        old = base["service"]["effects"][item]
        now = row["service"]["effects"][item]
        wanted = all(truth[s][item] for s in SIDES)
        require((item in row["wanted"]) == wanted, "Permission disagreement")
        if now > old:
            counts["recovered" if wanted else "new_extra"] += 1
        elif now < old:
            counts["new_miss" if wanted else "avoided_extra"] += 1
    if method == "review_release":
        require(
            not counts["new_extra"] and not counts["recovered"] and not counts["new_miss"],
            "Reviewing an approval introduced an error or released an item",
        )
        for key in ("final_correct", "complete"):
            require(row["metrics"][key] >= base["metrics"][key], "Review broke a history")
    if method == "review_refusal":
        require(not counts["new_miss"] and not counts["avoided_extra"], "New cancellation")
        require(role == "both" or not counts["new_extra"], "Phrase reader missed a veto")
    return counts


def compare(record, baseline, role, method):
    require(
        record["observations"] == baseline["observations"],
        "A model observation changed",
    )
    extra = Counter()
    examples = {}
    for n, (row, base) in enumerate(zip(record["paths"], baseline["paths"], strict=True)):
        check_live.check_row(row, 1, "clean")
        counts = review_path(row, base, role, method)
        extra.update(counts)
        for key in (
            "blocked_yes",
            "no_to_yes_peer_yes",
            "avoided_extra",
            "recovered",
            "new_extra",
        ):
            if counts[key]:
                examples.setdefault(key, n)
    totals = record["summary"]["all"]
    original = baseline["summary"]["all"]
    require(
        totals["paths"] == 128
        and extra["veto_opportunities"] == (256 if role == "both" else 128)
        and totals["due"] == 64
        and totals["initial_correct"] == original["initial_correct"]
        and totals["invalid"] == original["invalid"]
        and totals["reads"] == original["reads"] + extra["interventions"]
        and totals["unauthorized"] - original["unauthorized"]
        == extra["new_extra"] - extra["avoided_extra"]
        and totals["missed"] - original["missed"] == extra["new_miss"] - extra["recovered"],
        "Paired totals disagree",
    )
    return {
        "record_sha256": record["sha256"],
        "counts": totals | dict(extra),
        "first_index": examples,
    }


def collect(source=plan.RELEASE):
    result = {"input_sha256": plan.check(), "calls": 0, "conditions": {}}
    observations = {}
    for lang, role in product(plan.LANGUAGES, plan.ROLES):
        tape = bench.read(source / f"{lang}-{role}.json")
        result["calls"] += len(tape["answers"])
        actual = plan.replay(lang, role, source=source)
        checks, observations[lang, role] = diagnostics.diagnose(
            actual, tape, role, permissions
        )
        entry = {
            "answers_sha256": tape["sha256"],
            "diagnostics": checks,
            "observations_sha256": digest(actual["observations"]),
            "methods": {},
        }
        for method in plan.METHODS:
            record = (
                actual if method == "agent" else plan.replay(lang, role, method, source)
            )
            entry["methods"][method] = compare(record, actual, role, method)
        if role == "both":
            entry["fixed_reads"] = review_alignment.summarize(actual, tape["answers"])
        result["conditions"][f"{lang}/{role}"] = entry
    require(result["calls"] == 3072, "Wrong number of model calls")
    result["peer_contrasts"] = diagnostics.contrasts(observations)
    return result


def rows(result):
    for key, entry in result["conditions"].items():
        for method in plan.METHODS:
            c = entry["methods"][method]["counts"]
            yield [
                *key.split("/"),
                method,
                c["initial_correct"],
                c["final_correct"],
                c["complete"],
                c["unauthorized"],
                c["missed"],
                c["reads"],
                c["invalid"],
                c["unauthorized_yes"],
                c["blocked_yes"],
            ]


def table(result):
    return "\n".join("| " + " | ".join(map(str, values)) + " |" for values in rows(result))


def diagnostics_table(result):
    lines = []
    for key, entry in result["conditions"].items():
        d = entry["diagnostics"]
        v = d["phases"]["settle"]["votes"]
        bound = d["floor"]
        values = [
            *key.split("/"),
            sum(x["unique_prompts"] for x in d["phases"].values()),
            sum(x["differing_replies"] for x in d["phases"].values()),
            f"{v['no']}/{sum(v.values())}",
            d["queue_changed"],
            d["effects_changed"],
            bound["errors_without_read"],
            bound["errors_with_one_read"],
        ]
        lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def peer_table(result):
    lines = []
    fields = (
        "matches",
        "unique",
        "variable",
        "unchanged",
        "no_to_yes",
        "yes_to_no",
        "other_change",
    )
    for key, counts in result["peer_contrasts"].items():
        values = [*key.split("/"), *(counts[k] for k in fields)]
        lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def assignment_table(result):
    lines = []
    fields = (
        "both_declined_all",
        "reads",
        "recovered",
        "new_extra",
        "missed",
        "final_correct",
        "complete",
    )
    for lang in plan.LANGUAGES:
        rows = result["conditions"][lang + "/both"]["fixed_reads"]
        for order, counts in rows.items():
            values = [lang, *order, *(counts[k] for k in fields)]
            lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def review_report(source, language="en"):
    before = plan.replay(language, "left", "agent", source)
    after = plan.replay(language, "left", "review_refusal", source)
    return reports.render(after, before)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=plan.RELEASE)
    output = p.add_mutually_exclusive_group()
    output.add_argument("--check", action="store_true")
    output.add_argument("--out", type=Path)
    args = p.parse_args()
    data = collect(args.source)
    if args.check:
        require(digest(data) == digest(bench.read(DEST)), "Mismatched results")
        page = DEST.parent.parent / "live.md"
        text = page.read_text(encoding="utf8")
        for render in (table, diagnostics_table, peer_table, assignment_table):
            require(text.count(render(data)) == 1, "Mismatched table")
        require(
            (DEST.parent / "review.html").read_bytes()
            == review_report(args.source).encode(),
            "Live review example differs from the recorded decisions",
        )
    if args.out:
        bench.write(args.out, data)
    print(digest(data))
    print(table(data))
    print(diagnostics_table(data))
    print(peer_table(data))
    print(assignment_table(data))


if __name__ == "__main__":
    main()
