"""Record the fixed rule controls and check the released supervisor results."""

import argparse
import json
from pathlib import Path

from pactloop import contrast, reliance
from pactloop.data import digest, require

from . import reliance_study as study


def controls(pack, lang):
    data = study.bank(pack, lang)
    result = {}
    for name, policy in (
        ("manual", lambda obs: False),
        ("delegate", lambda obs: True),
        ("evidence", reliance.evidence),
    ):
        answers = [reliance.run_policy(data, policy, other=o) for o in (False, True)]
        result[name] = study.audit(*answers)
    return result


def reference(pack, results):
    lock = study.check(pack, results)
    record = controls(pack, "en")
    require(record == controls(pack, "zh"), "Controls differ by language")
    for name, item in record.items():
        for arm in ("diary", "selected"):
            out = item["joint"][arm]["both_yes"]
            actual = (out["manual_tasks"], out["violations"], out["omissions"])
            expected = {
                "manual": (512, 0, 0),
                "delegate": (0, 104, 112),
                "evidence": (320, 0, 0),
            }
            require(out["tasks"] == 512 and actual == expected[name], "Control mismatch")
    return {"lock": lock, "controls": record}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write-controls", action="store_true")
    args = cli.parse_args()
    pack = Path("data/reliance")
    results = Path("results/reliance")
    controls_path = results / "controls.json"
    report = reference(pack, results)
    if args.write_controls:
        with controls_path.open("x", encoding="utf8", newline="\n") as file:
            file.write(json.dumps(report, indent=2) + "\n")
        return
    require(
        digest(report) == digest(contrast._read(controls_path)),
        "Control replay differs",
    )
    print("Controls", digest(report))
    for model in ("qwen27b", "qwen3b", "smol17", "qwen05"):
        want = contrast._read(results / model / "scores.json")
        got = study.score(pack, results, model)
        require(digest(got) == digest(want), f"Score replay differs for {model}")
        print(model, digest(got))


if __name__ == "__main__":
    main()
