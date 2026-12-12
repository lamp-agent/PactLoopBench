"""Check all development GPU records offline, including a blind acceptance control."""

import argparse
from pathlib import Path

from pactloop import authority, contrast, partners, rotation
from pactloop.data import digest, require

from . import compare_interfaces, rotation_model


def acceptance_control(record):
    """How many histories and outcomes would change under unconditional acceptance?"""
    items = {s["id"]: s for s in authority.stories()}
    selected = [items[i] for i in record["cases"]]
    actions = dict(record["decisions"])
    original = list(rotation._games(selected, lambda v: actions[digest(v)]))
    require(digest(original) == record["games_sha256"], "Mismatch in regenerated games")
    baseline = list(rotation._games(selected, lambda v: "accept"))
    pairs = list(zip(original, baseline, strict=True))
    return {
        "games": len(pairs),
        "different_actions": sum(a["tape"] != b["tape"] for a, b in pairs),
        "different_outcomes": sum(
            any(a[k] != b[k] for k in a if k != "tape") for a, b in pairs
        ),
    }


def build(root):
    reports = {}
    for name in ("qwen05", "qwen3b", "smol17"):
        folder = root / "interfaces" / name
        a, b = [contrast._read(folder / f"{key}.json") for key in ("letter", "action")]
        d = compare_interfaces.compare(a, b)
        require(
            digest(d) == digest(contrast._read(folder / "contrast.json")),
            "Stale action format results",
        )
        bundle = contrast._read(root / "rotation" / f"{name}.json")
        record = rotation_model.verify(bundle)
        sha = d["config"]["weights_sha256"]
        require(sha == bundle["config"]["weights_sha256"], "Model mismatch")
        reports[name] = {
            "weight": sha,
            "interface_decisions": len(a["raw"]) + len(b["raw"]),
            "format_digest": digest(d),
            "rotation_decisions": len(record["decisions"]),
            "rotation_digest": digest(bundle),
            "accept_control": acceptance_control(record),
        }
    comparisons = {}
    for lang in ("en", "zh"):
        table = partners.build(root, lang)
        require(
            table["weights"] == {k: v["weight"] for k, v in reports.items()},
            "Model identity differs across experiments",
        )
        require(
            digest(table) == digest(contrast._read(root / f"partners-{lang}.json")),
            "Stale partner comparisons",
        )
        comparisons[lang] = {
            "digest": digest(table),
            "decisions": sum(
                table["outcomes"][a][b]["decisions_in_match"]
                for a, b in partners.PAIRS.values()
            ),
        }
    return {"models": reports, "round_robin": comparisons}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("results", type=Path, nargs="?", default=Path("results"))
    a = cli.parse_args()
    report = build(a.results)
    for model, values in report["models"].items():
        print(model, "verified", values)
    for lang, values in report["round_robin"].items():
        print(lang, "verified", values)
    print("Verified all three experiments", digest(report))


if __name__ == "__main__":
    main()
