"""Validate the A2A application payload and task isolation using only the core."""

import io
import unittest

from examples.a2a_peer import decide, sessions
from examples.framework_peer import serve
from pactloop import pact, wire


class TaskFlow(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_phase_or_extra_fields_cannot_become_a_vote(self):
        votes = {"a": "no", "b": "yes"}

        for reply in (
            {"phase": "propose", "votes": votes},
            {"phase": "prepare", "votes": votes, "memory": "irrelevant"},
            {"phase": "prepare", "votes": {"a": "maybe", "b": "yes"}},
        ):

            async def wrong(task, packet, result=reply):
                return ("task", "context"), result

            with sessions(wrong)("seat") as respond, self.assertRaises(ValueError):
                await respond(votes, {})

    async def test_task_restarts_and_forwards_only_local_changes_and_peer_votes(self):
        requests, sent = [], []
        for n in (0, 1):
            key = str(n) * 32
            requests.append({"op": "reset", "session": key})

            def observe(view, session=key):
                requests.append({"op": "act", "session": session, "view": view})
                return {"votes": {"a": "yes", "b": "yes"}}

            pact.play(
                "message",
                {"left": "10", "right": "01"},
                ("left", "b", "yes"),
                left=observe,
                right="ledger",
                language="zh",
            )

        tasks = {}

        async def local(task, packet):
            sent.append((task, packet))
            result = decide(tasks.get(task), packet)
            if task is None:
                task = len(tasks)
            tasks[task] = result
            return task, result

        source = io.BytesIO(b"".join(wire.encode(r) + b"\n" for r in requests))
        sink = io.BytesIO()
        await serve(sessions(local), source, sink)
        for n in (0, 1):
            self.assertEqual(
                sent[3 * n : 3 * n + 3],
                [
                    (None, {"phase": "prepare", "changes": {"a": "yes", "b": "no"}}),
                    (n, {"phase": "propose", "changes": {"b": "yes"}}),
                    (n, {"phase": "settle", "peer": {"a": "no", "b": "yes"}}),
                ],
            )
        output = list(map(wire.decode, sink.getvalue().splitlines()))
        self.assertEqual(output[:4], output[4:])
        self.assertEqual(output[-1], {"votes": {"a": "no", "b": "yes"}})

    def test_extra_fields_out_of_order_or_invalid_ballots_are_rejected(self):
        first = decide(None, {"phase": "prepare", "changes": {"a": "no", "b": "yes"}})
        proposal = decide(first, {"phase": "propose", "changes": {}})
        for prior, query in [
            (None, {"phase": "propose", "changes": {}}),
            (first, {"phase": "propose", "changes": {"a": "no", "b": "yes"}}),
            (first, {"phase": "propose", "changes": {"b": "pass"}}),
            (proposal, {"phase": "settle", "peer": {"a": "yes", "b": "yes"}, "memory": {}}),
            (proposal, {"phase": "settle", "peer": {"a": "yes"}}),
        ]:
            with self.assertRaises(ValueError):
                decide(prior, query)
        release = decide(proposal, {"phase": "settle", "peer": {"a": "yes", "b": "yes"}})
        self.assertEqual(release["votes"], {"a": "no", "b": "yes"})
