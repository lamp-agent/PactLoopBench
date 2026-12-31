"""Exercise a disposable OpenClaw Gateway using one local Chat Completions provider."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from secrets import token_hex

from pactloop import live, pact
from pactloop.chat import ChatPeer
from pactloop.data import digest, require

HOST = "127.0.0.1"
VERSION = "2026.12.24"


def _config(home, port, provider_port, model):
    require(type(provider_port) is int and 0 < provider_port < 65536, "Bad provider port")
    require(
        isinstance(model, str)
        and model.strip()
        and model.isprintable()
        and "$" not in model,
        "Bad local model ID",
    )
    provider = {
        "baseUrl": f"http://{HOST}:{provider_port}/v1",
        "api": "openai-completions",
        "apiKey": "local",
        "models": [
            {
                "id": model,
                "name": "Local dispatch model",
                "reasoning": False,
                "input": ["text"],
                "contextWindow": 65536,
                "maxTokens": 1024,
            }
        ],
    }
    defaults = {
        "workspace": str(home / "workspace"),
        "skipBootstrap": True,
        "heartbeat": {"every": "0m"},
        "model": {"primary": f"localdispatch/{model}"},
        "memorySearch": {"enabled": False},
    }
    return {
        "gateway": {
            "mode": "local",
            "bind": "loopback",
            "port": port,
            "auth": {"mode": "token"},
            "controlUi": {"enabled": False},
            "http": {"endpoints": {"chatCompletions": {"enabled": True}}},
        },
        "agents": {"defaults": defaults},
        "models": {"mode": "replace", "providers": {"localdispatch": provider}},
        "tools": {
            "profile": "minimal",
            "deny": ["*"],
            "toolSearch": False,
            "elevated": {"enabled": False},
        },
        "plugins": {"enabled": False, "slots": {"memory": "none"}},
        "browser": {"enabled": False},
        "cron": {"enabled": False},
        "update": {"checkOnStart": False},
        "logging": {"file": str(home / "gateway.log")},
    }


def _environment(home, node, token):
    # Avoid loading the caller's model settings, channel accounts or CLI profile.
    keep = ("SYSTEMROOT", "COMSPEC", "WINDIR", "SYSTEMDRIVE", "PATHEXT", "LANG")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    paths = (
        "HOME USERPROFILE OPENCLAW_HOME TEMP TMP TMPDIR APPDATA LOCALAPPDATA "
        "XDG_STATE_HOME XDG_CONFIG_HOME XDG_CACHE_HOME"
    )
    env.update(dict.fromkeys(paths.split(), str(home)))
    env.update(
        PATH=str(Path(node).parent) + os.pathsep + os.defpath,
        OPENCLAW_STATE_DIR=str(home / "state"),
        OPENCLAW_CONFIG_PATH=str(home / "openclaw.json"),
        OPENCLAW_GATEWAY_TOKEN=token,
        OPENCLAW_SKIP_CHANNELS="1",
        OPENCLAW_DISABLE_BONJOUR="1",
        OPENCLAW_NO_AUTO_UPDATE="1",
        OPENCLAW_OFFLINE="1",
        OPENCLAW_ALLOW_MULTI_GATEWAY="1",
        OPENCLAW_NO_RESPAWN="1",
        OPENCLAW_SKIP_CANVAS_HOST="1",
        OPENCLAW_LOAD_SHELL_ENV="0",
        NODE_DISABLE_COMPILE_CACHE="1",
    )
    return env


def _ready(process, port, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                "OpenClaw exited at startup. Check the Node and Gateway versions."
            )
        client = HTTPConnection(HOST, port, timeout=1)
        try:
            client.request("GET", "/readyz")
            response = client.getresponse()
            if response.status == 200 and json.loads(response.read(65536)).get("ready"):
                return
        except (HTTPException, OSError, ValueError):
            pass
        finally:
            client.close()
        time.sleep(0.5)
    raise TimeoutError("OpenClaw did not become ready")


@contextmanager
def gateway(entry, provider_port, model="fixture", *, startup_timeout=300):
    """Yield a chat peer backed by a fresh, loopback-only foreground Gateway."""
    entry = Path(entry).resolve(strict=True)
    package = json.loads(entry.with_name("package.json").read_bytes())
    require(
        entry.name == "openclaw.mjs"
        and package["name"] == "openclaw"
        and package["version"] == VERSION,
        f"Expected the OpenClaw {VERSION} entry point",
    )
    node = shutil.which("node")
    require(node is not None, "Node is required to run OpenClaw")
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="pact-") as folder:
        home = Path(folder).resolve()
        config = _config(home, port, provider_port, model)
        (home / "openclaw.json").write_text(json.dumps(config), encoding="utf-8")
        token = token_hex(32)
        process = subprocess.Popen(
            [node, str(entry), "gateway", "run"],
            env=_environment(home, node, token),
            cwd=home,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            _ready(process, port, startup_timeout)
            yield ChatPeer(
                {
                    "type": "chat",
                    "url": f"http://{HOST}:{port}/v1/chat/completions",
                    "model": "openclaw/default",
                    "timeout": 180,
                    "format": "plain",
                },
                token=token,
            )
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def exercise(peer):
    """Swap seats between two unrelated sessions, with no hidden chat history."""
    rows = []
    for language, seat, initial, update in (
        ("zh", "left", ("01", "11"), ("right", "a", "yes")),
        ("en", "right", ("11", "10"), ("right", "b", "yes")),
    ):
        peer.reset()
        row = pact.play(
            "message",
            dict(zip(("left", "right"), initial, strict=True)),
            update,
            language=language,
            **{"left": "ledger", "right": "ledger", seat: peer},
        )
        pact.replay(row)
        require(peer.calls == 3, "Expected one call per dispatch phase")
        rows.append(row)
    return rows


def _live_check(peer, provider):
    provider.observations.clear()
    peer.label = "openclaw-fixture"
    record = live.run([peer, "ledger"], domain="message", language="zh")
    live.verify(record)
    expected = live.run(domain="message", language="zh")
    require(record["paths"] == expected["paths"], "Gateway changed a decision")
    # Dispatch observes the sender then the recipient at each phase.
    received = [digest(view) for view in provider.observations]
    require(received == record["observations"][::2], "Changed sender observations")
    return record


def main():
    from .openclaw_fixture import fixture

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--entry", type=Path, required=True, help="Installed openclaw.mjs")
    cli.add_argument(
        "--live-out",
        type=Path,
        help="Also verify all 128 message histories and save a fresh live record",
    )
    args = cli.parse_args()
    if args.live_out and args.live_out.exists():
        cli.error("Choose a new --live-out path")
    with fixture() as provider, gateway(args.entry, provider.server_port) as peer:
        rows = exercise(peer)
        require(len(provider.observations) == 6, "Expected six provider requests")
        require(all(row["metrics"]["complete"] for row in rows), "Unexpected result")
        print(
            json.dumps(
                {
                    "gateway": VERSION,
                    "calls": 6,
                    "effects": [r["service"]["effects"] for r in rows],
                }
            )
        )
        if args.live_out:
            from pactloop.pact_cli import save

            record = _live_check(peer, provider)
            save(args.live_out, record)
            print(json.dumps(record["summary"]["all"]))


if __name__ == "__main__":
    main()
