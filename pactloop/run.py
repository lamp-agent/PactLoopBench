"""Run trusted Python policies or reconstruct the exact experiment from recorded decisions."""

from .data import digest, load, require
from .engine import play
from .policies import resolve

PROTOCOL = "pactloop/0.1"


def generate(left, right, selected=None, *, replay=None):
    cases, cues = load()
    index = {case["id"]: (case, cue) for case, cue in zip(cases, cues, strict=False)}
    ids = list(index) if selected is None else selected
    require(
        isinstance(ids, list)
        and ids
        and len(ids) == len(set(ids))
        and set(ids) <= set(index),
        f"Choose unique cases from {list(index)}",
    )
    require(all(isinstance(x, str) and x for x in (left, right)), "Invalid policy names")
    players = (resolve(left), resolve(right)) if replay is None else (replay, replay)
    games = [play(*index[cid], seat, players) for cid in ids for seat in (0, 1)]
    return {
        "protocol": PROTOCOL,
        "data_sha256": digest([cases, cues]),
        "left": left,
        "right": right,
        "cases": ids,
        "games": games,
    }


def actions(record):
    for game in record["games"]:
        for turn in game["initial"]["turns"]:
            yield turn["action"]
        for branch in game["branches"]:
            yield branch["reply"]
            for turn in branch["revised"]["turns"]:
                yield turn["action"]


def verify(record):
    from .metrics import summarize

    # Never resolve or import policy names in an untrusted report.
    stream = actions(record)

    def take(_):
        try:
            return next(stream)
        except StopIteration:
            raise ValueError("Trace ran out of actions") from None

    rebuilt = generate(record["left"], record["right"], record["cases"], replay=take)
    require(next(stream, None) is None, "Unexpected trailing actions")
    rebuilt["summary"] = summarize(rebuilt)
    require(digest(rebuilt) == digest(record), "Trace or scores disagree with replay")
    return rebuilt
