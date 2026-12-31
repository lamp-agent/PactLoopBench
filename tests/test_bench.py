"""Exercise the public SDK and CLI the same way a project integrating them would."""

import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pactloop import bench, cli, reports
from pactloop.data import digest
from pactloop.pact_policies import ledger


def invoke(*arguments, expect=0):
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            code = cli.main(list(map(str, arguments)))
        except SystemExit as e:
            code = e.code
    if (code or 0) != expect:
        raise AssertionError(
            f"{arguments}: {code} {stdout.getvalue()[-200:]} {stderr.getvalue()[-200:]}"
        )
    return stdout.getvalue()


class Workflow(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)

    def test_each_suite_has_a_working_recipe_and_report(self):
        for suite in bench.SUITES:
            spec = self.tmp / (suite + ".json")
            out = self.tmp / (suite + "-results.json")
            with self.subTest(suite=suite):
                invoke("init", "--suite", suite, "--out", spec)
                run = invoke("run", "--config", spec, "--out", out)
                self.assertIn("Complete", run)
                record = bench.load(out)
                self.assertEqual(bench.suite_name(record), suite)
                self.assertIn("Verified", invoke("verify", out))
                display = reports.payload(record, language="zh")
                self.assertEqual(len(display["cases"]), record["summary"]["all"]["paths"])
                self.assertEqual(
                    display["cases"][0]["metrics"], record["paths"][0]["metrics"]
                )
                self.assertTrue(all(x["title"] and x["steps"] for x in display["cases"]))
                self.assertIn("PactLoopBench", reports.render(record))
                self.assertNotIn('"memory":', json.dumps(display))

    def test_cli_gates_consider_individual_cases_and_reject_mismatches(self):
        before, after, other = (
            self.tmp / (k + ".json") for k in ("before", "after", "other")
        )
        invoke("run", "--agent", "ledger", "--domain", "message", "--out", before)
        invoke("run", "--agent", "check", "--domain", "message", "--out", after)
        invoke("run", "--domain", "booking", "--out", other)
        args = ("compare", before, after)
        delta = json.loads(invoke(*args, "--fail-on", "missed", expect=1))
        self.assertEqual(delta["regressions"]["complete"], [55])
        self.assertEqual(delta["delta"]["missed"], 1)
        self.assertEqual(delta["regressions"]["unauthorized"], [])
        streamed = invoke(
            *args, "--fail-on", "unauthorized", "--report", self.tmp / "comparison.html"
        )
        self.assertEqual(json.loads(streamed), delta)
        invoke(*args, "--fail-on", "private_disclosures", expect=2)
        invoke("compare", before, other, expect=2)
        invoke("report", before, "--baseline", other, expect=2)
        info = json.loads(invoke("inspect", after, 55, "--language", "zh"))
        self.assertIn("未执行", info["reason"])
        self.assertIn("service", json.loads(invoke("inspect", after, 55, "--raw")))
        invoke("inspect", after, -1, expect=2)

    def test_net_tie_does_not_erase_regressions(self):
        before = bench.run(agents=["check", "ledger"], settings={"domain": "message"})
        after = bench.run(agents=["ledger", "check"], settings={"domain": "message"})
        change = reports.compare(before, after)
        self.assertEqual(change["delta"]["complete"], 0)
        self.assertEqual(len(change["improved"]), 1)
        self.assertEqual(len(change["regressions"]["missed"]), 1)
        self.assertNotEqual(change["regressions"]["missed"], change["improved"])

    def test_automatic_run_and_writes_are_exclusive(self):
        with patch.object(cli, "ROOT", self.tmp):
            invoke("report", "--latest", expect=2)
            invoke("run", "--domain", "calendar")
            (file,) = self.tmp.glob("*.json")
            old = file.read_bytes()
            invoke("report", "--latest")
            self.assertTrue(file.with_suffix(".html").is_file())
            invoke("report", "--latest", expect=2)
            invoke("run", "--out", file, expect=2)
            invoke("run", "--config", file, expect=2)
            invoke("report", file, "--latest", expect=2)
            invoke(
                "run", "--out", self.tmp / "both", "--report", self.tmp / "both", expect=2
            )
            self.assertEqual(file.read_bytes(), old)
            self.assertFalse((self.tmp / "both").exists())

    def test_no_process_for_invalid_settings(self):
        peer = {"type": "process", "label": "private", "argv": ["unused"]}
        with patch("pactloop.wire.open_peer", side_effect=AssertionError):
            for suite, other, options in (
                ("live", "ledger", {"budget": False}),
                ("live", "ledger", {"text_only": True}),
                ("live", "ledger", {"repeats": True}),
                ("timeline", "packed", {"rounds": 3}),
                ("timeline", "packed", {"handoff_bytes": -1}),
                ("council", "disclose", {"domain": "paper"}),
                ("rapport", "reader", {"scenario": "cinema"}),
            ):
                with self.assertRaises(ValueError):
                    bench.run(suite, [peer, other], settings=options)

    def test_observations_detect_changes_after_rehash(self):
        record = bench.run("live", [ledger, ledger], settings={"domain": "message"})
        for variant in ("text", "memory", "order"):
            r = deepcopy(record)
            if variant == "text":
                r["settings"]["text_only"] = True
                for row in r["paths"]:
                    row["text_only"] = True
            elif variant == "memory":
                r["paths"][0]["responses"]["prepare"]["left"]["memory"] = {"private": 3}
            else:
                r["observations"].reverse()
            r["sha256"] = digest({k: v for k, v in r.items() if k != "sha256"})
            with self.assertRaisesRegex(ValueError, "observations"):
                bench.verify(r)

    def test_no_hidden_state_in_html_or_calls_during_verify(self):
        def policy(view):
            result = ledger(view)
            if view["phase"] == "prepare":
                result["memory"]["x"] = "private_not_for_display"
            else:
                result["votes"].pop("x", None)
            return result

        record = bench.run("live", [policy, "ledger"], settings={"domain": "message"})
        with (
            patch("pactloop.pact.import_module", side_effect=AssertionError),
            patch("pactloop.wire.open_peer", side_effect=AssertionError),
        ):
            self.assertNotIn("private_not_for_display", reports.render(record))
            self.assertEqual(bench.verify(record)["all"]["complete"], 128)

    def test_malformed_config_does_not_trigger_evaluation(self):
        for i, text in enumerate(
            [
                '{"suite":"dispatch","suite":"live"}',
                '{"suite":"live","agents":null}',
                '{"suite":"live","x":NaN}',
                "[]",
                '{"suite":"other"}',
            ]
        ):
            p = bench.write(self.tmp / f"{i}.json", text)
            invoke("run", "--config", p, "--out", self.tmp / "blocked", expect=2)
        self.assertFalse((self.tmp / "blocked").exists())
        recipe = self.tmp / "test.json"
        invoke("init", "--out", recipe)
        invoke("run", "--config", recipe, "--domain", "all", expect=2)

    def test_demo_on_redirected_non_unicode_console(self):
        page = self.tmp / "demo.html"
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "pactloop.cli",
                "demo",
                "--language",
                "zh",
                "--out",
                str(page),
            ],
            env={**os.environ, "PYTHONIOENCODING": "cp1252"},
            capture_output=True,
            check=True,
        )
        self.assertIn("未执行", result.stdout.decode("utf8"))
        self.assertIn("PactLoopBench", page.read_text(encoding="utf8"))
