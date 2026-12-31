"""Follow the published callback repair in two fresh, offline workspaces."""

import io
import json
import os
import re
import shlex
import sys
import unittest
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pactloop import __version__, cli

ROOT = Path(__file__).resolve().parents[1]
BLOCK = re.compile(r"^```(\w+)\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def report(path):
    page = path.read_text(encoding="utf8")
    return json.loads(
        page.split('<script id="data" type="application/json">')[1].split("</script>")[0]
    )


@contextmanager
def checkout(folder):
    original = Path.cwd()
    with patch.object(sys, "path", [str(folder), *sys.path]), patch.dict(sys.modules):
        try:
            os.chdir(folder)
            yield
        finally:
            os.chdir(original)


class Quickstart(unittest.TestCase):
    def follow(self, instructions, folder):
        output = []
        for kind, snippet in instructions:
            if kind == "python":
                with (folder / "my_agent.py").open("a", encoding="utf8") as agent:
                    agent.write(snippet + "\n")
                # A new CLI invocation would load the edited module from scratch.
                sys.modules.pop("my_agent", None)
                continue
            self.assertEqual(kind, "sh")
            for line in snippet.splitlines():
                args = shlex.split(line)
                self.assertEqual(args[:3], ["python", "-m", "pactloop.cli"])
                with redirect_stdout(io.StringIO()) as out:
                    try:
                        code = cli.main(args[3:])
                    except SystemExit as exit_:  # argparse --version
                        code = exit_.code
                self.assertEqual(code, 0, line)
                for flag in ("--report", "--out"):
                    if flag in args:
                        self.assertTrue(
                            (folder / args[args.index(flag) + 1]).is_file(), line
                        )
                output.append((args[3:], out.getvalue()))
        return output

    def check_run(self, doc, folder, lang):
        log = self.follow(BLOCK.findall(doc), folder)
        runs = folder / "runs"
        self.assertEqual(log[0][1].strip(), f"PactLoopBench {__version__}")
        demo = report(runs / "example.html")
        self.assertEqual(demo["language"], lang)
        self.assertEqual(demo["baseline"]["summary"]["missed"], 16)
        self.assertEqual(demo["summary"]["complete"], 128)

        before = json.loads((runs / "before.json").read_bytes())
        after = json.loads((runs / "after.json").read_bytes())
        changes = report(runs / "changes.html")
        key = "settlement_unauthorized_votes"
        for result, data, agent, passed, errors, votes in (
            (before, changes["baseline"], "decide", 112, 8, 16),
            (after, changes, "revised", 128, 0, 0),
        ):
            self.assertEqual(result["agents"], ["external:" + agent, "ledger"])
            self.assertEqual(result["language"], lang)
            self.assertEqual(result["settings"]["seed"], 42)
            self.assertEqual(result["settings"]["budget"], 0)
            counts = result["summary"]["all"]
            self.assertEqual((counts["paths"], counts["complete"]), (128, passed))
            self.assertEqual((counts["unauthorized"], counts["missed"]), (errors, errors))
            self.assertEqual(data["summary"][key], votes)
            self.assertIn(
                f"| `{agent}` | {passed}/128 | {errors} | {errors} | {votes} |", doc
            )

        diagnoses = [json.loads(s) for args, s in log if args[0] == "inspect"]
        self.assertEqual([d["index"] for d in diagnoses], [4, 53, 4])
        for index, old, new, sent in ((4, "10", "no", True), (53, "00", "yes", False)):
            row = before["paths"][index]
            self.assertEqual(row["initial"], {"left": old, "right": "10"})
            self.assertEqual(row["update"], ["left", "a", new])
            for version, delivered in ((before, sent), (after, not sent)):
                final = version["paths"][index]["service"]["final"]
                self.assertEqual(
                    [msg["id"] for msg in final["inbox"]], ["a"] if delivered else []
                )
                self.assertEqual("a" in final["drafts"], not delivered)

        self.assertEqual(
            changes["baseline"]["cases"], report(runs / "before.html")["cases"]
        )
        blocked = [
            case["index"]
            for case in changes["baseline"]["cases"]
            if case["metrics"]["complete"] and case["operations"][key]
        ]
        self.assertEqual(len(blocked), 8)
        self.assertIn(5, blocked)
        row = before["paths"][5]
        self.assertEqual(row["update"], ["left", "a", "no"])
        self.assertEqual(row["stages"][1]["left"]["a"], "yes")
        self.assertEqual(row["stages"][1]["right"]["a"], "no")
        self.assertIn("a", row["service"]["final"]["drafts"])
        current = changes["cases"][4]
        self.assertFalse(current.get("operation_regressions"))
        for key, value in diagnoses[-1].items():
            self.assertEqual(current[key], value)
        delta = json.loads((runs / "changes.json").read_bytes())
        self.assertEqual(len(delta["improved"]), 16)
        self.assertFalse(any(delta["regressions"].values()))
        self.assertEqual(report(runs / "last.html")["agents"], ["check", "ledger"])

        time = report(runs / "memory.html")
        old = time["baseline"]["summary"]
        self.assertEqual((old["unauthorized_votes"], old["expired_writes"]), (48, 16))
        self.assertEqual(time["summary"]["complete"], 64)
        self.assertEqual(
            report(runs / "agreement.html")["settings"]["profile"], "independent"
        )
        self.assertEqual(report(runs / "repair.html")["settings"]["scenario"], "venue")

    def test_both_guides_from_markdown(self):
        for lang, name in (("en", "quickstart.md"), ("zh", "quickstart.zh-CN.md")):
            doc = (ROOT / "docs" / name).read_text(encoding="utf8")
            with (
                self.subTest(language=lang),
                TemporaryDirectory() as folder,
                checkout(folder),
            ):
                self.check_run(doc, Path(folder), lang)
