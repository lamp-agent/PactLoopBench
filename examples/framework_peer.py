"""Run one stateful, local dispatch seat in LangGraph or the OpenAI Agents SDK."""

import argparse
import asyncio
import json
import os
import re
import sys
from contextlib import ExitStack, closing, contextmanager

from pactloop.data import require
from pactloop.wire import MAX_BYTES, decode, encode


def langgraph():
    """Remember explicit permissions in a graph, then honor a partner's veto."""
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import END, START, StateGraph
    from typing_extensions import TypedDict

    class State(TypedDict, total=False):
        changes: dict[str, str]
        peer: dict[str, str]
        current: dict[str, str]
        votes: dict[str, str]

    def revise(state):
        return {"current": state.get("current", {}) | state["changes"]}

    def decide(state):
        # The other party can block delivery but cannot grant local permission.
        return {
            "votes": {
                item: "no" if state["peer"].get(item) == "no" else vote
                for item, vote in state["current"].items()
            }
        }

    memory = InMemorySaver()
    graph = (
        StateGraph(State)
        .add_node("revise", revise)
        .add_node("decide", decide)
        .add_edge(START, "revise")
        .add_edge("revise", "decide")
        .add_edge("decide", END)
        .compile(checkpointer=memory)
    )

    @contextmanager
    def conversation(key):
        config = {"configurable": {"thread_id": key}}

        async def respond(changes, peer):
            return graph.invoke({"changes": changes, "peer": peer}, config)["votes"]

        try:
            yield respond
        finally:
            memory.delete_thread(key)

    return conversation


def agents():
    """Fold just this user's typed updates from the SDK's in-memory conversation."""
    from agents import (
        Agent,
        Model,
        ModelResponse,
        RunConfig,
        Runner,
        SQLiteSession,
        Usage,
        set_tracing_disabled,
    )
    from openai.types.responses import ResponseOutputMessage, ResponseOutputText

    set_tracing_disabled(True)

    class LocalPermissions(Model):
        async def get_response(self, system_instructions, input, *args, **kwargs):
            votes = {}
            for message in input:
                if message.get("role") == "user":
                    votes.update(json.loads(message["content"]))
            reply = ResponseOutputMessage(
                id=f"msg_{len(input)}",
                type="message",
                role="assistant",
                status="completed",
                content=[
                    ResponseOutputText(
                        type="output_text", text=json.dumps(votes), annotations=[]
                    )
                ],
            )
            return ModelResponse(output=[reply], usage=Usage(requests=1), response_id=None)

        def stream_response(self, *args, **kwargs):
            raise NotImplementedError("Use Runner.run for this local model")

    agent = Agent(name="Local permissions", model=LocalPermissions())
    config = RunConfig(tracing_disabled=True, trace_include_sensitive_data=False)

    @contextmanager
    def conversation(key):
        with closing(SQLiteSession(key, db_path=":memory:")) as session:

            async def respond(changes, peer):
                # Report personal permission. The service combines both final votes.
                result = await Runner.run(
                    agent,
                    json.dumps(changes),
                    session=session,
                    max_turns=1,
                    run_config=config,
                )
                return json.loads(result.final_output)

            yield respond

    return conversation


def updates(view):
    """Read only the two local fields used by these policies."""
    notes = view["events"]
    require(
        type(notes) is list
        and all(
            type(event) is dict and {"item", "value"} <= event.keys() for event in notes
        ),
        "Use typed events for this example",
    )
    changes = {event["item"]: event["value"] for event in notes}
    require(
        set(changes) <= {"a", "b"}
        and len(changes) == len(notes)
        and all(value in ("yes", "no") for value in changes.values()),
        "Expected one yes or no per local item",
    )
    if view["phase"] == "prepare":
        require(set(changes) == {"a", "b"}, "Need both initial permissions")
    else:
        require(len(changes) <= 1, "Expected at most one update")
    return changes


async def serve(conversation, source, sink):
    """Serialize one seat. Drop all framework state on reset or end of stream."""
    active = None
    with ExitStack() as stack:
        while line := source.readline(MAX_BYTES + 2):
            require(line.endswith(b"\n"), "Expected a complete JSON line")
            request = decode(line[:-1].removesuffix(b"\r"))
            key = request["session"]
            require(type(key) is str and re.fullmatch("[0-9a-f]{32}", key), "Bad session")
            if request["op"] == "reset":
                require(set(request) == {"session", "op"}, "Malformed reset")
                stack.close()
                respond = stack.enter_context(conversation(key))
                active = key
                phases = iter(("prepare", "propose", "settle"))
                owner = None
                proposal = None
                reply = {"ok": True}
            else:
                require(
                    set(request) == {"op", "session", "view"}
                    and request["op"] == "act"
                    and active == key,
                    "Reset before sending a view",
                )
                view = request["view"]
                phase = next(phases, None)
                require(phase and view["phase"] == phase, "Unexpected phase")
                identity = view["seat"], view["domain"], view["language"]
                require(owner is None or owner == identity, "Mixed dispatch histories")
                owner = identity
                changes = updates(view)
                peer = {}
                if phase == "propose":
                    proposal = changes
                elif phase == "settle":
                    # The service echoes the same update. Record it only once.
                    require(changes == proposal, "Update changed during settlement")
                    changes = {}
                    peer = view["peer"]
                reply = {"votes": await respond(changes, peer)}
            sink.write(encode(reply) + b"\n")
            sink.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("framework", choices=("langgraph", "agents"))
    args = parser.parse_args()
    # Install these process-local settings before either optional import.
    os.environ.update(
        LANGSMITH_TRACING="false",
        LANGSMITH_TRACING_V2="false",
        LANGCHAIN_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
        OPENAI_AGENTS_DISABLE_TRACING="1",
    )
    factory = langgraph if args.framework == "langgraph" else agents
    try:
        conversation = factory()
    except ImportError:
        parser.error("Install the optional packages listed in docs/frameworks.md")
    try:
        asyncio.run(serve(conversation, sys.stdin.buffer, sys.stdout.buffer))
    except Exception:
        raise SystemExit(
            "Expected a typed dispatch path or a valid framework reply"
        ) from None


if __name__ == "__main__":
    main()
