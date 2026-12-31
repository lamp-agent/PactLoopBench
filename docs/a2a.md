# One A2A task per dispatch history

Run two local agents through the [A2A Python SDK](https://github.com/a2aproject/a2a-python).
Each seat has its own process, client, loopback service and in-memory task
store. Each service receives three messages about two private permissions.
The evaluator checks what happened to the calendar, booking or message
after the votes arrived.

## Run the example

From a source checkout in a fresh Python 3.12 environment, install the
optional [SDK with HTTP support](https://pypi.org/project/a2a-sdk/1.4.1/)
and Uvicorn. Python 3.10 users can substitute `uvicorn==0.54.0`.

```sh
python -m pip install "a2a-sdk[http-server]==1.4.1" uvicorn==0.58.0
python -m examples.a2a_check --out runs/a2a-check.json
python -m pactloop.cli verify runs/a2a-check.json
```

Expect **128/128** message histories. For all three services and Chinese
instructions, run `python -m examples.a2a_check --domain all --language zh`.
The [check](../examples/a2a_check.py) compares each vote, queue and final
effect with a local reference policy. It accounts for one difference in
state storage. The reference returns vetoes to the evaluator. An A2A
worker keeps its permissions in task status instead. Verification of a
saved record uses only the standard library.

## How the messages work

The [bridge](../examples/a2a_peer.py) accepts the same
[session protocol](wire.md) as other local processes. The
[service](../examples/a2a_service.py) publishes an Agent Card at
`/.well-known/agent-card.json`. The client discovers the JSON-RPC
interface, checks its version and address and uses A2A 1.0
[multi-turn interaction](https://a2a-protocol.org/latest/specification/).

| Dispatch phase | Data sent with `SendMessage` | Task reply |
| --- | --- | --- |
| Prepare | Both local votes | Input required. The service returns both votes and assigns the task and context IDs. |
| Propose | The local change, or an empty object | Input required. The same task applies only that change. |
| Settle | The other seat’s public proposal | Completed. A single artifact contains the release votes. |

For example, a user may allow item a while withholding b. Their agent
then receives no local update. If the other seat proposes both items,
the first seat still votes no on b. The three JSON data parts sent to
the first service would be as follows.

```jsonl
{"phase":"prepare","changes":{"a":"yes","b":"no"}}
{"phase":"propose","changes":{}}
{"phase":"settle","peer":{"a":"yes","b":"yes"}}
```

The client checks the task and context IDs on each continuation. A final
`GetTask` must return the same completed artifact. A session reset drops
the client’s IDs. Saving a new task removes its predecessor from the
store. Each server closes with its worker.

## Use A2A for just one side

Save this configuration as `peers.json`.

```json
{
  "suite": "live",
  "language": "en",
  "agents": [
    {
      "type": "process",
      "label": "a2a-local",
      "argv": ["python", "-u", "-m", "examples.a2a_peer"],
      "timeout": 90
    },
    "ledger"
  ],
  "settings": {"domain": "message", "text_only": false, "seed": 42}
}
```

```sh
python -m pactloop.cli run --config peers.json --out runs/one-seat.json
python -m pactloop.cli verify runs/one-seat.json
```

Swap the two entries in `agents` to test the opposite seat. To try
another decision policy, replace `decide(prior, request)` in the bridge
and retain the task lifecycle and vote format.

## Scope

The example uses fictional data and deterministic votes. The SDK
transports only the fields in the table. Private text, evaluator memory,
case identifiers and expected outcomes stay off the A2A connection.
Each client accepts only the endpoint its worker starts. It ignores proxy
settings and disables redirects. The server checks a per-process header
on both discovery and requests. No account or remote model is needed.

The live record captures the agent replies and service effects. It omits
transient SDK identifiers. Use this example to test a local typed policy
over A2A. It covers one non-streaming JSON-RPC interaction pattern with
one active task per worker.
