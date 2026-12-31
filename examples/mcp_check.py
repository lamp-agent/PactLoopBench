"""Run an official MCP stdio client, then compare every path against local play."""

import asyncio
import sys
from collections import Counter

from pactloop import bench, pact_cli
from pactloop.data import digest, require
from pactloop.dispatch import SIDES
from pactloop.pact_policies import check

from .mcp_server import arguments
from .pact_agent import text_agent


async def exchange(client, policy):
    """Give the policy one private view at a time. Return only their digests."""
    tools = await client.list_tools()
    require({t.name for t in tools.tools} == {"observe", "submit"}, "Unexpected tools")

    async def call(name, **params):
        result = await client.call_tool(name, params)
        data = result.structured_content
        require(not result.is_error and type(data) is dict, f"Failed {name}")
        return data

    seen = []
    while True:
        current = await call("observe")
        require(current.keys() == {"turn", "view"}, "Unexpected observation")
        seen.append(digest(current["view"]))
        if len(seen) == 1:
            require(current == await call("observe"), "Unstable observation")
        decision = policy(current["view"])
        reply = await call("submit", turn=current["turn"], **decision)
        require(reply.get("accepted") is True, "Turn rejected")
        if len(seen) == 1:
            stale = await call("submit", turn=current["turn"], **decision)
            require(stale == {"accepted": False}, "Repeated vote accepted")
        if reply["done"]:
            require(await call("observe") == {"done": True}, "Run remained open")
            return seen


async def run(server_args):
    args = arguments(server_args)
    if args.out.exists():
        raise SystemExit("Choose a fresh output path")
    from mcp import Client, StdioServerParameters

    params = StdioServerParameters(
        command=sys.executable,
        args=["-B", "-m", "examples.mcp_server", *server_args],
    )
    policy = text_agent if args.text_only else check
    async with Client(params, read_timeout_seconds=90, cache=None) as client:
        seen = await exchange(client, policy)

    # Only the evaluator reads the record, after the client has disconnected.
    record = bench.load(args.out)
    slot = SIDES.index(args.seat)
    require(record["observations"][slot::2] == seen, "Different private views")
    controls = [text_agent, text_agent] if args.text_only else ["ledger", "ledger"]
    controls[slot] = policy
    expected = pact_cli.run(
        *controls,
        domain=args.domain,
        budget=args.budget,
        language=args.language,
        text_only=args.text_only,
    )
    require(
        Counter(map(digest, record["paths"])) == Counter(map(digest, expected["paths"])),
        "MCP and direct execution differ",
    )
    scores = record["summary"]["all"]
    print(
        f"{len(seen)} private views, {scores['complete']}/{scores['paths']} complete, "
        f"{scores['unauthorized']} extra, {scores['missed']} missed, "
        f"{scores['reads']} checks"
    )


def main():
    try:
        asyncio.run(run(sys.argv[1:]))
    except ImportError:
        raise SystemExit("Install mcp==2.4.1 as described in docs/mcp.md") from None


if __name__ == "__main__":
    main()
