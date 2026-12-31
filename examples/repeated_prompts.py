"""Match the two earlier public dispatch studies to a fresh memory run.

All counts are per language. "First" refers only to the two named studies.
Matching includes the rendered ChatML prompt, A/B assignment and task key.
Exact repeats measure consistency under the same wording.
"""

from pathlib import Path

from pactloop.data import require

from . import memory_replication as plan
from . import pact_inputs as original
from . import pact_variants as rewritten


def _history(name, lang):
    old = {}
    groups = {}
    available = name in original.MODELS
    for label, jobs, folder in (
        ("original", original.plan(lang), original.RESULTS),
        ("rewritten", rewritten.plan(lang), rewritten.FOLDER),
    ):
        queries = [q for q, _ in jobs]
        if available:
            # A missing or altered tape for a previously evaluated model is an error.
            tape = plan.study.load(folder / name / lang / "choices.json")
            letters = plan.model.verify(tape, name, queries)
            prior_sha256 = tape["sha256"]
        else:
            letters = [None] * len(jobs)
            prior_sha256 = None
        groups[label] = {
            "repeated": 0,
            "paired": 0,
            "agree": 0 if available else None,
            "disagree": 0 if available else None,
            "invalid": 0 if available else None,
            "prior_sha256": prior_sha256,
        }
        visible = plan.model.prompts(name, queries)
        for (text, _), (_, key), letter in zip(visible, jobs, letters, strict=True):
            require(text not in old, "Ambiguous earlier prompt")
            task = ("original", *key) if label == "original" else key
            old[text] = label, task, letter
    return old, groups


def _language(name, lang, data, source):
    prior, groups = _history(name, lang)
    entries = plan.mapping(data, lang)
    queries = [[text, 1] for _, _, text in entries]
    tape = plan.study.load(source / name / lang / "choices.json")
    letters = plan.model.verify(tape, name, queries)
    visible = plan.model.prompts(name, queries)
    require(len({x[0] for x in visible}) == len(entries), "Repeated prompt within run")
    for (qid, label, _), (text, _), letter in zip(entries, visible, letters, strict=True):
        (writer, language, domain), seed, layout, seat, events, item = data[label][2][qid]
        require(language == lang and seed == 42, "Unmatched language or seed")
        require(type(layout) is int and layout in (0, 1), "Invalid answer order")
        if text not in prior:
            require(label == "rewritten" and len(events) == 2, "Missing prior prompt")
            continue
        previous_label, earlier_task, earlier_letter = prior[text]
        require(
            label == previous_label
            and (writer, domain, seat, layout, events, item) == earlier_task,
            "Same prompt assigned to a different task or answer order",
        )
        row = groups[label]
        row["repeated"] += 1
        if earlier_letter is not None:
            row["paired"] += 1
            if letter not in ("A", "B") or earlier_letter not in ("A", "B"):
                row["invalid"] += 1
            else:
                row["agree" if letter == earlier_letter else "disagree"] += 1

    require(all(g["repeated"] == 144 for g in groups.values()), "Unexpected overlap")
    repeated = sum(g["repeated"] for g in groups.values())
    paired = sum(g["paired"] for g in groups.values())
    return {
        "questions": len(entries),
        "repeated_prompts": repeated,
        "new_prompts": len(entries) - repeated,
        "first_for_model": len(entries) - paired,
        "no_history": repeated - paired,
        **groups,
    }


def compare(name, data, source):
    """Return separate English and Chinese overlap counts for one checkpoint.

    For each old corpus, paired includes invalid responses. Only valid A/B pairs
    contribute to agreement and disagreement. These fields are null for a
    checkpoint absent from both earlier studies. No previous answer is imputed.
    """
    require(name in plan.WEIGHTS, "Unknown memory checkpoint")
    plan.check(data)
    rewritten.check()  # Also checks the original protocol and earlier answer order.
    return {lang: _language(name, lang, data, Path(source)) for lang in plan.model.LANGS}
