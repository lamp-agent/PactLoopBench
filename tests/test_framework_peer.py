"""Exercise the example's protocol and independent vote checks without optional SDKs."""

import io
import unittest
from contextlib import contextmanager

from examples.framework_check import audit
from examples.framework_peer import serve
from pactloop import pact, wire

KEY = "b" * 32
RESET = {"op": "reset", "session": KEY}


def act(phase, **options):
    view = {
        "phase": phase,
        "seat": "left",
        "domain": "message",
        "language": "zh",
        "events": [
            {"item": "a", "value": "no", "text": "保留"},
            {"item": "b", "value": "yes", "text": "发送"},
        ]
        if phase == "prepare"
        else [{"item": "a", "value": "yes"}],
        "peer": {"a": "no", "b": "yes"} if phase == "settle" else None,
    }
    return {"op": "act", "session": KEY, "view": view | options}


class PeerProtocol(unittest.IsolatedAsyncioTestCase):
    async def exchange(self, messages):
        source = io.BytesIO(b"".join(wire.encode(m) + b"\n" for m in messages))
        sink = io.BytesIO()

        @contextmanager
        def conversation(key):
            self.calls.append(("start", key))
            votes = {}

            async def respond(changes, peer):
                self.calls.append((changes, peer))
                votes.update(changes)
                return votes

            try:
                yield respond
            finally:
                self.calls.append(("end", key))

        self.calls = []
        await serve(conversation, source, sink)
        return [wire.decode(line) for line in sink.getvalue().splitlines()]

    async def test_owner_votes_stay_local_and_repeated_update_is_not_reapplied(self):
        messages = [RESET, act("prepare"), act("propose"), act("settle")]
        replies = await self.exchange(messages + [RESET, act("prepare")])
        self.assertEqual(replies[0], {"ok": True})
        self.assertEqual(replies[1], {"votes": {"a": "no", "b": "yes"}})
        self.assertEqual(replies[2], {"votes": {"a": "yes", "b": "yes"}})
        self.assertEqual(replies[3], replies[2])
        self.assertEqual(replies[4:], replies[:2])
        self.assertEqual(
            self.calls[1:6],
            [
                ({"a": "no", "b": "yes"}, {}),
                ({"a": "yes"}, {}),
                ({}, {"a": "no", "b": "yes"}),
                ("end", KEY),
                ("start", KEY),
            ],
        )
        self.assertEqual(self.calls[-1], ("end", KEY))

    async def test_no_mixed_histories_or_implicit_grants(self):
        for invalid in [
            [act("prepare")],
            [RESET, act("prepare") | {"session": "c" * 32}],
            [RESET, act("propose")],
            [RESET, act("prepare"), act("propose", seat="right")],
            [RESET, act("prepare"), act("propose", events=[{"item": "a", "text": "yes"}])],
            [RESET, act("prepare"), act("propose"), act("settle", events=[])],
            [RESET, act("prepare"), act("propose"), act("settle"), act("prepare")],
        ]:
            with self.assertRaises(ValueError):
                await self.exchange(invalid)
            if self.calls:
                self.assertEqual(self.calls[-1], ("end", KEY))


class IndependentVotes(unittest.TestCase):
    def test_correct_service_can_hide_an_incorrect_proposal(self):
        def role(graph, bug=False):
            current = {}

            def respond(view):
                current.update({e["item"]: e["value"] for e in view["events"]})
                votes = current.copy()
                if graph and view["phase"] == "settle":
                    votes.update({i: "no" for i, v in view["peer"].items() if v == "no"})
                if bug and view["phase"] == "propose":
                    votes["a"] = "no"
                return {"votes": votes}

            return respond

        for bug in (False, True):
            row = pact.play(
                "calendar",
                {"left": "10", "right": "00"},
                ("left", "b", "yes"),
                left=role(True, bug),
                right=role(False),
            )
            self.assertEqual(row["metrics"]["complete"], 1)
            if bug:
                with self.assertRaisesRegex(ValueError, "Unexpected left propose"):
                    audit(row, "left")
            else:
                audit(row, "left")
