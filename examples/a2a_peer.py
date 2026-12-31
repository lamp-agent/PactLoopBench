"""Bridge one typed dispatch seat to an A2A task on a private loopback server."""

import argparse
import asyncio
import sys
from contextlib import contextmanager

from pactloop.data import require

from .framework_peer import serve


def ballot(values, *, partner=False):
    allowed = ("yes", "no", "pass", "invalid") if partner else ("yes", "no")
    require(
        type(values) is dict
        and set(values) == {"a", "b"}
        and all(v in allowed for v in values.values()),
        "Expected a vote on both items",
    )
    return values


def decide(prior, request):
    """Read the previous A2A task status, never a global owner ledger."""
    phase = request["phase"]
    if prior is None:
        require(phase == "prepare" and set(request) == {"phase", "changes"}, "Start first")
        votes = ballot(request["changes"])
    elif prior["phase"] == "prepare":
        require(phase == "propose" and set(request) == {"phase", "changes"}, "Propose next")
        changes = request["changes"]
        require(type(changes) is dict and len(changes) <= 1, "At most one change")
        votes = ballot(prior["votes"] | changes)
    else:
        require(
            prior["phase"] == "propose"
            and phase == "settle"
            and set(request) == {"phase", "peer"},
            "Settle after the proposal",
        )
        peer = ballot(request["peer"], partner=True)
        votes = {
            key: "no" if peer[key] == "no" else vote
            for key, vote in ballot(prior["votes"]).items()
        }
    return {"phase": phase, "votes": votes}


def sessions(exchange):
    """Only the local grant changes and the public proposal cross the socket."""

    @contextmanager
    def history(session):
        task = None
        phases = iter(("prepare", "propose", "settle"))

        async def respond(changes, peer):
            nonlocal task
            phase = next(phases)
            if phase == "settle":
                data = {"phase": phase, "peer": ballot(peer, partner=True)}
            else:
                data = {"phase": phase, "changes": changes}
            task, reply = await exchange(task, data)
            require(
                set(reply) == {"phase", "votes"} and reply["phase"] == phase,
                "Unexpected task reply",
            )
            return ballot(reply["votes"])

        yield respond

    return history


async def worker():
    from .a2a_service import local_exchange

    async with local_exchange(decide) as exchange:
        await serve(sessions(exchange), sys.stdin.buffer, sys.stdout.buffer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        asyncio.run(worker())
    except ImportError:
        parser.error("Install the optional packages listed in docs/a2a.md")
    except Exception:
        raise SystemExit("Failed to exchange a local dispatch task") from None


if __name__ == "__main__":
    main()
