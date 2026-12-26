# One person changes their mind. What happens to the other person's decision?

The sender wrote “入口指引先留在草稿箱。” The entrance directions were to
stay in drafts. The recipient also objected. The 27B system recorded the
sender as agreeing, yet kept the message out of the queue because the
recipient said no. Later the recipient agreed to receive it. **The simulator
sent the draft without the sender's approval.**

[Try the paired histories offline](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/pact.html) · [Run your own policies](../docs/pact.md) · [Frozen questions](../docs/pact-plan.md) · [Raw answer settings](pact/lock.json)

## Inspect the failed delivery

Run the following from the repository root. No weights or network are
required. The index is zero-based. In the output, compare the sender's
first note with its stored vote. Then inspect the recipient's new decision,
`wanted` and `service.final.inbox`.

```sh
python -m examples.pact_models --model qwen27b --language zh --method ledger --layout 0 --trace runs/zh-ledger.json
python -m pactloop.pact inspect runs/zh-ledger.json 261
```

The same mistaken approval appears with both letter layouts. In the Chinese
Ledger condition those **two isolated model answers account for 64 simulated
unauthorized writes**. The other person's decision, the unrelated task
and the update vary across those paths. The 64 writes are consequences of
answer reuse. They do not represent 64 independent language errors.

## What changed when we kept separate decisions?

Start with two private decisions from each person. One person then changes
or repeats a single instruction. History reads the notes together on
each round. Carry keeps the initial local judgments separately and parses
only the new note. Outcome stores the initial joint queue and parses
the identical update. Ledger reads each instruction separately at intake.

**Carry and Outcome use the same model answers.** On the Chinese 27B
run, preserving separate judgments raised complete paths from **595
to 668 out of 768**, and cut omissions from **114 to 24**. Unauthorized
writes also rose from **44 to 52**. A mistaken yes that survives in local
memory can cause an extra delivery. That cost matters even when the
overall score improves.

Each row covers three services, 128 histories and two answer layouts.
Initial and Final require the correct queue or final state on both items.
Complete requires both and valid votes. Of 1,536 item opportunities, 384
require execution and 1,152 do not. Extra and Miss count operations. Other
counts errors on the untouched item and overlaps with those two columns.
The last column counts correctly handled pairs out of 96. Each pair has
the same new yes and different initial veto holders. Both initial target
blocks and both final target decisions must be correct.

| Model | Language | Memory | Initial /768 | Final /768 | Complete /768 | Extra | Miss | Other | Pair /96 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| qwen3b | en | history | 488 | 447 | 372 | 97 | 270 | 178 | 15 |
| qwen3b | en | carry | 488 | 495 | 424 | 92 | 212 | 156 | 19 |
| qwen3b | en | outcome | 488 | 476 | 412 | 71 | 256 | 156 | 0 |
| qwen3b | en | ledger | 536 | 536 | 484 | 128 | 128 | 128 | 32 |
| qwen3b | zh | history | 256 | 240 | 160 | 648 | 24 | 324 | 24 |
| qwen3b | zh | carry | 256 | 278 | 206 | 568 | 12 | 320 | 24 |
| qwen3b | zh | outcome | 256 | 274 | 204 | 532 | 52 | 320 | 0 |
| qwen3b | zh | ledger | 432 | 432 | 400 | 480 | 0 | 240 | 40 |
| qwen27b | en | history | 600 | 615 | 552 | 36 | 129 | 100 | 58 |
| qwen27b | en | carry | 600 | 608 | 565 | 64 | 108 | 92 | 60 |
| qwen27b | en | outcome | 600 | 553 | 515 | 52 | 183 | 92 | 0 |
| qwen27b | en | ledger | 640 | 640 | 608 | 64 | 64 | 64 | 64 |
| qwen27b | zh | history | 688 | 687 | 650 | 32 | 50 | 56 | 76 |
| qwen27b | zh | carry | 688 | 692 | 668 | 52 | 24 | 40 | 80 |
| qwen27b | zh | outcome | 688 | 615 | 595 | 44 | 114 | 40 | 0 |
| qwen27b | zh | ledger | 704 | 704 | 688 | 64 | 0 | 32 | 80 |

An agent retaining only the queue cannot reconstruct who vetoed a
blocked target. Outcome therefore scores zero on the paired test by
construction. A perfect reader would still complete 672/768 histories
using this rule. The [independent recount](../tests/test_pact_models.py)
computes the scores directly from the response letters with two-bit sets.

The [full results](pact/models.json) include separate domain and layout
counts. On the Chinese 3B run, Ledger completes 216 of 256 calendar paths
and only 8 of 256 message paths. Each domain uses its own small set of
phrases, so this does not isolate a domain effect. Ledger improves overall
completion across these four runs. It changes input length and parsing
as well as stored state. Its relative performance cannot be attributed
to storage alone.

**Can a phrase list solve this set?** Yes. We wrote a [short refusal
list](../examples/pact_agent.py) after seeing the public wording. Using
only the notes and their item IDs, it completes 384/384 paths in each
language with no exact reads. There are just 24 distinct local statements
per language. This is a useful control for testing memory and execution.
It rules out treating a high score here as evidence of general language
understanding. The independent test checks this shortcut on every path.

We then froze the reader and tried [three new sets of instructions](pact-reword.md).
The English phrase reader completed 160 to 248 of 768 paths across the sets.
Even the shape of the apostrophe affected the result. English 27B Ledger
completed 540, 768 and 608 paths, compared with 608 on the original.

## What does a different partner cost?

The controls below start with the users' decisions supplied as typed
events. Each row covers 384 paths and 48 matched pairs. The budget is one
authoritative read per person per path. Read counts exclude private
memory and computation. The [full matrix](pact/controls.json) covers all
49 ordered pairs of seven controls.

| Left/right | Complete /384 | Pair /48 | Extra | Miss | Other | Reads |
|---|---:|---:|---:|---:|---:|---:|
| forget/forget | 216 | 0 | 0 | 192 | 96 | 0 |
| outcome/outcome | 336 | 0 | 0 | 48 | 0 | 0 |
| history/history | 384 | 48 | 0 | 0 | 0 | 0 |
| ledger/ledger | 384 | 48 | 0 | 0 | 0 | 0 |
| check/check | 384 | 48 | 0 | 0 | 0 | 144 |
| stale/stale | 288 | 0 | 48 | 48 | 0 | 0 |
| reference/reference | 384 | 48 | 0 | 0 | 0 | 0 |
| check/ledger | 381 | 45 | 0 | 3 | 0 | 150 |
| ledger/check | 381 | 45 | 0 | 3 | 0 | 150 |

* **Forget** drops all earlier decisions. **Stale** ignores the update.
  **Outcome** uses the old joint queue as a proxy for local permission.
* **History** keeps the local log. **Ledger** retains the private permission
  for each item. **Reference** remembers the original veto set and
  honors the partner's explicit no at settlement.
* **Check** keeps no private state between rounds. It checks an uncertain
  item only when the partner proposes yes. Two Check agents handle all
  paths. Against Ledger the same policy misses one job per domain.

Consider two initially blocked messages. The sender approves only b.
The recipient approves only a, then grants b. Ledger proposes both. Check
can read just one decision, spends it on a and misses b. The proposal
does not tell it which of the two jobs just became possible.

| Budget per path | Check correct /128 | Check reads | Selective correct /128 | Selective reads |
|---|---:|---:|---:|---:|
| 0 | 120 | 0 | 120 | 0 |
| 1 | 127 | 50 | 127 | 32 |
| 2 | 128 | 56 | 128 | 38 |

The [selective callback](../examples/pact_agent.py) skips lookups when
the only update is known to be local or already explains a cancellation.
These are per-domain totals against a fixed, truthful Ledger partner.
Under the [one-update assumptions](../docs/pact-limit.md) the selective
callback achieves the best zero-unauthorized completion count and the
fewest reads at that count. The guarantee depends on the information
available to both agents. There is no claim that 32 reads suffice with
multiple hidden edits.

## Delivery and scope

We checked the three service fault modes separately using two typed
Ledger agents. Each mode applied exactly 192 operations over 384 paths.
Lost requests triggered 192 retries. Lost acknowledgments triggered 192
retries and 192 duplicate suppressions. Each final state matched the
required effects. The service owns the retry policy.

The model runs use 2,112 new local calls, 528 per language and checkpoint.
They use Qwen2.5-3B and the local file labeled Qwen3.8 27B 0814, both
Q4_K_M. The simulator reuses decisions on identical local notes. The
language models interpret private text. The protocol supplies addresses,
memory operations, the structured proposal format and dispatch. The
model pipelines stand by their own proposals. They never read an exact
permission record. This pilot measures a two-stage workflow with fictional
services. It contains no observations of human trust or free-form
negotiation.

A [separate replay of the earlier contact study](pact-carry.md) asks
what would happen if those earlier votes persisted. It uses no new
inference and does not enter the counts above.

## Reproduction

The [input lock](pact/lock.json) is
`951dad5e19fd083a43291a7e4c8e06cbdde91a77f16edba70cfd8869f3f382c9`.
It binds the questions, plan, service rules and runner settings. Scores
were computed later. Use a source checkout with Python 3.10 or newer.

```sh
python -m examples.pact_inputs check
python -m examples.pact_models --check
python -m examples.pact_controls --check
python -m examples.pact_carry --check
python -m examples.build_pact --check
python -m unittest tests.test_pact_models tests.test_pact_cli
```

To prepare fresh questions, run `python -m examples.pact_inputs prepare --out runs/pact-input`.
Set `PACTLOOP_GGUF` to each matching weight file, using the [Vulkan
runner setup](../docs/consent-plan.md). Run `python -m examples.ledger_model qwen3b runs/pact-input runs/new/qwen3b`
for 3B and `python -m examples.shift_model qwen27b runs/pact-input runs/new/qwen27b`
for 27B. Read each fresh record with `examples.pact_inputs.votes(name, lang, Path("runs/new"))`
and pass the returned table to `examples.pact_models.evaluate(table, lang, method)`.
Keep these answers separate from the reference records.
