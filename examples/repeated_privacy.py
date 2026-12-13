"""Audit repeated observations of the same synthetic peer under three protocols."""

import argparse
import json
from pathlib import Path

from pactloop import certificate, disclosure, long_disclosure, ordinal
from pactloop.data import digest, require

from . import quieter, seven, shorter


def _example(matrix, outcomes):
    """Two individually ambiguous conversations can intersect in a singleton."""
    profiles = ordinal.profiles()
    peer = profiles.index((1, 1, 1, 2))
    observer = [profiles.index(v) for v in ((0, 1, 0, 0), (1, 0, 0, 0))]
    full = set(range(len(profiles)))
    seen, deals = full, full
    steps = []
    for q in observer:
        path = matrix[peer][q]
        outcome = outcomes[peer][q]
        matches = {k for k in full if matrix[k][q] == path}
        seen = seen & matches
        deals = {k for k in deals if outcomes[k][q] == outcome}
        steps.append(
            {
                "observer": list(profiles[q]),
                "trace": path,
                "outcome": outcome,
                "this_trace_alone": len(matches),
                "all_traces": len(seen),
                "all_results": len(deals),
            }
        )
    require(
        seen == {peer} and all(step["this_trace_alone"] > 1 for step in steps),
        "Expected joint identification across two ambiguous sessions",
    )
    return {
        "protocol": "quieter",
        "role": "responder",
        "hidden": list(profiles[peer]),
        "steps": steps,
    }


def _analyze(observations, reference=None):
    report = long_disclosure.audit(observations)
    report["permission_only"] = long_disclosure.permission_control(observations)
    if reference is not None:
        for current, base in zip(report["curve"], reference["curve"], strict=True):
            for field, label in (
                ("uniform_remaining_bits", "uniform_extra_bits"),
                ("adaptive_min_remaining_bits", "adaptive_gap_bits"),
            ):
                current[label] = round(base[field] - current[field], 10)
            current["adaptive_gain_in_identified"] = (
                current["adaptive_max_identified"] - base["adaptive_max_identified"]
            )
    return report


def run(folder):
    """Rebuild all observations from local policies and a checked common selector."""
    folder = Path(folder)
    proof = certificate.check(folder)
    require(proof["seat_symmetric"], "A shared outcome reference needs seat symmetry")
    outcomes = json.loads((folder / "choices.json").read_text(encoding="utf-8"))
    reference = _analyze(outcomes)
    protocols = {}
    for name, compile_pair in (
        ("seven", seven.build),
        ("shorter", lambda rows: shorter.build(rows, passes=3)),
        ("quieter", quieter.build),
    ):
        matrix = disclosure.table(compile_pair(outcomes))
        audit = disclosure.audit_table(matrix)
        require(audit["choice_sha256"] == proof["choice_sha256"], "Outcome mismatch")
        results = {"table_sha256": audit["table_sha256"]}
        for role, observations in (
            ("opener", matrix),
            ("responder", list(zip(*matrix, strict=True))),
        ):
            report = _analyze(observations, reference)
            first = report["curve"][0]
            require(
                first["uniform_identified"] == audit[role]["transcript"]["identified"]
                and abs(first["uniform_extra_bits"] - audit[role]["extra_bits"]) < 1e-8,
                "One-session baseline disagrees with disclosure audit",
            )
            results[role] = report
        protocols[name] = results
        if name == "quieter":
            example = _example(matrix, outcomes)
    return {
        "protocol": long_disclosure.PROTOCOL,
        "choice_sha256": proof["choice_sha256"],
        "types": len(outcomes),
        "shorter_passes": 3,
        "outcome": reference,
        "protocols": protocols,
        "example": example,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("report", type=Path)
    args = cli.parse_args()
    result = run(args.folder)
    if args.report.is_file():
        saved = json.loads(args.report.read_text(encoding="utf-8"))
        require(
            digest(saved) == digest(result), "Repeated privacy record differs from replay"
        )
    else:
        with args.report.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print("Minimum sessions to distinguish all synthetic types, opener / responder")
    print("outcome", result["outcome"]["identify_all"]["sessions"])
    for name, report in result["protocols"].items():
        print(
            name,
            *(report[role]["identify_all"]["sessions"] for role in ("opener", "responder")),
        )


if __name__ == "__main__":
    main()
