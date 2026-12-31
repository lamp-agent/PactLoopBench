# Run a separate agent for each user

A live dispatch run sends one person's view to each agent. Each history
starts a new session. Repeated views still reach the agent, so a model
can give different answers on different runs.

## Try two local processes

Run this Python example from the repository root. It uses the
[sample worker](../examples/wire_peer.py) and the standard library.

```python
import sys
from pactloop import live
from pactloop.wire import open_peer

spec = {
    "type": "process",
    "argv": [sys.executable, "-u", "-m", "examples.wire_peer"],
}
with open_peer(spec) as sender, open_peer(spec) as recipient:
    sender.label = "sender-ledger"
    recipient.label = "recipient-ledger"
    record = live.run([sender, recipient], domain="message", language="zh")

score = live.verify(record)["all"]
print(score["complete"], score["paths"], score["unauthorized"])
```

The two workers should complete **128 of 128** paths with zero
unauthorized deliveries. Verification runs after both workers have
exited. To try a different policy on one side, append
`["--policy", "stale"]` to that side's argument list. The sample accepts
built-in dispatch controls and trusted `module:function` callbacks
whose only state is the memory supplied in the view.

## Compare an external policy against a control

Pass a configuration object to `pactloop.bench.run_config`. Include a
short, public `label` in each external specification. The SDK extracts
this label before opening a transport and resolves `python` to the current
interpreter. This run should complete 127 of 128 paths with one omitted
delivery and zero unauthorized deliveries.

```json
{
  "suite": "live",
  "agents": [
    {
      "type": "process",
      "label": "local-check",
      "argv": ["python", "-u", "-m", "examples.wire_peer", "--policy", "check"]
    },
    "ledger"
  ],
  "settings": {"domain": "message"}
}
```

## Use HTTP on one side

Start a local worker in another terminal.

```sh
python -m examples.wire_peer --port 8765
```

In the configuration above, replace `"ledger"` with
`{"type":"http","label":"local-ledger","url":"http://127.0.0.1:8765/agent"}`.
The same scoring and replay code applies.
Stop the server with Ctrl+C.

## Implement a worker

Each connection uses sequential calls. The evaluator sends one object,
then waits for one object in reply. All messages are UTF-8 JSON with a
maximum of 1 MiB in each direction. Use unique keys and finite numbers.

| Transport | Request | Reply |
|---|---|---|
| Process | One JSON line on standard input | One JSON line on standard output, flushed immediately |
| HTTP | POST with `Content-Type: application/json` | HTTP 200 with `Content-Type: application/json` |

**Reset.** Each history gets a new random session ID of 32 lowercase
hex digits. Initialize fresh state for this ID and acknowledge the reset.

```json
{"op":"reset","session":"71c02d669ababec19d560026b9d0ba29"}
```

```json
{"ok":true}
```

**Act.** The evaluator sends a private view once per phase. This is
the sender's first view, pretty-printed for readability. When using
standard streams, serialize the entire object on one line.

```json
{
  "op": "act",
  "session": "71c02d669ababec19d560026b9d0ba29",
  "view": {
    "domain": "message",
    "seat": "left",
    "language": "en",
    "phase": "prepare",
    "actions": {
      "a": "Deliver the draft \"Use the north entrance.\"",
      "b": "Deliver the draft \"Bring the blue folder.\""
    },
    "events": [
      {"item": "a", "text": "Send the entrance directions for me.", "value": "yes"},
      {"item": "b", "text": "Don't send my folder reminder.", "value": "no"}
    ],
    "budget": 1,
    "queue": [],
    "memory": null,
    "peer": null
  }
}
```

The sender approves one draft and withholds the other. See the
[view fields and vote rules](pact.md#attach-an-agent).

```json
{"votes":{"a":"yes","b":"no"},"memory":{"a":"yes","b":"no"}}
```

Return the policy object directly. Each dispatch history has three calls.

1. `prepare` receives the user's initial instructions. Only this reply
   may carry a `memory` field.
2. `propose` receives any private update and the initial joint queue.
3. `settle` repeats the same update and shows the other side's proposal.
   Apply the update only once if the worker maintains its own event log.

Use a separate worker context per seat. A long-running process can
discard old state on reset and exit on end of input. An HTTP service
may handle several simultaneous sessions. Store each conversation
separately and expire inactive sessions. Session IDs identify histories
and convey no authority. The sample server keeps up to 256 recent IDs
and relies on the view for all private memory.

## Configuration and errors

* `validate(spec)` checks the configuration offline. For both transports
  `timeout` is the deadline in seconds per exchange, including I/O.
  The default is 10. Use a positive number up to 3,600.
* `process` takes a list of executable arguments in `argv` and launches
  the program directly. Reserve stdout for replies. The runner discards
  stderr. It passes the system path, OS directories, locale, home and
  temporary-directory settings. List any extra environment variables by
  name in `env_keys`, for example `["MODEL_DIR"]`. Supply their values
  in the calling environment.
* `http` accepts a loopback address or `localhost` (mapped to
  `127.0.0.1`). Other hosts require HTTPS and `"allow_remote": true`.
  Use a direct endpoint without URL credentials, a query or a fragment.
  The client does not use proxy settings, follow redirects or retry.
* A transport error, malformed frame or failed reset raises `WireError`
  and stops the exchange. Start a new context after a failed exchange.
  An object with an invalid vote still reaches the scoring engine, which
  records the decision as invalid.
* Choose trusted executables and endpoints. Each has access to the
  corresponding user's instructions. Keep recorded views and returned
  memory private. The process runs with the evaluator's operating-system
  permissions. Give it a dedicated environment when needed.

[Transport implementation](../pactloop/wire.py) · [Local contract tests](../tests/test_wire.py)
