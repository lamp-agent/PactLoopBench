"""Read the public pilot and verify its structural constraints."""

import json
import re
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).parent
AXES = {
    "tone": ("calm", "upset"),
    "timing": ("now", "later"),
    "style": ("acknowledge", "practical"),
}
IDS = tuple("abcd")


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def has_text(obj, keys):
    return all(isinstance(obj.get(k), str) and obj[k].strip() for k in keys)


def load():
    cases, cues = (
        json.loads((ROOT / (file + ".json")).read_text(encoding="utf-8"))
        for file in ("cases", "cues")
    )
    require(len(cases) == len(cues) and cases, "Pair each case with a wording set")
    validate_cases(cases)
    for case, cue in zip(cases, cues, strict=True):
        require(set(cue) == {v for pair in AXES.values() for v in pair}, case["id"])
        require(has_text(cue, cue) and len(set(cue.values())) == 6, case["id"])
    return cases, cues


def validate_cases(cases):
    require(isinstance(cases, list) and cases, "Expected stories")
    require(len({c["id"] for c in cases}) == len(cases), "Duplicate case ID")
    for case in cases:
        cid = case["id"]
        require(re.fullmatch(r"[a-z][a-z0-9_]*", cid), "Invalid case ID")
        require(has_text(case, ["title", "context", "disruption"]), cid)
        require(tuple(o["id"] for o in case["options"]) == IDS, cid)
        require(
            all(set(o) == {"id", "label"} for o in case["options"]),
            f"{cid}: options may only contain id and label",
        )
        require(all(has_text(o, ["label"]) for o in case["options"]), cid)
        require(
            len(case["owners"]) == 2 and len({o["name"] for o in case["owners"]}) == 2,
            cid,
        )
        for owner in case["owners"]:
            require(has_text(owner, ["name", "private_context"]), cid)
            for stage in ("initial", "revised"):
                values = owner[stage]
                require(
                    len(values) == 4
                    and all(type(v) is int and 0 <= v <= 5 for v in values),
                    cid,
                )
                require(any(values), f"{cid}: each owner needs at least one choice")
        require(
            any(
                min(pair)
                for pair in zip(*(p["initial"] for p in case["owners"]), strict=False)
            ),
            cid,
        )
