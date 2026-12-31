"""Run a trusted dispatch policy over standard streams or a loopback endpoint."""

import argparse
import re
import sys
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, HTTPServer

from pactloop.data import require
from pactloop.pact import resolve
from pactloop.wire import MAX_BYTES, decode, encode


class Agent:
    """The sample policy has no hidden state. Its memory travels in the view."""

    def __init__(self, policy):
        self.policy = resolve(policy)
        self.sessions = OrderedDict()

    def reply(self, data):
        request = decode(data)
        key = request.get("session")
        require(type(key) is str and re.fullmatch("[0-9a-f]{32}", key), "Missing session")
        if request.get("op") == "reset":
            require(request.keys() == {"op", "session"}, "Malformed reset")
            # Keep only recent session IDs, never private notes or results.
            self.sessions[key] = None
            self.sessions.move_to_end(key)
            if len(self.sessions) > 256:
                self.sessions.popitem(last=False)
            return encode({"ok": True})
        require(
            request.keys() == {"op", "session", "view"}
            and request["op"] == "act"
            and type(request["view"]) is dict
            and key in self.sessions,
            "Send a reset before each history",
        )
        self.sessions.move_to_end(key)
        return encode(self.policy(request["view"]))


def make_server(port=0, policy="ledger"):
    """Return a local HTTP server. Dispatch is sequential in this example."""
    agent = Agent(policy)

    class Handler(BaseHTTPRequestHandler):
        timeout = 10

        def log_message(self, *args):
            pass

        def do_POST(self):
            try:
                size = int(self.headers["Content-Length"])
                require(
                    self.path == "/agent"
                    and self.headers.get_content_type() == "application/json"
                    and 0 < size <= MAX_BYTES,
                    "Invalid request",
                )
                data = self.rfile.read(size)
                require(len(data) == size, "Incomplete request")
                body = agent.reply(data)
            except Exception:
                self.send_error(400, "Invalid request or policy failure")
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return HTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", default="ledger", help="Built-in or module:function")
    parser.add_argument("--port", type=int, help="Use HTTP instead of JSON lines")
    args = parser.parse_args()
    if args.port is not None:
        with make_server(args.port, args.policy) as server:
            print(f"http://127.0.0.1:{server.server_port}/agent", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                return
    else:
        agent = Agent(args.policy)
        while line := sys.stdin.buffer.readline(MAX_BYTES + 2):
            if not line.endswith(b"\n"):
                raise SystemExit("Expected a complete JSON line")
            try:
                reply = agent.reply(line[:-1].removesuffix(b"\r"))
            except Exception:
                raise SystemExit("Invalid request or policy failure") from None
            sys.stdout.buffer.write(reply + b"\n")
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
