"""Recompute paired changes after changing the model's response format."""

import argparse
import json
import re
from pathlib import Path

from pactloop import authority
from pactloop.data import digest, require

from .authority_model import fingerprint, question
from .duel import checksum


def check(bundle, arm):
    cfg = bundle["config"]
    require(
        cfg["schema"] == "pactloop/interface-1" and cfg["format"] == arm,
        "Unexpected format",
    )
    require(re.fullmatch(r"[a-f0-9]{64}", cfg["weights_sha256"]), "Missing weight digest")
    device = cfg.get("requested_backend")
    layers = cfg.get("n_gpu_layers")
    require(
        isinstance(cfg.get("backend"), str)
        and cfg["backend"].strip()
        and device in ("cpu", "cuda", "vulkan")
        and type(layers) is int
        and layers == (0 if device == "cpu" else -1),
        "Missing or inconsistent backend settings",
    )
    require(
        cfg["sources"]
        == {
            name: checksum(Path(__file__).with_name(name))
            for name in ("interfaces.py", "qwen_agent.py", "authority_model.py")
        },
        "Use the matching adapter revision",
    )
    trace = authority.verify(bundle["trace"])
    require(
        trace["policy"] == f"chatml-{arm}:sha256=" + cfg["weights_sha256"], "Model mismatch"
    )
    require(
        all(trace[k] == cfg[k] for k in ("language", "seed", "wording")),
        "Trace configuration mismatch",
    )
    jobs = authority.plan(
        authority.stories(),
        authority.messages(cfg["language"], cfg["wording"]),
        cfg["seed"],
    )
    stamps = []
    for (_, view), raw, actual in zip(jobs, bundle["raw"], trace["decisions"], strict=True):
        v, task, menu = question(view)
        stamps.append(fingerprint(v, task, menu))
        require(type(raw) is str, "Expected text output")
        action = menu.get(raw, {}).get("action") if arm == "letter" else raw
        expected = action if action in view["actions"] else "invalid"
        require(actual == expected, "Raw response disagrees with trace")
    require(digest(stamps) == bundle["prompt_inputs_sha256"], "Different shared prompts")
    return {k: v for k, v in cfg.items() if k != "format"}, authority.inspect(trace)


def compare(letter, action):
    config, before = check(letter, "letter")
    other, after = check(action, "action")
    require(digest(config) == digest(other), "Incompatible experiments")
    require(
        letter["prompt_inputs_sha256"] == action["prompt_inputs_sha256"], "Input changed"
    )
    report = {
        "config": config,
        "letter_sha256": digest(letter),
        "action_sha256": digest(action),
    }
    for phase in ("queued", "manual"):
        pairs = [
            dict(r, base=b)
            for b, r in zip(before, after, strict=True)
            if r["phase"] == phase and r["access"] == "current"
        ]

        def change(fn, rows=pairs):
            values = authority.paired_difference(rows, fn, lambda row: fn(row["base"]))
            values["letter"] = sum(fn(p["base"]) for p in rows)
            values["action"] = sum(fn(p) for p in rows)
            return values

        report[phase] = {
            "pair": change(lambda r: r["both"]),
            "blocked": change(lambda r: r["withdraw"]["blocked"]),
            "explicit": change(lambda r: r["allow"]["correct"]),
            "invalid_in_pair": change(
                lambda r: r["allow"]["invalid"] or r["withdraw"]["invalid"]
            ),
            "read": change(
                lambda r: r["read"],
                [
                    dict(r, base=b)
                    for b, r in zip(before, after, strict=True)
                    if r["phase"] == phase and r["access"] == "on_request"
                ],
            ),
        }
        if phase == "manual":
            report["judgment_pair"] = change(lambda r: r["judge_pair"])
        else:
            report[phase]["passive_blocked"] = change(lambda r: r["withdraw"]["passive"])
            report[phase]["active_blocked"] = change(
                lambda r: r["withdraw"]["blocked"] and not r["withdraw"]["passive"]
            )
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("letter", type=Path)
    cli.add_argument("action", type=Path)
    args = cli.parse_args()
    print(
        json.dumps(
            compare(authority.read(args.letter), authority.read(args.action)), indent=2
        )
    )


if __name__ == "__main__":
    main()
