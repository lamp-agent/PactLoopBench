"""A2A 1.0 JSON-RPC transport for one sequential, local policy worker."""

import asyncio
import socket
from contextlib import asynccontextmanager
from secrets import token_hex

import httpx
import uvicorn
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    GetTaskRequest,
    Message,
    Part,
    Role,
    SendMessageRequest,
    Task,
    TaskState,
    TaskStatus,
)
from google.protobuf.json_format import MessageToDict
from starlette.applications import Starlette
from starlette.responses import Response

from pactloop.data import require

MEDIA = "application/json"
SKILL = "pactloop-live"
WAITING = TaskState.TASK_STATE_INPUT_REQUIRED
DONE = TaskState.TASK_STATE_COMPLETED


def part(data):
    return Part(data={"struct_value": data}, media_type=MEDIA)


def read(item):
    require(
        len(item.parts) == 1
        and item.parts[0].media_type == MEDIA
        and item.parts[0].HasField("data"),
        "Expected one JSON data part",
    )
    data = MessageToDict(item.parts[0].data)
    require(type(data) is dict, "Expected JSON object")
    return data


class Policy(AgentExecutor):
    def __init__(self, decide):
        self.decide = decide

    async def execute(self, context, event_queue):
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        task = context.current_task
        prior = None
        require(context.message.role == Role.ROLE_USER, "Expected user role")
        if task is None:
            await event_queue.enqueue_event(
                Task(
                    id=context.task_id,
                    context_id=context.context_id,
                    status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
                    history=[context.message],
                )
            )
        else:
            require(task.status.state == WAITING, "Unexpected task state")
            prior = read(task.status.message)
        await updater.start_work()
        result = self.decide(prior, read(context.message))
        if result["phase"] == "settle":
            await updater.add_artifact([part(result)], name="votes", last_chunk=True)
            await updater.complete()
        else:
            await updater.requires_input(updater.new_agent_message(parts=[part(result)]))

    async def cancel(self, context, event_queue):
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()


class SeatStore(InMemoryTaskStore):
    """Each worker handles one conversation at a time."""

    last = None

    async def save(self, task, context):
        if self.last and task.id != self.last:
            await self.delete(self.last, context)
        await super().save(task, context)
        self.last = task.id


def service(base, decide, ticket):
    card = AgentCard(
        name="Dispatch seat",
        description="One user's private permission ledger",
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=base + "/rpc", protocol_binding="JSONRPC", protocol_version="1.0"
            )
        ],
        capabilities=AgentCapabilities(),
        default_input_modes=[MEDIA],
        default_output_modes=[MEDIA],
        skills=[
            AgentSkill(
                id=SKILL, name="Dispatch", description="Apply one update", tags=["votes"]
            )
        ],
    )
    handler = DefaultRequestHandler(Policy(decide), SeatStore(), card)
    app = Starlette(
        routes=create_agent_card_routes(card) + create_jsonrpc_routes(handler, "/rpc")
    )

    async def local(scope, receive, send):
        # Other processes on the same machine should not read the task history.
        if (b"x-pactloop-seat", ticket.encode("ascii")) not in scope["headers"]:
            await Response(status_code=403)(scope, receive, send)
            return
        await app(scope, receive, send)

    return local


async def exchange(client, ids, data):
    message = Message(message_id=token_hex(16), role=Role.ROLE_USER, parts=[part(data)])
    if ids is not None:
        message.task_id, message.context_id = ids
    events = [e async for e in client.send_message(SendMessageRequest(message=message))]
    require(len(events) == 1 and events[0].HasField("task"), "Expected one task")
    task = events[0].task
    pair = task.id, task.context_id
    require(all(pair) and (ids is None or pair == ids), "Task identity changed")
    if data["phase"] != "settle":
        reply = task.status.message
        require(
            task.status.state == WAITING
            and reply.role == Role.ROLE_AGENT
            and (reply.task_id, reply.context_id) == pair,
            "Expected an agent request for more input",
        )
        return pair, read(reply)
    require(
        task.status.state == DONE
        and len(task.artifacts) == 1
        and task.artifacts[0].name == "votes",
        "No final vote",
    )
    stored = await client.get_task(GetTaskRequest(id=task.id, history_length=0))
    require(
        (stored.id, stored.context_id) == pair
        and stored.status.state == DONE
        and stored.artifacts == task.artifacts,
        "Stored decision differs",
    )
    return pair, read(stored.artifacts[0])


@asynccontextmanager
async def local_exchange(decide):
    """Discover the card and call the agent over a real, ephemeral local socket."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{listener.getsockname()[1]}"
        ticket = token_hex(32)
        config = uvicorn.Config(
            service(base, decide, ticket),
            access_log=False,
            log_level="error",
            lifespan="off",
            ws="none",
            proxy_headers=False,
        )
        server = uvicorn.Server(config)
        job = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            while not server.started:
                if job.done():
                    await job
                    raise RuntimeError("Local service stopped")
                await asyncio.sleep(0.01)
            async with httpx.AsyncClient(
                headers={"X-PactLoop-Seat": ticket},
                trust_env=False,
                follow_redirects=False,
                timeout=10,
            ) as http:
                card = await A2ACardResolver(http, base).get_agent_card()
                interfaces = card.supported_interfaces
                require(
                    len(interfaces) == 1
                    and interfaces[0].url == base + "/rpc"
                    and interfaces[0].protocol_binding == "JSONRPC"
                    and interfaces[0].protocol_version == "1.0"
                    and [s.id for s in card.skills] == [SKILL],
                    "Unexpected local agent card",
                )
                client = await create_client(
                    card, client_config=ClientConfig(httpx_client=http, streaming=False)
                )
                try:
                    yield lambda ids, data: exchange(client, ids, data)
                finally:
                    await client.close()
        finally:
            server.should_exit = True
            await job
