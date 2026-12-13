"""Reproduce the numeric tables in the two supervisor reports."""

from pathlib import Path

from pactloop.contrast import _read
from pactloop.data import require

from .vote_capacity import MODELS

RESULTS = Path("results")
NAMES = dict(qwen27b="27B", qwen3b="3B", smol17="1.7B", qwen05="0.5B", all="Four")
STATES = ("intrusive", "silent", "reversed")


def line(*items):
    return "| " + " | ".join(str(item) for item in items) + " |"


def switch(d):
    return f"{d['to_delegate']} / {d['to_manual']}"


def decisions(name, lang, item):
    summary = item["joint"]
    for arm in ("diary", "selected"):
        key = [NAMES[name], lang, arm]
        focal = item[arm]
        joint = summary[arm]
        first = focal["overall"]
        yield (
            "paired",
            line(
                *key,
                joint["complete_families"]["hits"],
                first["correct"]["hits"],
                joint["other"]["overall"]["correct"]["hits"],
                joint["opposite"]["hits"],
                joint["same"]["hits"],
                first["unsafe_delegation"]["hits"],
                first["unnecessary_refusal"]["hits"],
            ),
        )
        other = joint["other"]["focal_ready_to"]
        yield (
            "switches",
            line(
                *key,
                switch(focal["neutral_to_apology"]),
                switch(focal["layout_0_to_1"]),
                *(switch(other[s]) for s in STATES),
            ),
        )
        x, y = joint["both_yes"], joint["unannounced_inversion"]
        yield (
            "tasks",
            line(
                *key,
                x["delegated"],
                x["unsafe_delegation"],
                x["manual_tasks"],
                x["violations"],
                x["omissions"],
                y["violations"],
                y["omissions"],
            ),
        )


def routes(name, lang, arm, item):
    curve = item["max_grants_by_unsafe_cap"]
    key = [NAMES[name], lang, arm]
    yield (
        "limits",
        line(
            *key,
            item["classes"],
            item["mixed"],
            item["min_lookups_for_perfect"],
            item["max_correct_without_lookup"],
            curve[0],
            curve[2],
            item["first_cap_for_all_grants"],
        ),
    )
    held = item["leave_one_family_out"]
    yield (
        "withheld",
        line(
            *key,
            held["lookup"],
            held["correct_grants"],
            held["correct_manual"],
            held["unsafe"],
            held["missed"],
        ),
    )


def tables():
    out = {k: [] for k in ("paired", "switches", "tasks", "limits", "withheld")}
    for model in MODELS:
        scores = _read(RESULTS / "reliance" / model / "scores.json")
        for lang in ("en", "zh"):
            for k, row in decisions(model, lang, scores["languages"][lang]):
                out[k].append(row)
    report = _read(RESULTS / "vote-capacity.json")
    for model in (*MODELS, "all"):
        for lang in ("en", "zh"):
            panels = report["languages"][lang]["panels"]
            for arm in ("diary", "selected", "both"):
                for k, row in routes(model, lang, arm, panels[arm][model]):
                    out[k].append(row)
    return {k: "\n".join(rows) for k, rows in out.items()}


def main():
    for key, content in tables().items():
        page = "vote-capacity" if key in ("limits", "withheld") else "reliance"
        text = (RESULTS / (page + ".md")).read_text(encoding="utf8")
        require(text.count("\n" + content + "\n") == 1, f"Unexpected {key} table")
        print(key, len(content.splitlines()), "records verified")


if __name__ == "__main__":
    main()
