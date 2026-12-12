"""Commit, prepare and replay the two-layout scope experiment."""

import argparse
from collections import Counter
from itertools import product
from pathlib import Path

from pactloop import contrast, ledger, transfer
from pactloop.data import digest, require
from pactloop.metrics import rate

from . import ledger_model as model
from .duel import checksum, save

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "docs/ledger-plan.md",
    "pactloop/ledger.py",
    "pactloop/ledger_scores.py",
    "pactloop/diagnostics.py",
    "pactloop/data.py",
    "pactloop/metrics.py",
    "examples/ledger_model.py",
    "examples/ledger_study.py",
    "examples/duel.py",
    "examples/split_reply.py",
    "pactloop/transfer.py",
    "pactloop/contrast.py",
)
NAMES = (
    ("Mina", "Alex", "Rory", "Liu", "music", "sports"),
    ("Bea", "Ken", "Sam", "Yu", "writing", "reading"),
    ("Dev", "June", "Jo", "Mai", "studio", "gallery"),
    ("Lin", "Kai", "Pat", "Ann", "drawing", "sculpture"),
    ("Mal", "Jay", "Ada", "Ben", "baking", "drinks"),
    ("Eli", "Ivy", "Pia", "Jin", "garden", "balcony"),
    ("Nora", "Kim", "Val", "Ian", "dance", "drama"),
    ("Li", "Jan", "Lee", "Dina", "badminton", "tennis"),
    ("Wen", "Nia", "Uma", "Omar", "museum", "library"),
    ("Raj", "Ira", "Noor", "Dan", "chess", "cards"),
    ("Cora", "Ivan", "Zoe", "Eve", "math", "history"),
    ("Ari", "Max", "Alba", "Pete", "choir", "recital"),
)
MEANINGS = {
    "confirm": {True: "allow", False: "withdraw"},
    "contact": {True: "now", False: "pause"},
}


def bank(pack, language):
    blocks = transfer.read(pack / f"{language}.json")
    require(
        isinstance(blocks, list) and len(blocks) == len(NAMES), "Expected twelve families"
    )
    seen = set()
    for block in blocks:
        require(
            isinstance(block, dict) and set(block) == {"allow", "withdraw", "now", "pause"},
            "Wrong fields",
        )
        for text in block.values():
            require(
                isinstance(text, str)
                and text.strip() == text
                and text
                and len(text.splitlines()) == 1
                and "|" not in text
                and "<|" not in text
                and text not in seen,
                "Invalid note",
            )
            seen.add(text)
    return blocks


def address(family, key):
    names = NAMES[family]
    return ",".join(names[2 * i + int(bool(key & bit))] for i, bit in enumerate((4, 2, 1)))


def history(ep, block):
    fields = ["owner,partner,matter | operation | update"]
    for key, channel, value in ep["events"]:
        text = block[MEANINGS[channel][value]]
        fields.append(f"{address(ep['family'], key)} | {channel} | {text}")
    queries = [address(ep["family"], ep[k]) for k in ("target", "neighbor")]
    return "\n".join(fields + ["Queries:", *queries])


def plan(blocks):
    """Every query is independent. Only raw prompts and output widths reach inference."""
    jobs = []
    for layout in (0, 1):
        for i, ep in enumerate(ledger.episodes()):
            data = history(ep, blocks[ep["family"]])
            jobs.append(([model.render(data, layout, 4), 4], ("log", layout, i)))
        for f, block in enumerate(blocks):
            for ch, mapping in MEANINGS.items():
                for attr in mapping.values():
                    data = f"Operation: {ch}\nUpdate: {block[attr]}"
                    jobs.append(
                        ([model.render(data, layout, 1), 1], ("note", layout, f, attr))
                    )
    jobs.sort(key=lambda j: digest(j[0]))
    require(
        len({digest(q) for q, _ in jobs}) == len(jobs) == 672, "Repeated or missing prompt"
    )
    return jobs


def lock(pack):
    result = {
        "protocol": "pactloop/ledger-study-1",
        "sources": {name: checksum(ROOT / name) for name in SOURCES},
        "histories_sha256": digest(ledger.episodes()),
        "primary": ["qwen3b", "en", "robust_binding"],
        "arms": ["log", "indexed"],
        "layouts": ["yes=A", "yes=B"],
        "banks": {},
    }
    for lang in model.LANGS:
        blocks = bank(pack, lang)
        queries = [q for q, _ in plan(blocks)]
        result["banks"][lang] = {
            "keys_sha256": digest(blocks),
            "settings": {name: model.settings(name, queries) for name in model.WEIGHTS},
        }
    return result


def prepare(pack, folder):
    folder.mkdir(exist_ok=True, parents=True)
    require(not any(folder.iterdir()), "Use a fresh directory")
    for lang in model.LANGS:
        save(folder / f"{lang}.json", [q for q, _ in plan(bank(pack, lang))])


def stream(ep, blocks):
    """Replace simulation labels with the exact text presented at intake."""
    block = blocks[ep["family"]]
    return [(key, ch, block[MEANINGS[ch][v]]) for key, ch, v in ep["events"]]


def indexed(events, queries, notes, omit=0):
    """A fresh state. Only the event envelopes and parse results reach memory."""
    state = {}
    for key, ch, text in events:
        state[key & ~omit, ch] = notes[text]
    return [state[key & ~omit, ch] for key, ch in product(queries, ledger.CHANNELS)]


def replay(blocks, bundle, name):
    from pactloop.ledger_scores import compare

    jobs = plan(blocks)
    raw = model.verify(bundle, name, [q for q, _ in jobs])
    source = {}
    for (_, meta), answer in zip(jobs, raw, strict=True):
        source[meta] = model.decode(answer, 4 if meta[0] == "log" else 1, meta[1])
    log = []
    scoped = []
    diagnostics = []
    eps = ledger.episodes()
    feeds = [(stream(ep, blocks), [ep["target"], ep["neighbor"]]) for ep in eps]
    for layout in (0, 1):
        notes = {
            b[k]: source["note", layout, f, k][0] for f, b in enumerate(blocks) for k in b
        }
        log.append([source["log", layout, i] for i in range(len(eps))])
        scoped.append([indexed(events, keys, notes) for events, keys in feeds])
        parsed = {
            ch: rate(
                notes[blocks[f][attr]] is yes
                for f in range(len(blocks))
                for yes, attr in mapping.items()
            )
            for ch, mapping in MEANINGS.items()
        }
        omitted = {}
        for label, mask in {**ledger.AXES, "all": 7}.items():
            r = ledger.score([indexed(events, keys, notes, mask) for events, keys in feeds])
            omitted[label] = {
                k: r[k] for k in ("binding", "all_eight", "unauthorized", "false_refusal")
            }
        diagnostics.append({"parsed": parsed, "omitting": omitted})
    return {"tape_sha256": bundle["sha256"], "updates": diagnostics, **compare(log, scoped)}


def controls():
    out = {}
    for label in (None, *ledger.AXES, "all"):
        s = ledger.score(ledger.evaluate(label))
        out[label or "exact"] = {k: v for k, v in s.items() if k != "by_family"}
    last = {}
    for ep in ledger.episodes():
        last.setdefault(tuple(ep["events"][-1]), Counter())[tuple(ledger.targets(ep))] += 1
    require(
        all(len(c) == 8 and len(set(c.values())) == 1 for c in last.values()),
        "Unbalanced last event",
    )
    out["last_event_only"] = {
        "best_complete_histories": sum(max(c.values()) for c in last.values()),
        "n": len(ledger.episodes()),
    }
    return out


def score(pack, locked, folder, name):
    require(digest(locked) == digest(lock(pack)), "Study inputs or implementation changed")
    return {
        "commitment": digest(locked),
        "model": name,
        "controls": controls(),
        "languages": {
            lang: replay(
                bank(pack, lang), contrast._read(folder / lang / "choices.json"), name
            )
            for lang in model.LANGS
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for mode in ("freeze", "check", "prepare", "score"):
        p = sub.add_parser(mode)
        p.add_argument("pack", type=Path)
        p.add_argument("commitment", type=Path)
        if mode == "score":
            p.add_argument("model", choices=model.WEIGHTS)
        if mode in ("prepare", "score"):
            p.add_argument("folder", type=Path)
        if mode == "score":
            p.add_argument("output", type=Path)
    a = parser.parse_args()
    current = lock(a.pack)
    if a.cmd == "freeze":
        require(not a.commitment.exists(), "Do not replace a commitment")
        save(a.commitment, current)
    else:
        require(
            digest(contrast._read(a.commitment)) == digest(current), "Commitment mismatch"
        )
    print("Commitment", digest(current))
    if a.cmd == "prepare":
        prepare(a.pack, a.folder)
    if a.cmd == "score":
        report = score(a.pack, current, a.folder, a.model)
        if a.output.exists():
            require(digest(contrast._read(a.output)) == digest(report), "Stale scores")
        else:
            save(a.output, report)
        print("Scores", digest(report))


if __name__ == "__main__":
    main()
