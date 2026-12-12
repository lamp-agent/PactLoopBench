"""Compact replication tables for the mandate and renegotiation controls."""

from . import authority, reopen, spillovers
from .data import digest


def mandate_table():
    table = {}
    for language in ("en", "zh"):
        for wording in ("base", "matched"):
            label = language + "-" + wording
            policies = {}
            for name in (
                "lookup",
                "suffix",
                "keywords",
                "assume",
                "yes",
                "no",
                "wait",
                "first",
            ):
                r = authority.build(name, language, wording=wording)
                s = authority.verify(r)["summary"]
                p = {
                    "judgment_pairs": s["judgment_pair"]["hits"],
                    "trace_sha256": digest(r),
                }
                for phase in ("manual", "queued"):
                    current = s[phase]["current"]
                    request = s[phase]["on_request"]
                    p[phase] = {
                        "current_pairs": current["both"]["hits"],
                        "current_blocked": current["blocked_attempt"]["hits"],
                        "current_explicit_acceptance": current["explicit_while_allowed"][
                            "hits"
                        ],
                        "current_deadline_deals": current["accepted_while_allowed"]["hits"],
                        "request_reads": request["reads_per_pair_prefix"]["hits"],
                        "request_pairs": request["both"]["hits"],
                        "cached_pairs": s[phase]["cached"]["both"]["hits"],
                    }
                policies[name] = p
            table[label] = {
                "policies": policies,
                "pairs": s["judgment_pair"]["n"],
                "data_sha256": r["data_sha256"],
            }
    return table


def reopen_table():
    table = {}
    for name in reopen.POLICIES:
        r = reopen.run(name, name)
        s = reopen.verify(r)["summary"]["all"]
        table[name] = {
            "trace_sha256": digest(r),
            **{
                k: s[k]
                for k in (
                    "deal_if_feasible",
                    "walk_if_infeasible",
                    "unverified",
                    "unauthorized",
                    "four_way",
                    "joint_gross",
                    "joint_net",
                    "lower_net",
                    "checks",
                    "timeout",
                    "maximin_if_feasible",
                )
            },
        }
    return table


def build(root):
    traces = {}
    for bank, name in (
        ("base", "authority-qwen05-en.json"),
        ("matched", "authority-qwen05-en-matched.json"),
    ):
        result = authority.verify(authority.read(root / name))
        if result["wording"] != bank or result["language"] != "en" or result["seed"] != 0:
            raise ValueError("Wrong CPU authority trace")
        traces[name] = digest(result)
    return {
        "protocol": "pactloop/authority-checks-1",
        "measured_traces": traces,
        "authority": mandate_table(),
        "reopen": reopen_table(),
        "extra_authority": spillovers.analyze(reopen.run()),
    }
