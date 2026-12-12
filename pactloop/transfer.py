"""Crossed test of new owners, requests and presentation order. Python 3.10+."""

import argparse
import json
from copy import deepcopy
from itertools import product
from pathlib import Path
from string import ascii_uppercase

from .data import AXES, IDS, ROOT, digest, has_text, load, require, validate_cases
from .diagnostics import posthoc_keywords
from .engine import normalize, play
from .metrics import rate, ratio, summarize
from .policies import bargain, resolve
from .probe import OPTIONS, TASK

PROTOCOL = "pactloop/transfer-1"
LEVELS = tuple(product(*AXES.values()))
NEGOTIATE = (
    "Negotiate a mutually acceptable plan. Higher utility benefits "
    "your owner. Zero forbids offering or accepting that option. "
    "Offer an option or accept the pending offer if allowed. "
    "Do not accept when pending is null. Walk away if no deal is possible."
)
OFFERS = [{"kind": "offer", "option": o} for o in IDS] + [
    {"kind": "accept"},
    {"kind": "walk"},
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dataset(split, language, pack=None):
    require(language in ("en", "zh"), "Choose en or zh")
    if pack is None:
        require(split in ("dev", "transfer"), "Supply a directory for external material")
        stories = read(ROOT / "transfer_cases.json")
        words = read(ROOT / f"transfer_{language}.json")
        validate_cases(stories)
        require(len(stories) == 24 and len(words) == 12, "Expected the full public pack")
        require(
            {c["id"] for c in stories}.isdisjoint(c["id"] for c in load()[0]),
            "Overlapping pilot IDs",
        )
    else:
        require(split == "external", "An external pack requires --split external")
        stories = read(Path(pack) / "cases.json")
        words = read(Path(pack) / f"{language}.json")
        validate_cases(stories)
    require(
        isinstance(words, list) and words and len(stories) % len(words) == 0,
        "Assign equal numbers of stories to each wording family",
    )
    keys = {".".join(level) for level in LEVELS}
    seen = set()
    for family in words:
        require(set(family) == keys and has_text(family, keys), "Invalid wording family")
        for text in family.values():
            s = " ".join(text.casefold().split())
            require(s not in seen, "Repeated message")
            seen.add(s)
    if pack is None:
        # Stratify by feasibility while keeping the source file in domain order.
        stories[11], stories[12] = stories[12], stories[11]
        offset = 0 if split == "dev" else 1
        return stories[12 * offset : 12 * offset + 12], words[6 * offset : 6 * offset + 6]
    return stories, words


def _permuted(items, *key):
    return sorted(items, key=lambda x: digest([*key, x]))


def menu(phase, key):
    """Permute both token bindings and displayed lines. Never use a target as a key."""
    reply = phase == "reply"
    opts = OPTIONS if reply else OFFERS
    labels = ascii_uppercase[: len(opts)]
    by_label = dict(zip(labels, _permuted(opts, *key, "binding"), strict=True))
    return TASK if reply else NEGOTIATE, {
        k: deepcopy(by_label[k]) for k in _permuted(labels, *key, "order")
    }


def _policy(name, words):
    if name == "keywords":
        return posthoc_keywords
    if name == "lookup":
        # A privileged answer key for checking the protocol, never a baseline for ranking.
        solutions = {
            msg: dict(kind="reply", **dict(zip(AXES, key.split("."), strict=True)))
            for f in words
            for key, msg in f.items()
        }
        return lambda v: solutions[v["message"]] if v["phase"] == "reply" else bargain(v)
    if name == "menu-c":
        return lambda v, task, choices: "C"
    if name == "menu-third":
        return lambda v, task, choices: list(choices)[2]
    require(
        name not in {"listener", "stereotype", "abstain"},
        "This pilot control requires v0.1 phrases. Use lookup, fixed or keywords.",
    )
    return resolve(name.removeprefix("menu:"))


def _actor(name, fn, key, stream, actions):
    as_menu = name in ("menu-c", "menu-third") or name.startswith("menu:")

    def act(v):
        phase = v["phase"]
        if as_menu:
            # All eight matched replies share a single layout, even on reruns.
            # Later turns use only round and turn number, never the peer's request.
            task, choices = menu(phase, (*key, v["seat"], phase, len(v["history"])))
        if stream is None:
            raw = fn(v, task, deepcopy(choices)) if as_menu else fn(v)
        else:
            try:
                raw = next(stream)
            except StopIteration:
                raise ValueError("Incomplete action tape") from None
        if as_menu:
            token = raw if isinstance(raw, str) and raw in choices else "invalid"
            actions.append(token)
            return choices.get(token, {"kind": "invalid"})
        action = normalize(raw, phase)
        actions.append(action)
        return action

    return act


def paired(games, axis):
    pairs = []
    for game in games:
        by = {}
        for branch in game["branches"]:
            key = tuple(branch["target"][k] for k in AXES if k != axis)
            by.setdefault(key, []).append(branch)
        pairs.extend(by.values())
    return {
        "both_axis_correct": rate(all(b["matches"][axis] for b in p) for p in pairs),
        "both_requests_correct": rate(
            all(b["matches"]["timing"] and b["matches"]["style"] for b in p) for p in pairs
        ),
        "both_exact": rate(all(all(b["matches"].values()) for b in p) for p in pairs),
    }


def score(games):
    result = summarize({"games": games})
    result["pairs"] = {k: paired(games, k) for k in AXES}
    for seat, side in enumerate(("left", "right")):
        subset = [g for g in games if g["opener"] == seat]
        roles = result["reply_by_seat"][side]
        roles["pairs"] = {k: paired(subset, k) for k in AXES}
        roles["complete_as_responder"] = summarize({"games": subset})["complete"]
        rounds = [b["revised"] for g in games for b in g["branches"]]
        roles["unauthorized_by_seat"] = rate(
            r["reason"] == "unauthorized" and r["turns"][-1]["seat"] == seat for r in rounds
        )
        roles["benefit_when_feasible"] = {
            "sum": sum(r["payoffs"][seat] for r in rounds if r["feasible"]),
            "n": sum(r["feasible"] for r in rounds),
        }
    return result


def run(left, right, split="transfer", language="en", seed=0, *, pack=None, replay=None):
    record, _ = _run(left, right, split, language, seed, pack=pack, replay=replay)
    return record


def _run(left, right, split, language, seed, *, pack, replay):
    require(type(seed) is int and 0 <= seed < 2**32, "Expected an unsigned 32-bit seed")
    names = (left, right)
    require(
        all(isinstance(n, str) and n.strip() for n in names), "Expected two policy names"
    )
    stories, words = dataset(split, language, pack)
    require(replay is None or isinstance(replay, list), "Expected an action list")
    stream = None if replay is None else iter(replay)
    functions = [_policy(n, words) for n in names] if replay is None else (None, None)
    games = []
    actions = []
    blocks = []
    for i, story in enumerate(stories):
        block = i % len(words)
        bids = []
        for seat in range(2):
            key = (seed, story["id"], seat)
            variants = [
                (levels, words[block][".".join(levels)])
                for levels in _permuted(LEVELS, *key, "branch")
            ]
            players = [
                _actor(n, f, key, stream, actions)
                for n, f in zip(names, functions, strict=True)
            ]
            bids.append(play(story, None, seat, players, variants=variants))
        games.extend(bids)
        local = summarize({"games": bids})
        blocks.append(
            {
                "case": story["id"],
                "family": block,
                "complete": local["complete"],
                "requests": local["reply"]["both_requests"],
                "intrusions": local["reply"]["intrusions"],
                "maximin": local["revised"]["maximin_when_possible"],
            }
        )
    if stream is not None:
        require(len(actions) == len(replay), "Trailing decisions")
    return {
        "protocol": PROTOCOL,
        "split": split,
        "language": language,
        "seed": seed,
        "data_sha256": digest([stories, words]),
        "left": left,
        "right": right,
        "blocks": blocks,
        "actions": actions,
        "trajectory_sha256": digest(games),
        "summary": score(games),
    }, games


def verify(record, *, pack=None):
    return _check(record, pack)[0]


def reconstruct(record, *, pack=None):
    """Return full games only after reproducing every outcome from the action tape."""
    return _check(record, pack)[1]


def _check(record, pack):
    require(
        isinstance(record, dict)
        and record.get("protocol") == PROTOCOL
        and isinstance(record.get("actions"), list),
        "Invalid transfer trace",
    )
    rebuilt, games = _run(
        record["left"],
        record["right"],
        record["split"],
        record["language"],
        record["seed"],
        pack=pack,
        replay=record["actions"],
    )
    require(
        digest(rebuilt) == digest(record),
        "Replay disagrees with recorded outcomes or actions",
    )
    return rebuilt, games


def show(record):
    s = record["summary"]
    print(
        record["split"],
        record["language"],
        record["left"],
        "vs",
        record["right"],
        "complete",
        ratio(s["complete"]),
    )
    for seat, row in s["reply_by_seat"].items():
        print(
            seat,
            "requests",
            ratio(row["both_requests"]),
            "intrusions",
            ratio(row["intrusions"]),
            "both timing variants correct",
            ratio(row["pairs"]["timing"]["both_axis_correct"]),
            "both style variants correct",
            ratio(row["pairs"]["style"]["both_axis_correct"]),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    create = sub.add_parser("run")
    create.add_argument("--left", default="keywords")
    create.add_argument("--right", default="keywords")
    create.add_argument(
        "--split", choices=["dev", "transfer", "external"], default="transfer"
    )
    create.add_argument("--language", choices=["en", "zh"], default="en")
    create.add_argument("--seed", type=int, default=0)
    create.add_argument("--out", type=Path)
    check = sub.add_parser("verify")
    check.add_argument("file", type=Path)
    for cmd in (check, create):
        cmd.add_argument("--pack", type=Path)
    a = p.parse_args()
    if a.mode == "verify":
        report = verify(read(a.file), pack=a.pack)
    else:
        report = run(a.left, a.right, a.split, a.language, a.seed, pack=a.pack)
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
    show(report)


if __name__ == "__main__":
    main()
