"""Offline report packaging, text fidelity and matched-case boundaries."""

import json
import unittest
from copy import deepcopy
from html.parser import HTMLParser

from pactloop.report_ui import render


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
        for name in ("lang", "category", "find", "list", "prev", "next", "detail", "meta"):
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
