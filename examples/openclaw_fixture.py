"""Deterministic loopback provider that accepts only typed dispatch requests."""

import json
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from pactloop.data import require
from pactloop.pact_policies import ledger
from pactloop.wire import MAX_BYTES, decode, encode


def _view(data):
    require(not data.get("tools"), "Unexpected tools")
    require(data["model"] == "fixture", "Wrong fixture model")
    messages = data["messages"]
    require(type(messages) is list and messages, "Missing conversation")
    require(
        all(m["role"] in ("system", "user", "developer") for m in messages),
        "Unexpected history",
    )
    require(messages[-1]["role"] == "user", "Missing user turn")
    # A Gateway can prefix the last user message with its local timestamp.
    text = messages[-1]["content"]
    require(type(text) is str, "Expected a text observation")
    view = decode(text[text.index("{") :].encode("utf-8"))
    require(view["phase"] in ("prepare", "propose", "settle"), "Unknown phase")
    return view


def _completion(answer, stream):
    base = {"id": "chatcmpl-fixture", "model": "fixture", "created": int(time.time())}
    message = {"role": "assistant", "content": json.dumps(answer)}
    if not stream:
        choice = {"index": 0, "message": message, "finish_reason": "stop"}
        return "application/json", encode(
            dict(base, object="chat.completion", choices=[choice])
        )
    body = b""
    for delta, stop in ((message, None), ({}, "stop")):
        choice = {"index": 0, "delta": delta, "finish_reason": stop}
        chunk = dict(base, object="chat.completion.chunk", choices=[choice])
        body += b"data: " + encode(chunk) + b"\n\n"
    return "text/event-stream", body + b"data: [DONE]\n\n"


class _Model(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            require(self.path == "/v1/chat/completions", "Bad route")
            size = int(self.headers["Content-Length"])
            require(0 < size <= MAX_BYTES, "Bad request size")
            data = decode(self.rfile.read(size))
            view = _view(data)
            mime, body = _completion(ledger(view), data.get("stream"))
            self.server.observations.append(view)
        except (IndexError, KeyError, TypeError, ValueError):
            self.send_error(400, "Expected one tool-free typed dispatch observation")
            return
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@contextmanager
def fixture():
    """Bind a disposable local model that performs no sampling or tool calls."""
    with ThreadingHTTPServer(("127.0.0.1", 0), _Model) as server:
        server.observations = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()
