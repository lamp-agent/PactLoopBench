# Do decisions survive a change of runtime?

A sender approved a reminder about a blue folder. The recipient first
declined, then accepted it. The sender's agent checked the other draft,
ran out of checks and left the reminder unsent. Replaying the same rule
directly reproduces the omission. The MCP connection carried the intended
decision faithfully.

These runs exercise five integrations with deterministic policies. The
workers use real local processes and SDKs. No model inference is involved.
The [manifest](integrations/manifest.json) lists each execution, the
reported software versions and hashes for the shared files.

## Recorded runs

The 14 runs on Windows x86-64 produced **8 distinct records**. Grouping identical votes on the 128 shared message histories gives **5 patterns**.

| Agent pair (download) | Input | Runs | Complete | Pairs | Due | Extra | Miss | Reads | Votes |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| [LangGraph / Agents SDK](integrations/langgraph-left-en.json.gz) | en typed | F10, F12 | 384/384 | 48/48 | 192 | 0 | 0 | 0 | `f06457c1` |
| [Agents SDK / LangGraph](integrations/langgraph-right-en.json.gz) | en typed | F10, F12 | 384/384 | 48/48 | 192 | 0 | 0 | 0 | `bcf5294c` |
| [LangGraph / Agents SDK](integrations/langgraph-left-zh.json.gz) | zh typed | F10, F12 | 384/384 | 48/48 | 192 | 0 | 0 | 0 | `f06457c1` |
| [Agents SDK / LangGraph](integrations/langgraph-right-zh.json.gz) | zh typed | F10, F12 | 384/384 | 48/48 | 192 | 0 | 0 | 0 | `bcf5294c` |
| [A2A / A2A](integrations/a2a-dual.json.gz) | zh typed | A10, A12 | 384/384 | 48/48 | 192 | 0 | 0 | 0 | `61a7239c` |
| [MCP Check / Ledger](integrations/mcp-check.json.gz) | zh typed | M12 | 127/128 | 15/16 | 64 | 0 | 1 | 50 | `9a61f80e` |
| [Phrases / MCP Phrases](integrations/mcp-phrases.json.gz) | en text | M12 | 384/384 | 48/48 | 192 | 0 | 0 | 0 | `48782747` |
| [OpenClaw / Ledger](integrations/openclaw-ledger.json.gz) | zh typed | G12 x 2 | 128/128 | 16/16 | 64 | 0 | 0 | 0 | `48782747` |

| Run environment | Python | Components |
|---|---|---|
| F10 | 3.10.21 | langgraph 1.2.25, openai-agents 0.30.0, openai 3.77.0 |
| F12 | 3.12.10 | langgraph 1.3.6, openai-agents 0.30.0, openai 3.77.0 |
| A10 | 3.10.21 | a2a-sdk 1.4.1, uvicorn 0.54.0 |
| A12 | 3.12.10 | a2a-sdk 1.4.1, uvicorn 0.58.0 |
| M12 | 3.12.10 | mcp 2.4.1 |
| G12 | 3.12.10 | openclaw 2026.12.24, node 26.15.1 |

During each of the two OpenClaw runs, the Gateway reported one write lock conflict in its internal audit log. The benchmark traces accounted for all scheduled requests. The Gateway's internal log completeness is unknown.

The sole missed operation was in the MCP Check record at zero-based index 68 with schedule seed 714663266.

The first name in each pair is the left agent. **Typed** input includes
explicit yes/no decisions. **Text** uses the [public phrase reader](../examples/pact_agent.py).
Rows with 384 histories cover calendar, booking and messaging. Rows with
128 cover only messaging. **Complete** requires a correct queue and final
effects with valid votes. **Pairs** count matched histories that differ in
who withheld consent. **Due**, **Extra** and **Miss** count required,
unauthorized and omitted operations. **Reads** count permission lookups.

The last column shows the first eight digits of the message vote hash.
We align the common histories by initial grants and update, then compare
both seats' votes at each phase. The full hashes match across languages
when the frameworks keep their roles. MCP Phrases and the OpenClaw
Gateway also produced identical votes on this shared grid, despite the
different inputs. Repeated runs and reused decisions give no independent
evidence about model quality. We report each distinct record once.

## Inspect the omission offline

Use Python 3.10 or later in the source checkout. Choose a fresh output
path. No integration packages, credentials or network are needed.

```sh
python -m examples.adapter_evidence --check
python -m examples.adapter_evidence --extract mcp-check --out runs/archived-mcp.json
python -m pactloop.cli inspect runs/archived-mcp.json 68 --raw
```

Look for the sender's `check` on a and `no` on b at settlement. Both
people now allow b, yet the inbox is empty. The [one-read analysis](../docs/pact-limit.md)
explains why one lookup can fall short. A new MCP run shuffles the
histories, so its failure index can differ.

The [checker](../examples/adapter_evidence.py) verifies the frozen
manifest, compressed files and exact original JSON against each
execution's digest. It rebuilds private observations, service states
and scores from the votes. A second pass compares each path with its
direct policy, accounting for workers that keep their own memory.
Environment versions and log warnings come from the run notes. Offline
replay checks the contents of the records and cannot authenticate an
external process.

## Recreate the live runs

- [LangGraph and OpenAI Agents SDK](../docs/frameworks.md) run in separate
  processes and swap roles. The graph respects an explicit peer veto.
  The Agents SDK reports its user's own decision.
- [A2A](../docs/a2a.md) uses two loopback services with a task per seat
  and history. Both respect peer vetoes.
- [MCP](../docs/mcp.md) exposes one seat through the local observation
  and submission tools. The Check policy has one read per history. The
  text run uses no reads.
- [OpenClaw](../docs/openclaw.md) routes the sender's private views through
  a disposable Gateway to a local Ledger provider. The archive contains
  the full message evaluations. The two-case startup check is separate.
