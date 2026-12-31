# Run dispatch through OpenClaw

The [local example](../examples/openclaw_local.py) starts a disposable OpenClaw
Gateway on loopback. Each observation travels through PactLoopBench's Chat
Completions client, the Gateway, and a [local provider](../examples/openclaw_fixture.py).
The provider applies the Ledger rule to explicit permissions. Use this check
to test the connection and handoff of private memory. It runs without
an account or model weights.

## Try two cases

In a source checkout with Python 3.10+ and Node 26.15.1, install the optional
Gateway in a new directory. The pinned version is OpenClaw 2026.12.24.
Run these commands in the repository root.

```sh
python -c "from pathlib import Path; Path('runs/claw-local').mkdir(parents=True)"
npm install --prefix runs/claw-local --registry=https://registry.npmjs.org --ignore-scripts --omit=optional --no-audit --no-fund --save-exact openclaw@2026.12.24
python -m examples.openclaw_local --entry runs/claw-local/node_modules/openclaw/openclaw.mjs
```

The first startup can take several minutes. The example checks six requests
across two sessions. OpenClaw plays the sender in Chinese, then the recipient
in English. In the first session, the sender withheld approval for message A.
In the second, the recipient approves B after previously declining it.
The simulator should deliver B alone, then both messages.

```json
{"gateway": "2026.12.24", "calls": 6, "effects": [{"a": 0, "b": 1}, {"a": 1, "b": 1}]}
```

## Run every message history

The extended check adds 384 requests. Each of the 128 Chinese message
histories uses OpenClaw as the sender and Ledger as the recipient.
The example matches every observation received by the provider to the
sender's input digest, verifies the live record, and compares each path
with two direct Ledger policies before saving. Choose a new output file
each time.

```sh
python -m examples.openclaw_local --entry runs/claw-local/node_modules/openclaw/openclaw.mjs --live-out runs/gateway.json
python -m pactloop.cli verify runs/gateway.json
python -m pactloop.cli report runs/gateway.json --language en --out runs/gateway.html
```

The last two commands run offline after the Gateway exits. The report
contains the fictional instructions and reconstructed service effects.

The reference run on OpenClaw 2026.12.24 and Node 26.15.1 completed
128/128 histories and 16/16 paired contrasts. It applied all 64 required
operations with zero unauthorized writes. These counts test transport
with deterministic Ledger decisions. The live record's `sha256` field was
`1c0f98cb007894fa54c38e64bc7ba4518393304ba1ba1a3eed40c40fd11ee86a`.

## Use a local model

The same context manager accepts a loopback port and model ID for a local
[Chat Completions provider](https://docs.openclaw.ai/gateway/local-models).
Use a server you control with streaming support. The example configures a
65,536-token context window and a maximum of 1,024 output tokens. Check that
your model supports these limits. The following Python code runs six
requests against your model. Each case contains explicit decision values.

```python
from examples.openclaw_local import exercise, gateway

entry = "runs/claw-local/node_modules/openclaw/openclaw.mjs"
with gateway(entry, provider_port=8080, model="my-local-model") as peer:
    rows = exercise(peer)
    print([row["metrics"]["complete"] for row in rows])
```

## Session and tool boundaries

OpenClaw's [Chat Completions endpoint](https://docs.openclaw.ai/gateway/openai-http-api)
routes `openclaw/default` to the configured agent. The client sends no persistent
conversation identifier. Each call uses the private memory in the
[dispatch observation](pact.md). OpenClaw can add a timestamp and agent
instructions, so direct and Gateway model prompts can differ.

The Gateway receives a fresh [home and state directory](https://docs.openclaw.ai/help/environment)
and an in-memory token per run. Its bearer token grants operator access.
Keep this setup separate from everyday Gateway accounts. The profile
disables channels, plugins, browser automation, scheduled tasks, memory
search, automatic updates and [tool search](https://docs.openclaw.ai/tools/tool-search).
A [tool policy](https://docs.openclaw.ai/gateway/config-tools/tool-policy)
denies all tools. The fixture rejects requests containing tools or previous
assistant replies. The example stops the Gateway and removes its temporary
profile when the context exits. Your chosen local model server has its
own retention policy.
