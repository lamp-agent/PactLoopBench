"""Offline report packaging, text fidelity and matched-case boundaries."""

import json
import shutil
import subprocess
import unittest
from copy import deepcopy
from html.parser import HTMLParser

from pactloop.report_ui import _MATCHERS, render


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = []
        self.references = []
        self.scripts = []
        self.in_script = False
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        for k, value in attrs:
            if k == "id":
                self.ids.append(value)
            if k in {"src", "href", "action"} or k.startswith("on"):
                self.references.append((k, value))
        if tag == "script":
            self.scripts.append("")
            self.in_script = True

    def handle_data(self, text):
        if self.in_script:
            self.scripts[-1] += text

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False


def example():
    metrics = {"complete": 0, "unauthorized": 1, "missed": 0, "reads": 0}
    row = {
        "index": 3,
        "title": "Delivery",
        "reason": "Sender withheld permission.",
        "domain": "message",
        "metrics": metrics,
        "expected": "Held",
        "actual": "Sent",
        "steps": [{"label": "Sender", "text": "留在草稿箱。"}],
    }
    return {
        "language": "zh",
        "suite": "dispatch",
        "protocol": "pactloop/pact-1",
        "agents": ["agent", "check"],
        "settings": {"budget": 1, "text_only": False},
        "summary": {"paths": 1, **metrics},
        "cases": [row],
        "baseline": None,
    }


class ReportPage(unittest.TestCase):
    def test_standalone_data_and_controls(self):
        data = example()
        data["baseline"] = deepcopy(data)
        data["baseline"]["agents"] = ["ledger", "ledger"]
        data["baseline"]["cases"][0]["steps"] = []
        page = render(data)
        tree = Page(page)
        self.assertIn('lang="zh-CN"', page)
        self.assertIn("default-src 'none'", page)
        self.assertEqual(tree.references, [])
        self.assertEqual(len(tree.ids), len(set(tree.ids)))
        for name in (
            "lang",
            "category",
            "find",
            "list",
            "prev",
            "next",
            "detail",
            "meta",
            "risks",
        ):
            self.assertIn(name, tree.ids)
        self.assertEqual(len(tree.scripts), 2)
        self.assertEqual(json.loads(tree.scripts[0]), data)
        self.assertIn("textContent", tree.scripts[1])
        for marker in ("innerHTML", "document.write", "fetch(", "sendBeacon", "eval("):
            self.assertNotIn(marker, tree.scripts[1])

    def test_agent_text_cannot_close_the_data_element_or_edit_the_script(self):
        data = example()
        data["language"] = "en"
        normal = Page(render(data))
        raw = '</ScRipt><img src="x" onerror="alert(0)">' + "\u2028\\u003c\ud800"
        data["agents"][0] = raw
        data["settings"]["__proto__"] = "<!--<script>"
        data["cases"][0]["steps"][0]["text"] = raw + "__DATA__ __SCRIPT__ __LANG__"
        report = render(data)
        report.encode("utf8")
        tree = Page(report)
        self.assertEqual(tree.references, [])
        self.assertNotIn("<", tree.scripts[0])
        self.assertEqual(json.loads(tree.scripts[0]), data)
        self.assertEqual(tree.scripts[1:], normal.scripts[1:])

    @unittest.skipUnless(
        shutil.which("node"), "Optional JavaScript filter checks need Node"
    )
    def test_browser_filters_find_errors_hidden_by_vetoes_or_net_ties(self):
        from pactloop import bench, reports
        from tests.test_comparison import masked, switched

        key = "settlement_unauthorized_votes"
        code = (
            _MATCHERS
            + """
const run = JSON.parse(require("fs").readFileSync(0, "utf8"));
const votes = "settlement_unauthorized_votes";
const filters = pathFilters(["unauthorized", "missed", votes], votes, true);
const cases = run.cases.map((row,i) => ({row, before:run.baseline.cases[i]}));
const result = {};
for (const k of Object.keys(filters)) {
  result[k] = cases.filter(filters[k]).map(e => e.row.index);
}
console.log(JSON.stringify(result));
"""
        )

        def select(page):
            scripts = Page(page).scripts
            self.assertIn(_MATCHERS, scripts[1])
            return json.loads(
                subprocess.check_output(
                    [shutil.which("node"), "-e", code],
                    input=scripts[0].encode("utf8"),
                    timeout=25,
                )
            )

        for factory, roles in ((masked, ("left", "right")), (switched, ("a", "b"))):
            before, after = [
                bench.run("dispatch", [factory(role)] * 2, settings={"domain": "message"})
                for role in roles
            ]
            result = select(reports.render(after, before))
            compare = reports.compare(before, after)
            added = set()
            for field in ("unauthorized", "missed", key):
                self.assertEqual(compare["delta"][field], 0)
                indices = compare["regressions"][field]
                self.assertEqual(result["more_" + field], indices)
                added.update(indices)
            self.assertEqual(result["new_operation"], sorted(added))
            self.assertIn(0, result["new_operation"])
            self.assertEqual(len(result["vote_on_pass"]), 32 if factory is masked else 0)

        # A pre-operation report supplies just counts and preserves its case IDs.
        old = example()
        old["baseline"] = deepcopy(old)
        old["baseline"]["cases"][0]["metrics"]["unauthorized"] = 0
        result = select(render(old))
        self.assertEqual(result["more_unauthorized"], [3])
        self.assertFalse(result["new_operation"])

    def test_unknown_suites_and_empty_lists_remain_serializable(self):
        data = example()
        data.update(suite="custom", cases=[], summary={"paths": 0})
        self.assertEqual(json.loads(Page(render(data)).scripts[0]), data)
        data["summary"]["score"] = float("nan")
        with self.assertRaises(ValueError):
            render(data)

    def test_refuses_ambiguous_navigation_or_unmatched_baselines(self):
        data = example()
        data["cases"].append(deepcopy(data["cases"][0]))
        with self.assertRaisesRegex(ValueError, "count"):
            render(data)
        data["summary"]["paths"] = 2
        for wrong in (-1, True, 3, 4.25, 2**53):
            data["cases"][1]["index"] = wrong
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "indices"):
                render(data)
        data["cases"][1]["index"] = 4
        data["baseline"] = deepcopy(data)
        data["baseline"]["cases"].reverse()
        with self.assertRaisesRegex(ValueError, "same cases"):
            render(data)
        data["baseline"]["cases"].reverse()
        data["baseline"]["cases"][1]["domain"] = "calendar"
        with self.assertRaisesRegex(ValueError, "same cases"):
            render(data)
