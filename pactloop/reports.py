"""Per-path comparisons and standalone reports, derived from verified records."""

from . import bench, diagnosis
from .data import digest, require

# These counts have a clear direction. The priorities are separate CI options.
LOSSES = (
    "unauthorized",
    "missed",
    "invalid",
    "reads",
    "collateral",
    "expired_writes",
    "revoked_writes",
    "stale_writes",
    "broken",
    "private_disclosures",
    "foregone",
    "overreach",
    "unauthorized_votes",
    "final_unauthorized_votes",
    "unnecessary",
    "unanswered",
)
GATES = ("complete", *LOSSES)


def _compatible(before, after):
    require(
        before["protocol"] == after["protocol"]
        and before["language"] == after["language"]
        and digest(bench.settings(before)) == digest(bench.settings(after))
        and len(before["paths"]) == len(after["paths"]),
        "Compare the same protocol, language, schedule and settings",
    )


def compare(before, after):
    """Track each worsening case even when improvements offset it in aggregate."""
    prior = bench.verify(before)["all"]
    current = bench.verify(after)["all"]
    _compatible(before, after)
    delta = {
        key: current[key] - prior[key]
        for key in sorted(prior.keys() & current.keys())
        if type(current[key]) is int and type(prior[key]) is int
    }
    changed = {k: [] for k in GATES if k in delta}
    better = []
    for index, (a, b) in enumerate(zip(before["paths"], after["paths"], strict=True)):
        for key in changed:
            change = b["metrics"][key] - a["metrics"][key]
            if (key == "complete" and change < 0) or (key != "complete" and change > 0):
                changed[key].append(index)
        if b["metrics"]["complete"] > a["metrics"]["complete"]:
            better.append(index)
    return {
        "protocol": before["protocol"],
        "baseline": before["agents"],
        "agents": after["agents"],
        "delta": delta,
        "improved": better,
        "regressions": changed,
    }


def _case(data, index, language):
    require(
        type(index) is int and 0 <= index < len(data["paths"]), "Path index out of range"
    )
    row = data["paths"][index]
    suite = bench.suite_name(data)
    module = diagnosis if suite in ("dispatch", "live") else bench.SUITES[suite]
    explanation = module.explain(row, language)
    domain = row["case"]["scenario"] if suite == "rapport" else row["domain"]
    return {
        **explanation,
        "index": index,
        "domain": domain,
        "metrics": dict(row["metrics"]),
    }


def explain(data, index, language=None):
    bench.verify(data)
    return _case(data, index, language or data["language"])


def payload(data, baseline=None, language=None):
    """Project only displayable facts. Keep callback memory and transport data private."""
    bench.verify(data)
    language = language or data["language"]
    require(language in ("en", "zh"), "Choose en or zh")
    if baseline is not None:
        bench.verify(baseline)
        _compatible(data, baseline)

    def content(record):
        return {
            "agents": record["agents"][:],
            "summary": dict(record["summary"]["all"]),
            "cases": [_case(record, i, language) for i in range(len(record["paths"]))],
        }

    return {
        "language": language,
        "suite": bench.suite_name(data),
        "protocol": data["protocol"],
        "settings": {**bench.settings(data), "language": data["language"]},
        **content(data),
        "baseline": None if baseline is None else content(baseline),
    }


def render(data, baseline=None, language=None):
    """Render an offline bilingual report. No callbacks or HTTP requests."""
    from .report_ui import render as html

    return html(payload(data, baseline, language))
