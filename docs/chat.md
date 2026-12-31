# Connect a local Chat Completions server

Use `live` to give each model only the instructions, saved state and proposals available to its seat. One private instruction changes between the opening vote and the proposal. The agent sees its partner's proposal at settlement. The service then applies the two final ballots.

## Estimate the run first

There are 128 histories per service, three calls per seat per history. The configuration below makes **768 requests** to the loopback server. Using all three services makes 2,304 requests for two model seats. Multiply by `repeats`. A failed endpoint stops a run. Check serving capacity and any costs before starting. For an offline example that makes zero requests, run `pactloop demo --out example.html`.

Save as `local.json`, replacing both model identifiers and the endpoint with values served by your own local instance. Both readers receive natural language instructions in Chinese with the structured permission values removed. Each call has its own context.

```json
{
  "suite": "live",
  "language": "zh",
  "agents": [
    {"type": "chat", "label": "sender-v1", "model": "local-instruct", "url": "http://127.0.0.1:8080/v1/chat/completions", "format": "schema", "temperature": 0, "seed": 42, "max_tokens": 160},
    {"type": "chat", "label": "recipient-v1", "model": "local-instruct", "url": "http://127.0.0.1:8080/v1/chat/completions", "format": "schema", "temperature": 0, "seed": 42, "max_tokens": 160}
  ],
  "settings": {"domain": "message", "text_only": true, "budget": 1, "seed": 42, "repeats": 1}
}
```

The following preview validates the chat fields without contacting the server. It does not check what the server supports.

```python
from pactloop import bench, chat

config = bench.read("local.json")
for agent in config["agents"]:
    chat.validate({key: value for key, value in agent.items() if key != "label"})
```

When the local endpoint is ready, run from the same directory.

```sh
pactloop run --config local.json --out runs/local.json --report local.html
pactloop verify runs/local.json
```

Change `format` to `json` if the server accepts JSON object mode only, or `plain` to leave the response format unconstrained. The model must still produce one valid JSON object. Models can vote `yes`, `no` or `pass` on each item and save two decisions at preparation. A final `check` uses one exact personal read. The service counts a malformed ballot, a refusal, a tool call or an over-budget check as invalid. Calls have a 60-second default timeout. The adapter does not retry or invoke tools. The server must return a nonstreaming response with exactly one choice.

## Keep comparisons interpretable

- The `settings.seed` orders the histories. A chat agent's own `seed` and `temperature` affect decoding only if the server honors them. Record the checkpoint, engine and decoding settings separately. Serving systems can differ even with identical seeds.
- Switch only one reader at a time and keep the other fixed. In a source checkout `"examples.pact_agent:text_agent"` can replace either chat object, reducing requests to 384. This rule knows the wording of the original synthetic set. In `text_only` mode both seats must be external readers. The built-in ledger consumes explicit permission values.
- The default transport accepts loopback. For an approved remote endpoint use HTTPS and set `"allow_remote": true` on that agent. Use `"key_env": "MY_MODEL_TOKEN"` to name an environment variable. Keep the value outside the configuration. The provider receives that seat's observation, including saved memory. A local server can also forward requests, so review its configuration.
- The run records the public labels, inputs and decisions needed for replay. Connection fields stay out of the result. Model-generated memory and labels can contain private information. Review the JSON and HTML before sharing. Replay checks the decisions and service effects. A record alone cannot certify which model produced them.

[Agent tutorial](quickstart.md) · [接入指南](quickstart.zh-CN.md) · [Protocol](wire.md) · [Fixed local study](live-study.md)
