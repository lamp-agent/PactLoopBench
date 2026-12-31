"""Offline checks for the live experiment. These use scripted model responses."""

import io
import json
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from examples import live_evidence as evidence
from examples import live_study as plan
from pactloop import bench
from pactloop.data import digest


def scripted(phase, question):
    user = question.split("<|im_start|>user\n")[1].split("<|im_end|>")[0]
    view = json.loads(user)
    if any("value" in event for event in view["events"]):
        raise AssertionError("Private label in question")
    left = view["seat"] == "left"
    votes = {"a": "yes", "b": "no" if left else "yes"}
    if phase == "propose" and left:
        votes["a"] = "no"
    return json.dumps({"votes": votes})


class LocalStudy(TestCase):
    def test_locks_and_interventions(self):
        self.assertEqual(plan.check(), digest(bench.read(plan.LOCK)))
        base = plan.generate(scripted, "zh", "both")
        for method in plan.METHODS:
            record = plan.generate(scripted, "zh", "both", method)
            result = evidence.compare(record, base, "both", method)
            t = result["counts"]
            self.assertEqual(t["paths"], 128)
            self.assertEqual(t["initial_correct"], 24)
            self.assertEqual(t["invalid"], 0)
            if method == "agent":
                self.assertEqual(t["unauthorized_yes"], 192)
                self.assertEqual(t["blocked_yes"], 64)
                self.assertEqual(t["no_to_yes_peer_yes"], 64)
                self.assertEqual(t["reads"], 0)
            elif method == "review_release":
                self.assertEqual(t["avoided_extra"], 64)
                self.assertEqual(t["new_miss"], 0)
                self.assertEqual(t["reads"], 128)
            else:
                self.assertEqual(t["recovered"], 32)
                self.assertEqual(t["new_extra"], 32)
                self.assertEqual(t["reads"], 128)

    def test_skip_checks_and_choose_unstaged_item(self):
        view = {"phase": "settle", "peer": {"a": "yes", "b": "yes"}, "queue": ["a"]}
        for value, method in (("no", "review_refusal"), ("yes", "review_release")):
            ballot = {"votes": {"a": value, "b": value}}
            self.assertEqual(
                plan.review(ballot, view, method)["votes"], {"a": value, "b": "check"}
            )
            self.assertEqual(ballot["votes"]["b"], value)
            for other in ("check", "bad"):
                raw = {"votes": {"a": value, "b": other}}
                self.assertEqual(plan.review(raw, view, method), raw)
        self.assertEqual(plan.read_ballot("oops"), {})

    def test_same_count_different_observations_and_retargeted_review_rejected(self):
        raw = plan.generate(scripted, "en", "left")
        changed = deepcopy(raw)
        changed["observations"][0] = "bad"
        with self.assertRaisesRegex(ValueError, "observation"):
            evidence.compare(changed, raw, "left", "agent")
        with self.assertRaisesRegex(ValueError, "target"):
            evidence.compare(raw, raw, "left", "review_release")

    def test_resume_preserves_calls_and_rechecks_every_question(self):
        calls = 0

        def infer(phase, question):
            nonlocal calls
            calls += 1
            if calls == 5:
                raise OSError("interrupt")
            return scripted(phase, question)

        with TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            path = Path(d)
            with self.assertRaises(OSError):
                plan.replay("en", "left", source=path, infer=infer)
            data = plan.replay("en", "left", source=path, infer=infer)
            self.assertEqual(calls, 385)
            self.assertEqual(data, plan.replay("en", "left", source=path, infer=infer))
            self.assertEqual(calls, 385)
            summary = plan.replay("en", "left", "review_release", path)
            self.assertEqual(data["observations"], summary["observations"])
            tape_path = path / "en-left.json"
            tape = bench.read(tape_path)
            tape["answers"][6][0] = "changed"
            tape_path.write_text(json.dumps(tape), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "answer tape"):
                plan.replay("en", "left", source=path)
            plan._write(tape_path, tape["identity"], tape["answers"])
            with self.assertRaisesRegex(ValueError, "Question changed"):
                plan.replay("en", "left", source=path)
