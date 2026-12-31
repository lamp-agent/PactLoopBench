"""Exercise the actual pipe and loopback HTTP boundaries without external services."""

import os
import re
import sys
import unittest
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch

from examples.wire_peer import Agent, make_server
from pactloop.pact import cases, play, replay
from pactloop.wire import MAX_BYTES, WireError, decode, encode, open_peer, validate


def process(code, *args, **options):
    argv = [sys.executable, "-I", "-B", "-u", "-c", code, *args]
    return {"type": "process", "argv": argv, **options}


@contextmanager
def serving(server):
    with server:
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            yield {"type": "http", "url": f"http://localhost:{server.server_port}/agent"}
        finally:
            server.shutdown()
            thread.join()


ECHO = """
import json, os, sys
sys.stderr.write('verbose' * 65536)
for frame in sys.stdin.buffer:
    req = json.loads(frame)
    if req['op'] == 'reset':
        assert set(req) == {'op', 'session'}
        sid = req['session']
        count = 0
        print('{"ok":true}')
    else:
        assert set(req) == {'op', 'session', 'view'}
        assert req['op'] == 'act' and req['session'] == sid
        count += 1
        print(json.dumps(dict(session=sid, count=count, view=req['view'],
                              pid=os.getpid(), arg=sys.argv[1],
                              test=os.environ.get("PACTLOOP_TEST_WIRE"),
                              extra=os.environ.get("PACTLOOP_UNRELATED"))))
"""


class Wire(unittest.TestCase):
    def test_configuration(self):
        base = {"type": "process", "argv": [sys.executable]}
        for malformed in [
            None,
            {},
            {"type": "shell"},
            base | {"label": "unexpected"},
            base | {"argv": []},
            base | {"argv": "python"},
            base | {"argv": ["example.cmd"]},
            base | {"argv": [""]},
            base | {"argv": ["python", 1]},
            base | {"argv": ["python", "\0"]},
            base | {"env_keys": "X"},
            base | {"env_keys": ["X", "X"]},
            base | {"env_keys": ["A=B"]},
            {"type": "http", "allow_remote": 1, "url": "http://localhost/"},
            {"type": "http", "url": "http://localhost/", "headers": {}},
            *[base | {"timeout": x} for x in [0, -1, False, "10", 3601, float("nan")]],
        ]:
            with self.subTest(spec=malformed), self.assertRaises(ValueError):
                validate(malformed)
        for url in [
            None,
            "http://",
            "file:///agent",
            "http://127.0.0.1:0/",
            "http://localhost:/",
            "http://localhost:word/",
            "http://127.0.0.1:99999/",
            "http://[::1/",
            "http://someone@localhost/",
            "http://localhost?x=1",
            "http://localhost/#private",
            "http://localhost\n/",
            "http://localhost/path with space",
            "http://localhost.example.org/agent",
            "http://example.org/",
            "https://example.org/",
        ]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate({"type": "http", "url": url})
        for host in ["localhost", "127.0.0.1", "[::1]"]:
            validate({"type": "http", "url": f"http://{host}/agent"})
        remote = {"type": "http", "allow_remote": True}
        validate(remote | {"url": "https://example.org/agent"})
        with self.assertRaises(ValueError):
            validate(remote | {"url": "http://example.org/agent"})

    def test_json_frames(self):
        for raw in [
            b"[]",
            b"\xff",
            b'{"x":NaN}',
            b'{"x":1e999}',
            b'{"x":"\\udc00"}',
            b'{"votes":{"a":1,"a":0}}',
            b'{"n":1} {}',
            b" " * MAX_BYTES + b"{}",
        ]:
            with self.assertRaises(WireError):
                decode(raw)
        with self.assertRaises(WireError):
            encode({"note": "中" * (MAX_BYTES // 2)})
        self.assertEqual(decode(encode({"note": "日历\n🌐"})), {"note": "日历\n🌐"})

    def test_separate_processes_no_cache_and_explicit_environment(self):
        arg = "two words & $x"
        spec = process(ECHO, arg, env_keys=["PACTLOOP_TEST_WIRE"])
        env = {"PACTLOOP_TEST_WIRE": "selected", "PACTLOOP_UNRELATED": "skip"}
        view = {"note": "line\nmeeting（下午）" * 12345}
        with patch.dict(os.environ, env), open_peer(spec) as left, open_peer(spec) as right:
            with self.assertRaisesRegex(WireError, "Reset"):
                left.act(view)
            left.reset()
            right.reset()
            a = left.act(view)
            b = right.act(view)
            self.assertNotEqual(a["pid"], b["pid"])
            self.assertNotEqual(a["session"], b["session"])
            self.assertRegex(a["session"], r"^[0-9a-f]{32}$")
            self.assertEqual(a["view"], view)
            self.assertEqual(a["arg"], arg)
            self.assertEqual(a["test"], "selected")
            self.assertIsNone(a["extra"])
            self.assertEqual(a["count"], 1)
            self.assertEqual(left.act(view), a | {"count": 2})
            left.reset()
            c = left.act({})
            self.assertEqual(c["count"], 1)
            self.assertNotEqual(a["session"], c["session"])
            self.assertEqual(right.act(view), b | {"count": 2})
        for peer in (left, right):
            self.assertFalse(peer.worker.is_alive())
            self.assertEqual(peer.transport.child.returncode, 0)
            with self.assertRaises(WireError):
                peer.act(view)

    def test_process_protocol_failures_hide_private_output(self):
        for code in [
            "print('{}')",
            """print('{"ok": 1}')""",
            """print('{"ok":true, "extra":0}')""",
            """print('{"ok":true, "ok":true}')""",
            """print('{"ok":true}', end='')""",
            "print('private' * 200000)",
            "print('private')",
            "raise SystemExit(1)",
        ]:
            with self.subTest(code=code), open_peer(process("input()\n" + code)) as peer:
                with self.assertRaises(WireError) as failure:
                    peer.reset()
                self.assertNotIn("private", str(failure.exception))
                self.assertFalse(peer.worker.is_alive())
                self.assertIsNotNone(peer.transport.child.returncode)
                with self.assertRaisesRegex(WireError, "closed"):
                    peer.reset()
        with (
            self.assertRaises(WireError),
            open_peer(
                {"type": "process", "argv": ["missing-executable-for-pactloop-test"]}
            ),
        ):
            self.fail("A missing executable must fail at startup")

    def test_timeout_while_writing_reaps_process(self):
        code = """import time; input(); print('{"ok":true}'); time.sleep(40)"""
        with open_peer(process(code, timeout=1)) as peer:
            peer.reset()
            with self.assertRaisesRegex(WireError, "timed out"):
                peer.act({"body": "x" * (MAX_BYTES - 512)})
            self.assertFalse(peer.worker.is_alive())
            self.assertIsNotNone(peer.transport.child.returncode)

    def test_sample_checks_session_before_call(self):
        agent = Agent(lambda view: view)
        sid = "f" * 32
        msg = {"op": "act", "session": sid, "view": {"test": 1}}
        with self.assertRaises(ValueError):
            agent.reply(encode(msg))
        agent.reply(encode({"op": "reset", "session": sid}))
        self.assertEqual(decode(agent.reply(encode(msg))), msg["view"])
        with self.assertRaises(ValueError):
            agent.reply(encode(msg | {"case": 1}))

    def test_documented_frames(self):
        doc = Path(__file__).resolve().parents[1] / "docs" / "wire.md"
        frames = re.findall(rb"```json\s+(.+?)```", doc.read_bytes(), re.DOTALL)
        spec, reset, ack, act, decision = map(decode, frames)
        peer = spec["agents"][0]
        validate({key: val for key, val in peer.items() if key != "label"})
        agent = Agent("ledger")
        self.assertEqual(decode(agent.reply(encode(reset))), ack)
        self.assertEqual(decode(agent.reply(encode(act))), decision)
        seen = []

        def capture(view):
            if view["phase"] == "prepare":
                seen.append(view)
            return decode(agent.reply(encode(act | {"view": view})))

        play(
            "message",
            {"left": "10", "right": "00"},
            ("right", "a", "yes"),
            capture,
            "ledger",
        )
        self.assertEqual(seen, [act["view"]])

    def test_real_process_http_and_offline_replay(self):
        spec = {
            "type": "process",
            "argv": [sys.executable, "-u", "-m", "examples.wire_peer"],
        }
        with serving(make_server()) as http, open_peer(spec) as a, open_peer(http) as b:
            for i, case in enumerate(cases(["message"])):
                a.reset()
                b.reset()
                left, right = (a, b) if i % 2 else (b, a)
                row = play(*case, left, right, language="zh")
                self.assertEqual(row["metrics"]["complete"], 1)
                self.assertEqual(replay(row), row)
            self.assertEqual(i + 1, 128)

    def test_http_failures_are_terminal_and_never_redirect(self):
        paths = []

        class BadServer(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                paths.append(self.path)
                self.rfile.read(int(self.headers["Content-Length"]))
                body = b'{"ok":true}'
                if self.path == "/redirect":
                    self.send_response(307)
                    self.send_header("Location", "/other")
                else:
                    self.send_response(200)
                if self.path == "/truncated":
                    self.send_header("Content-Length", str(len(body) + 1))
                if self.path == "/excess":
                    self.send_header("Content-Length", str(MAX_BYTES + 1))
                if self.path == "/invalid":
                    body = b"private"
                if self.path != "/mime":
                    self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

        with serving(HTTPServer(("127.0.0.1", 0), BadServer)) as spec:
            base = spec["url"].removesuffix("agent")
            for bad in ("redirect", "truncated", "excess", "invalid", "mime"):
                with open_peer(spec | {"url": base + bad}) as peer:
                    with self.assertRaises(WireError) as failure:
                        peer.reset()
                    self.assertNotIn("private", str(failure.exception))
                    self.assertFalse(peer.worker.is_alive())
        self.assertEqual(paths, ["/redirect", "/truncated", "/excess", "/invalid", "/mime"])

    def test_slow_http_body_hits_whole_exchange_deadline(self):
        stopped = Event()

        class SlowServer(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                with suppress(OSError):
                    while not stopped.wait(0.025):
                        self.wfile.write(b" ")

        with serving(HTTPServer(("127.0.0.1", 0), SlowServer)) as spec:
            try:
                with open_peer(spec | {"timeout": 0.3}) as peer:
                    with self.assertRaises(WireError):
                        peer.reset()
                    self.assertFalse(peer.worker.is_alive())
            finally:
                stopped.set()
