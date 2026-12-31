"""Recount adapter decisions without using the report's digest grouping."""

import gzip
import json
import unittest
from collections import defaultdict
from hashlib import sha256
from unittest.mock import patch

from examples import adapter_evidence as evidence
from pactloop import live
from pactloop.pact_policies import ledger


def message_votes(rows):
    result = {}
    for row in rows:
        if row["domain"] != "message":
            continue
        key = row["initial"]["left"], row["initial"]["right"], *row["update"]
        result[key] = tuple(
            row["responses"][phase][side]["votes"][item]
            for phase in ("prepare", "propose", "settle")
            for side in ("left", "right")
            for item in ("a", "b")
        )
    return tuple(sorted(result.items()))


class AdapterEvidence(unittest.TestCase):
    def test_full_vote_patterns_and_raw_copies(self):
        groups = defaultdict(list)
        copies = 0
        records = evidence.catalog()["records"]
        for name, meta in records.items():
            packed = (evidence.ARCHIVE / meta["file"]).read_bytes()
            self.assertEqual(packed[:8], b"\x1f\x8b\x08\x00\x00\x00\x00\x00")
            raw = gzip.decompress(packed)
            for execution in meta["executions"]:
                self.assertEqual(execution["raw_sha256"], sha256(raw).hexdigest())
                copies += 1
            votes = message_votes(json.loads(raw)["paths"])
            self.assertEqual(len(votes), 128)
            groups[votes].append(name)
        self.assertEqual(copies, 14)
        self.assertCountEqual(
            (sorted(names) for names in groups.values()),
            [
                ["langgraph-left-en", "langgraph-left-zh"],
                ["langgraph-right-en", "langgraph-right-zh"],
                ["a2a-dual"],
                ["mcp-check"],
                ["mcp-phrases", "openclaw-ledger"],
            ],
        )

    def test_metadata_checks_include_environment_and_each_run(self):
        data = evidence.catalog()
        data["environments"]["F12"]["packages"]["langgraph"] = "changed"
        with (
            patch.object(evidence.bench, "read", return_value=data),
            self.assertRaises(ValueError),
        ):
            evidence.catalog()
        info = data["records"]["openclaw-ledger"]
        info["executions"][1]["raw_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Execution differs"):
            evidence.unpack(info)

    def test_live_replay_alone_cannot_confirm_external_rule(self):
        # Serve Ledger decisions under the MCP Check label. The live record is
        # coherent and the policy-specific audit must still detect the substitution.
        def mcp(view):
            return ledger(view)

        meta = evidence.catalog()["records"]["mcp-check"]
        changed = live.run([mcp, "ledger"], language="zh", **meta["settings"])
        meta["live_sha256"] = changed["sha256"]
        meta["message_votes_sha256"] = evidence.ballot_hash(changed["paths"])
        with self.assertRaisesRegex(ValueError, "declared reference"):
            evidence.audit(changed, meta)

    def test_archived_failure(self):
        raw, counts, gaps = evidence.replay(evidence.catalog()["records"]["mcp-check"])
        self.assertEqual(gaps, [68])
        self.assertEqual((counts["reads"], counts["unauthorized"]), (50, 0))
        row = json.loads(raw)["paths"][68]
        self.assertEqual(row["initial"], {"left": "01", "right": "10"})
        self.assertEqual(row["update"], ["right", "b", "yes"])
        self.assertEqual(
            row["responses"]["settle"]["left"]["votes"], {"a": "check", "b": "no"}
        )
        self.assertEqual(row["wanted"], ["b"])
        self.assertEqual(row["service"]["final"]["inbox"], [])
