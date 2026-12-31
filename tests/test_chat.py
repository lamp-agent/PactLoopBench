"""A loopback Chat Completions service with a real two-seat, three-stage path."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from pactloop import chat, pact
from pactloop.pact_policies import ledger
from pactloop.wire import WireError


class Endpoint(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path, self.headers.get("Authorization"), data))
        view = json.loads(data["messages"][-1]["content"])
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        reply = self.server.reply or {
            "choices": [{"message": {"content": json.dumps(ledger(view))}}]
        }
        self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


class Chat(unittest.TestCase):
    def setUp(self):
        self.server = server = HTTPServer(("127.0.0.1", 0), Endpoint)
        self.addCleanup(server.server_close)
        self.config = {
            "type": "chat",
            "url": f"http://127.0.0.1:{server.server_port}/v1/chat/completions",
            "model": "local-fixture",
            "format": "schema",
            "max_tokens": 120,
            "seed": 9,
        }
        server.seen = []
        server.status = 200
        server.reply = None
        worker = threading.Thread(
            target=lambda: server.serve_forever(poll_interval=0.01), daemon=True
        )
        worker.start()
        self.addCleanup(worker.join, 1)
        self.addCleanup(server.shutdown)

    def test_live_exchange(self):
        with patch.dict("os.environ", {"PACTLOOP_TEST": "fixture"}):
            left = chat.ChatPeer({**self.config, "key_env": "PACTLOOP_TEST"})
        right = chat.ChatPeer(self.config, token="temporary")
        row = pact.play(
            "message",
            {"left": "11", "right": "01"},
            ["right", "a", "yes"],
            left,
            right,
            language="zh",
        )
        self.assertEqual(row["service"]["effects"], {"a": 1, "b": 1})
        self.assertEqual(len(self.server.seen), 6)
        for i, (path, auth, body) in enumerate(self.server.seen):
            self.assertEqual(path, "/v1/chat/completions")
            self.assertEqual(auth, "Bearer temporary" if i % 2 else "Bearer fixture")
            self.assertEqual(body["seed"], 9)
            self.assertFalse(body["stream"])
            self.assertEqual([x["role"] for x in body["messages"]], ["system", "user"])
            v = json.loads(body["messages"][-1]["content"])
            self.assertEqual(v["language"], "zh")
            self.assertNotIn("wanted", v)
            self.assertNotIn("initial", v)
            props = body["response_format"]["json_schema"]["schema"]["properties"]
            self.assertEqual("memory" in props, i < 2)
            self.assertEqual("check" in props["votes"]["properties"]["b"]["enum"], i >= 4)
        self.assertEqual(left.calls, 3)
        left.reset()
        self.assertEqual(left.calls, 0)
        self.assertEqual(right.calls, 3)
        self.assertNotIn("temporary", str(row))

    def test_abstentions_and_endpoint_failures(self):
        policy = chat.ChatPeer({**self.config, "format": "json"})
        view = {"phase": "prepare", "seat": "left", "events": []}
        for message in [
            {"content": "keep this in drafts"},
            {"content": '{"votes":{},"votes":{}}'},
            {"content": '{"votes":{}}', "tool_calls": [{}]},
            {"refusal": "abstain"},
            {"content": None},
        ]:
            self.server.reply = {"choices": [{"message": message}]}
            self.assertEqual(policy(view), {})
        self.assertEqual(len(self.server.seen), 5)
        self.assertEqual(
            self.server.seen[-1][-1]["response_format"], {"type": "json_object"}
        )
        self.server.reply = {"error": "example"}
        with self.assertRaises(WireError):
            policy(view)
        self.server.status = 302
        with self.assertRaisesRegex(WireError, "302"):
            policy(view)
        self.assertEqual(len(self.server.seen), 7)

    def test_configuration(self):
        for patch_ in [
            {"url": "https://example.org/api"},
            {"url": "http://example.org/api", "allow_remote": True},
            {"format": "xyz"},
            {"temperature": float("nan")},
            {"seed": True},
            {"max_tokens": -1},
            {"key": "raw"},
            {"key_env": "invalid name"},
            {"url": "http://localhost:99/?data=x"},
        ]:
            with self.assertRaises(ValueError):
                chat.ChatPeer({**self.config, **patch_})
        with self.assertRaises(ValueError):
            chat.ChatPeer({**self.config, "key_env": "PACTLOOP_TEST"}, token="test")
        chat.validate(
            {**self.config, "allow_remote": True, "url": "https://example.org/api"}
        )
        with self.assertRaises(ValueError):
            chat.ChatPeer(self.config).act({"phase": "other"})
