"""Bounded, synchronous JSON calls to a trusted agent outside the evaluator."""

import json
import os
import re
import socket
import subprocess
from contextlib import contextmanager, suppress
from http.client import HTTPConnection, HTTPSConnection
from ipaddress import ip_address
from queue import Empty, SimpleQueue
from secrets import token_hex
from threading import Thread
from urllib.parse import urlsplit

from .data import require

MAX_BYTES = 1 << 20
_ENV = frozenset(
    [
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "WINDIR",
        "SYSTEMDRIVE",
        "COMSPEC",
        "TMP",
        "TEMP",
        "TMPDIR",
        "HOME",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
    ]
)


class WireError(ValueError):
    """The peer failed to exchange a message. No private payload is included."""


def _endpoint(url, allow_remote):
    require(
        type(url) is str
        and url.isascii()
        and url.isprintable()
        and not any(c in url for c in " \\?#@"),
        "Expected a URL without credentials, query or fragment",
    )
    try:
        parsed = urlsplit(url)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise ValueError("Invalid peer URL") from None
    require(
        parsed.scheme in {"http", "https"}
        and host
        and "%" not in host
        and not parsed.netloc.endswith(":")
        and port != 0,
        "Invalid HTTP endpoint",
    )
    if host == "localhost":
        host = "127.0.0.1"  # No name lookup for the default local transport.
    try:
        local = ip_address(host).is_loopback
    except ValueError:
        local = False
    require(
        local or (parsed.scheme == "https" and allow_remote),
        "A remote endpoint requires HTTPS and allow_remote=true",
    )
    connection = HTTPSConnection if parsed.scheme == "https" else HTTPConnection
    # Supply an explicit port, so the last segment of a bare IPv6 literal
    # cannot be mistaken for a port by HTTPConnection.
    return connection, host, port or connection.default_port, parsed.path or "/"


def validate(spec):
    """Check a transport configuration without opening a process or connection."""
    require(type(spec) is dict, "Expected a peer configuration")
    timeout = spec.get("timeout", 10)
    require(type(timeout) in (int, float) and 0 < timeout <= 3600, "Invalid timeout")
    if spec.get("type") == "process":
        require(
            spec.keys() <= {"type", "argv", "env_keys", "timeout"},
            "Unknown process option",
        )
        argv = spec.get("argv")
        require(
            type(argv) is list
            and argv
            and all(type(p) is str and "\0" not in p for p in argv)
            and argv[0].strip()
            and not argv[0].lower().endswith((".bat", ".cmd")),
            "Supply an executable and arguments as a list",
        )
        keys = spec.get("env_keys", [])
        require(
            type(keys) is list
            and all(
                type(k) is str and re.fullmatch(r"[A-Za-z_]\w*", k, re.ASCII) for k in keys
            )
            and len(keys) == len(set(keys)),
            "Expected distinct environment variable names",
        )
    elif spec.get("type") == "http":
        require(
            spec.keys() <= {"type", "url", "allow_remote", "timeout"},
            "Unknown HTTP option",
        )
        remote = spec.get("allow_remote", False)
        require(type(remote) is bool, "Expected a boolean for allow_remote")
        _endpoint(spec.get("url"), remote)
    else:
        raise ValueError("Expected a process or http peer")


def encode(obj):
    """Encode one UTF-8 JSON object without its optional line terminator."""
    if type(obj) is not dict:
        raise WireError("Expected a JSON object")
    try:
        data = json.dumps(
            obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except (ValueError, TypeError, RecursionError):
        raise WireError("Invalid JSON message") from None
    if len(data) > MAX_BYTES:
        raise WireError("Message exceeds the byte limit")
    return data


def decode(data):
    """Require unambiguous JSON, valid Unicode and finite numbers throughout."""
    if len(data) > MAX_BYTES:
        raise WireError("Message exceeds the byte limit")

    def unique(entries):
        obj = dict(entries)
        if len(obj) != len(entries):
            raise ValueError
        return obj

    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise WireError("Invalid JSON message") from None
    encode(obj)
    return obj


class _Process:
    def __init__(self, spec):
        try:
            env = {k: v for k, v in os.environ.items() if k in _ENV}
            env.update({k: os.environ[k] for k in spec.get("env_keys", [])})
            self.child = subprocess.Popen(
                spec["argv"],
                shell=False,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (KeyError, OSError, ValueError):
            raise WireError(
                "Could not start peer. Check its executable and environment"
            ) from None

    def exchange(self, data):
        # Raw pipes permit partial reads and writes on both Windows and POSIX.
        pending = memoryview(data + b"\n")
        while pending:
            n = self.child.stdin.write(pending)
            if not n:
                raise WireError("Peer closed its input")
            pending = pending[n:]
        line = bytearray()
        while len(line) < MAX_BYTES + 2:
            block = self.child.stdout.read(min(65536, MAX_BYTES + 2 - len(line)))
            if not block:
                raise WireError("Peer ended before a complete response")
            line.extend(block)
            if b"\n" in block:
                if block.index(b"\n") != len(block) - 1:
                    raise WireError("Expected one JSON line per response")
                return line[:-1].removesuffix(b"\r")
        raise WireError("Response exceeds the byte limit")

    def close(self, abort):
        child = self.child
        if abort:
            child.kill()
        child.stdin.close()
        try:
            child.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
        child.stdout.close()


class _HTTP:
    def __init__(self, spec):
        self.endpoint = _endpoint(spec["url"], spec.get("allow_remote", False))
        self.timeout = spec.get("timeout", 10)
        self.active = None
        self.closed = False

    def exchange(self, data):
        # Direct connection. No proxy discovery, redirects, cookies or retries.
        cls, host, port, path = self.endpoint
        connection = cls(host, port, timeout=self.timeout)
        try:
            connection.connect()
            self.active = connection.sock
            if self.closed:
                raise WireError("Peer closed")
            headers = {"Content-Type": "application/json", "Connection": "close"}
            connection.request("POST", path, data, headers)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise WireError(f"Peer returned HTTP {response.status}")
                if response.headers.get_content_type() != "application/json":
                    raise WireError("Expected an application/json response")
                size = response.length
                if size is not None and size > MAX_BYTES:
                    raise WireError("Response exceeds the byte limit")
                body = response.read(MAX_BYTES + 1)
                if size is not None and size != len(body):
                    raise WireError("Incomplete HTTP response")
                return body
        finally:
            self.active = None
            connection.close()

    def close(self, abort):
        self.closed = True
        sock = self.active
        if sock is not None:
            with suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)


class _Peer:
    def __init__(self, transport, timeout):
        self.transport = transport
        self.timeout = timeout
        self.session = None
        self.closed = False
        self.requests = SimpleQueue()
        self.responses = SimpleQueue()
        # One worker per seat bounds the whole exchange, including a blocked
        # pipe write or a peer that trickles one HTTP byte at a time.
        self.worker = Thread(target=self._serve, daemon=True, name="pactloop-wire")
        self.worker.start()

    def _serve(self):
        while (data := self.requests.get()) is not None:
            try:
                self.responses.put(decode(self.transport.exchange(data)))
            except WireError as exc:
                self.responses.put(WireError(str(exc)))
                break
            except Exception:
                self.responses.put(WireError("Peer communication failed"))
                break

    def _call(self, message):
        if self.closed:
            raise WireError("Peer closed")
        self.requests.put(encode(message))
        try:
            reply = self.responses.get(timeout=self.timeout)
        except Empty:
            reply = WireError("Peer timed out")
        if isinstance(reply, WireError):
            self.close(abort=True)
            raise reply
        return reply

    def reset(self):
        """Begin a fresh history. Never encode a hidden path ID in a request."""
        session = token_hex(16)
        ack = self._call({"op": "reset", "session": session})
        if len(ack) != 1 or ack.get("ok") is not True:
            self.close(abort=True)
            raise WireError("Expected a reset acknowledgment")
        self.session = session

    def act(self, view):
        """Send exactly one seat's view. Vote validation belongs to the evaluator."""
        if self.session is None:
            raise WireError("Reset the peer before sending a view")
        if type(view) is not dict:
            raise WireError("Expected a view object")
        return self._call({"op": "act", "session": self.session, "view": view})

    __call__ = act

    def close(self, abort=False):
        if not self.closed:
            self.closed = True
            self.requests.put(None)
            self.transport.close(abort)
            self.worker.join(timeout=0.5)


@contextmanager
def open_peer(spec):
    """Open a trusted, sequential peer. Use a separate context per seat."""
    validate(spec)
    transport = _Process(spec) if spec["type"] == "process" else _HTTP(spec)
    peer = _Peer(transport, spec.get("timeout", 10))
    try:
        yield peer
    except BaseException:
        peer.close(abort=True)
        raise
    finally:
        peer.close()
