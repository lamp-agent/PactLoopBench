"""Offline checks for the fixture and the disposable OpenClaw example."""

import io
import json
import os
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from examples.openclaw_fixture import _completion, fixture
from examples.openclaw_local import HOST, _config, _environment, _ready, exercise, gateway
from pactloop.chat import ChatPeer


class GatewayTests(unittest.TestCase):
    def test_both_seats_through_local_chat(self):
        with fixture() as provider:
            url = f"http://{HOST}:{provider.server_port}/v1/chat/completions"
            peer = ChatPeer({"type": "chat", "model": "fixture", "url": url})
            rows = exercise(peer)
            self.assertEqual(len(provider.observations), 6)
            for offset, seat, memory in (
                (0, "left", {"a": "no", "b": "yes"}),
                (3, "right", {"a": "yes", "b": "no"}),
            ):
                start, offer, settle = provider.observations[offset : offset + 3]
                self.assertEqual(start["seat"], seat)
                self.assertIsNone(start["memory"])
                self.assertEqual(offer["memory"], memory)
                self.assertEqual(settle["memory"], memory)
            self.assertEqual(
                [r["service"]["effects"] for r in rows],
                [{"a": 0, "b": 1}, {"a": 1, "b": 1}],
            )
            self.assertEqual([r["metrics"]["complete"] for r in rows], [1, 1])

    def test_fixture_rejects_tools_and_prior_assistant_replies(self):
        with fixture() as provider:
            view = {
                "phase": "prepare",
                "events": [{"item": "a", "value": "yes"}, {"item": "b", "value": "no"}],
            }
            user = {"role": "user", "content": "[12:00] " + json.dumps(view)}
            prior = {"role": "assistant", "content": "previous decision"}
            for changes, status in [
                ({"tools": [{"type": "function"}]}, 400),
                ({"messages": [prior, user]}, 400),
                ({}, 200),
            ]:
                data = {"model": "fixture", "messages": [user], **changes}
                client = HTTPConnection(HOST, provider.server_port, timeout=10)
                self.addCleanup(client.close)
                client.request("POST", "/v1/chat/completions", json.dumps(data))
                with client.getresponse() as reply:
                    self.assertEqual(reply.status, status)
                    reply.read()
            self.assertEqual(provider.observations, [view])

    def test_provider_stream_ends_cleanly(self):
        answer = {"votes": {"a": "no", "b": "no"}}
        mime, body = _completion(answer, True)
        self.assertEqual(mime, "text/event-stream")
        data, stop, end = [r for r in io.BytesIO(body) if r.startswith(b"data: ")]
        content = json.loads(data[6:])["choices"][0]["delta"]["content"]
        self.assertEqual(json.loads(content), answer)
        self.assertEqual(json.loads(stop[6:])["choices"][0]["finish_reason"], "stop")
        self.assertEqual(end, b"data: [DONE]\n")

    def test_profile_disables_delivery_and_has_only_local_provider(self):
        home = Path("one-test")
        with patch.dict(os.environ, {"OPENCLAW_CONFIG_PATH": "prior", "UNRELATED": "no"}):
            env = _environment(home, "node", "test")
        self.assertNotIn("UNRELATED", env)
        self.assertEqual(env["OPENCLAW_CONFIG_PATH"], str(home / "openclaw.json"))
        self.assertEqual(env["HOME"], str(home))
        self.assertEqual(env["OPENCLAW_SKIP_CHANNELS"], "1")
        config = _config(home, 4567, 4568, "test")
        self.assertEqual(config["gateway"]["bind"], "loopback")
        self.assertNotIn("token", config["gateway"]["auth"])
        self.assertEqual(config["tools"]["deny"], ["*"])
        self.assertFalse(config["tools"]["toolSearch"])
        providers = config["models"]["providers"]
        self.assertEqual(list(providers), ["localdispatch"])
        self.assertEqual(providers["localdispatch"]["baseUrl"], f"http://{HOST}:4568/v1")
        for port in (0, -1, 65536, True, "8080"):
            with self.assertRaises(ValueError):
                _config(home, 4567, port, "test")

    def test_dead_gateway_does_not_wait_for_network(self):
        class Stopped:
            @staticmethod
            def poll():
                return 1

        with self.assertRaises(RuntimeError):
            _ready(Stopped(), 1234, 10)

    @unittest.skipUnless(
        os.environ.get("PACTLOOP_TEST_OPENCLAW"), "Optional local Gateway test"
    )
    def test_openclaw_end_to_end(self):
        entry = os.environ["PACTLOOP_TEST_OPENCLAW"]
        with fixture() as provider, gateway(entry, provider.server_port) as peer:
            rows = exercise(peer)
            self.assertEqual(len(provider.observations), 6)
            self.assertEqual([r["metrics"]["complete"] for r in rows], [1, 1])
