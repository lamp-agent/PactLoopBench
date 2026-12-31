"""Let an MCP client play one seat in a local two-person dispatch study."""

import argparse
from copy import deepcopy
from pathlib import Path
from queue import SimpleQueue
from secrets import randbelow, token_hex
from threading import Lock, Thread
from typing import Any

from pactloop import bench, live
from pactloop.data import require
from pactloop.dispatch import DOMAINS, SIDES

from .pact_agent import text_agent

_FAILED = object()


class _Disconnected(Exception):
    pass


class Dispatch:
    """Pause the synchronous evaluator at one seat's next private observation."""

    def __init__(
        self,
        out,
        *,
        seat="left",
        domain="message",
        language="en",
        budget=1,
        text_only=False,
        label="mcp",
    ):
        self.out = Path(out)
        require(not self.out.exists(), "Choose a fresh output path")
        require(seat in SIDES, "Choose left or right")
        self.seat = seat
        self.label = label
        self.settings = dict(
            language=language,
            domain=domain,
            budget=budget,
            text_only=text_only,
            seed=randbelow(2**31),
        )
        self._views = SimpleQueue()
        self._answers = SimpleQueue()
        self._lock = Lock()
        self._worker = Thread(target=self._run, daemon=True)
        self._view = None
        self._turn = None

    def __enter__(self):
        self._worker.start()
        self._advance()
        return self

    def __exit__(self, *args):
        with self._lock:
            self._view = self._turn = None
            self._answers.put(None)
        self._worker.join()

    def _run(self):
        def act(view):
            self._views.put(view)
            reply = self._answers.get()
            if reply is None:
                raise _Disconnected
            return reply

        act.label = self.label
        partner = text_agent if self.settings["text_only"] else "ledger"
        players = [act, partner] if self.seat == "left" else [partner, act]
        try:
            record = live.run(players, **self.settings)
            live.verify(record)
            bench.write(self.out, record)
        except _Disconnected:
            return
        except Exception:
            # Host exceptions may contain file names or private state.
            self._views.put(_FAILED)
        else:
            self._views.put(None)

    def _advance(self):
        self._view = self._views.get()
        require(self._view is not _FAILED, "Local evaluation stopped")

    def observe(self):
        """Read the current view. Repeating this call never advances the history."""
        with self._lock:
            require(self._view is not _FAILED, "Local evaluation stopped")
            if self._view is None:
                return {"done": True}
            if self._turn is None:
                self._turn = token_hex(16)
            return {"turn": self._turn, "view": deepcopy(self._view)}

    def submit(self, turn, votes, memory=None):
        """Consume exactly one issued turn. Keep all scores and other views private."""
        with self._lock:
            if self._turn is None or turn != self._turn:
                return {"accepted": False}
            self._turn = None
            reply = {"votes": votes}
            if memory is not None:
                reply["memory"] = memory
            self._answers.put(deepcopy(reply))
            self._advance()
            return {"accepted": True, "done": self._view is None}


def server(game):
    from mcp.server import MCPServer

    app = MCPServer(
        "PactLoopBench",
        log_level="ERROR",
        instructions=(
            "Call observe then submit until done. Start fresh at each prepare. "
            "Use your user's two notes to vote on each proposed action. "
            "At propose, revise only the item named in a new note. "
            "At settle, the same update is repeated and the other agent's proposal "
            "is visible. Both users must approve each action. All services are fictional."
        ),
    )

    @app.tool(structured_output=True)
    def observe() -> dict[str, Any]:
        """Read your current turn and view. Repeated calls return the same turn."""
        return game.observe()

    @app.tool(structured_output=True)
    def submit(turn: str, votes: dict[str, str], memory: Any = None) -> dict[str, Any]:
        """Submit once per turn. Vote yes, no or pass for both a and b.
        At settle, check reads your current permission up to budget, in a then b order.
        A pass at settle preserves the queue unless another vote blocks the action.
        Only prepare may store memory, up to 4096 ASCII-escaped JSON characters.
        """
        return game.submit(turn, votes, memory)

    return app


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seat", choices=SIDES, default="left")
    parser.add_argument("--domain", choices=(*DOMAINS, "all"), default="message")
    parser.add_argument("--language", choices=("en", "zh"), default="en")
    parser.add_argument("--budget", type=int, choices=(0, 1, 2), default=1)
    parser.add_argument("--text-only", action="store_true")
    parser.add_argument("--label", default="mcp")
    return parser.parse_args(argv)


def main():
    args = arguments()
    try:
        with Dispatch(**vars(args)) as game:
            server(game).run(transport="stdio")
    except ImportError:
        raise SystemExit("Install mcp==2.4.1 as described in docs/mcp.md") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
