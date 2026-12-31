# Play one side of a shared plan through MCP

A local [MCP server](../examples/mcp_server.py) runs the two-user
[dispatch protocol](pact.md). The client plays one user’s agent. The
other agent and all calendars, bookings and mailboxes live in the
simulator. The server exposes two tools, `observe` and `submit`.
No account, network service or model key is needed to play.

## Run a local check

From the repository root, use an isolated environment with Python 3.11
or later for the [official Python SDK](https://pypi.org/project/mcp/2.4.1/).
Use a new output file for each run.

```sh
python -m pip install mcp==2.4.1
python -m examples.mcp_check --seat left --language zh --out runs/mcp-check.json
python -m pactloop.cli verify runs/mcp-check.json
```

The [client](../examples/mcp_check.py) starts a real stdio server, lists
its tools and plays 128 message histories. It uses the `check` control
as sender against `ledger`. Expect **127/128** complete, one missed
delivery, no unauthorized deliveries and 50 permission checks. See
[why one lookup can fall short](pact-limit.md).

To withhold the explicit yes/no values and use the public
[phrase reader](../examples/pact_agent.py) on both sides, run the following commands.

```sh
python -m examples.mcp_check --seat right --domain all --text-only --budget 0 --out runs/mcp-phrases.json
python -m pactloop.cli verify runs/mcp-phrases.json
```

The reader fits the public wording and completes 384 of 384 histories.
See the [rewording study](../results/pact-reword.md) for its limitations.
Each check compares the agent’s view digests and every completed path
against direct local play. Only the client and server need the SDK.
Verification runs with the standard library after the server exits.

## Connect your own MCP host

Set the working directory to the repository root. Have the host start
the following command as a stdio server using the environment’s Python.
Keep the choice of seat, partner conditions and output path with the
evaluator.

```sh
python -m examples.mcp_server --seat right --domain calendar --language en --budget 1 --label trial --out runs/mcp-calendar.json
```

| Option | Choices |
|---|---|
| `--seat` | `left` or `right` |
| `--domain` | `calendar`, `booking`, `message` or `all` |
| `--language` | `en` or `zh` |
| `--budget` | 0, 1 or 2 exact permission reads per history |
| `--text-only` | Omit explicit local decision values and use the phrase reader as partner |

The default partner is `ledger` for explicit decisions. Both partners
act only on their own user’s instructions. A new server process starts
a fresh run with a shuffled schedule. The client sees no schedule
index, seed, other user’s notes, correct joint action or running score.

1. Call `observe` without arguments. It returns an opaque `turn` and a
   [private view](pact.md#attach-an-agent). Repeating the call returns
   the same observation.
2. Call `submit` with that `turn`, a `votes` object for both items and,
   only at preparation, optional `memory`. A valid turn advances exactly
   once. An old or unknown turn returns `{"accepted":false}`.
3. Stop on `{"accepted":true,"done":true}`. Otherwise call `observe`
   for the next view. Acceptance records the decision. The evaluator
   applies the vote rules, including invalid ballots and the check limit.

Each history starts with `prepare`. Clear any client state from the
previous history. In `propose`, revise only the item in the new note.
In `settle`, the same update is repeated and the other agent’s proposals
become visible. No tool can choose a future history or read the record.

A complete, verified `pactloop/live-1` record is written at the end.
Disconnecting early produces no record. The file contains both users’
fictional permission histories and votes. Keep it outside the client’s accessible
files and disable unrelated host tools when measuring information flow.
The local tool boundary controls what the simulator returns. The host
is responsible for file access and its own memory.

[Tool operation tests](../tests/test_mcp_dispatch.py) · [SDK documentation](https://py.sdk.modelcontextprotocol.io/)
