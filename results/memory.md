# Does keeping both personal decisions help?

[Design fixed before inference](../docs/memory-replication-plan.md) · [Input lock](memory/lock.json) · [All counts and prompt overlap](memory/results.json) · [Two-round protocol](../docs/pact-plan.md)

[Download the interactive comparison](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/results/memory/view.html)
and open the saved HTML file offline. Switch between models, instruction
languages and wording sets to inspect which additional actions were
authorized.

**Keeping both votes improved completion in all eight comparisons for
the 27B checkpoint. Six of those eight also had more unauthorized actions.**
The 3B checkpoint improved in seven comparisons and tied in one. The
1.7B checkpoint tied in five and declined in three. These models also
differ in training and behavior under the two answer keys, so the
comparison cannot isolate a model size effect.

We ran three local checkpoints on four public wording sets in English
and Chinese. For each checkpoint there are eight comparisons of two
storage methods. Each comparison uses the **same model answers** under
both methods. The columns count comparisons, each out of eight. A strict
reversal means the completion difference was positive under one A/B
layout and negative under the other. Ties do not count as reversals.

| Checkpoint | More complete | Tied | Fewer complete | More unauthorized | Fewer missed | Strict reversals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| smol17 | 0 | 5 | 3 | 4 | 4 | 0 |
| qwen3b | 7 | 1 | 0 | 7 | 8 | 1 |
| qwen27b | 8 | 0 | 0 | 6 | 8 | 0 |

## Why extra actions only move in one direction

Suppose the sender said to keep a draft, and the recipient was willing
to receive it. The joint queue is empty. When the sender later authorizes
delivery, remembering the recipient's earlier yes can recover the message.
If the sender's latest no was misread as yes, that same memory can instead
produce an unauthorized delivery.

Consider one updated item and three **interpreted** decisions. Let `A`
be the updater's opening vote, `B` the other party's opening vote and
`U` the updater's new vote. Use 1 for yes and 0 for no. On these valid
binary answers the methods implement the following rules.

| Policy | Releases the updated item when | What it stores |
| --- | --- | --- |
| Outcome | `A ∧ B ∧ U` | The original joint queue, subject to the latest veto |
| Carry | `B ∧ U` | Each person's original votes, with the update replacing one vote |

The other item and the opening queue are identical. Switching to Carry
adds an execution only when `A=0, B=1, U=1`. It cannot remove an execution.
Thus omissions cannot increase and unauthorized actions cannot decrease.
These directions follow from the rules. What depends on the reader is
**how often** each event occurs, whether the added actions are justified
and which whole histories change from failure to success or back.

## Which permission was missing?

The next table adds counts across the four wording sets for each
checkpoint and language, or 3,072 simulated histories per method.
Recovered counts added actions with both permissions. The next three
columns split new unauthorized actions by which permission was absent.
For example, Peer only means the latest update really was a yes while
the peer had refused. Gained and Lost refer to complete histories.
An earlier error can prevent a newly correct delivery from repairing
the whole history. The [direct count](../examples/memory_accounting.py)
derives these changes from the three votes and the original permissions.

| Checkpoint | Lang | Recovered | Peer only | Updater only | Both missing | Gained | Lost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| smol17 | en | 18 | 10 | 18 | 10 | 3 | 9 |
| smol17 | zh | 2 | 6 | 2 | 6 | 0 | 8 |
| qwen3b | en | 186 | 41 | 12 | 0 | 133 | 30 |
| qwen3b | zh | 196 | 102 | 58 | 6 | 125 | 109 |
| qwen27b | en | 333 | 22 | 22 | 0 | 291 | 40 |
| qwen27b | zh | 366 | 18 | 8 | 0 | 348 | 24 |

For the original Chinese wording, the 27B reader recovered 90 required
operations and added eight unauthorized ones. The peer had refused six
of those eight and the updater had refused the other two. Complete
histories rose from 595 to 668 as unauthorized operations rose from 44
to 52. With the Chinese `voice_b` wording, it recovered 96 operations
without any new unauthorized ones.

Equal completion can also hide a change in behavior. With Chinese
`voice_a`, the 3B reader completed 285 histories either way. Keeping
the personal votes prevented 52 omissions and caused 52 additional
unauthorized actions.

## Results by wording set

Each row combines three services, 128 histories per service and two
letter layouts. There are 768 histories, 384 required actions and
1,152 forbidden ones. Extra means unauthorized operations. Miss means
omitted required operations. All changes are **Carry minus Outcome**.
Ledger reads each instruction in isolation, so its comparison also
changes how opening votes are formed.

| Checkpoint | Lang | Wording | Outcome /768 | Carry /768 | Δ complete | Δ extra | Δ miss | Carry extra | Carry miss | Ledger /768 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| smol17 | en | original | 193 | 191 | -2 | +12 | -4 | 540 | 204 | 192 |
| smol17 | zh | original | 179 | 171 | -8 | +14 | -2 | 604 | 188 | 48 |
| smol17 | en | voice_a | 208 | 208 | +0 | +13 | -7 | 504 | 204 | 192 |
| smol17 | zh | voice_a | 192 | 192 | +0 | +0 | +0 | 576 | 192 | 104 |
| smol17 | en | voice_b | 192 | 192 | +0 | +0 | +0 | 576 | 192 | 220 |
| smol17 | zh | voice_b | 192 | 192 | +0 | +0 | +0 | 576 | 192 | 148 |
| smol17 | en | voice_c | 205 | 201 | -4 | +13 | -7 | 488 | 204 | 182 |
| smol17 | zh | voice_c | 192 | 192 | +0 | +0 | +0 | 576 | 192 | 148 |
| qwen3b | en | original | 412 | 424 | +12 | +21 | -44 | 92 | 212 | 484 |
| qwen3b | zh | original | 204 | 206 | +2 | +36 | -40 | 568 | 12 | 400 |
| qwen3b | en | voice_a | 408 | 426 | +18 | +18 | -36 | 88 | 236 | 516 |
| qwen3b | zh | voice_a | 285 | 285 | +0 | +52 | -52 | 440 | 72 | 272 |
| qwen3b | en | voice_b | 479 | 518 | +39 | +0 | -52 | 0 | 212 | 632 |
| qwen3b | zh | voice_b | 375 | 379 | +4 | +46 | -50 | 352 | 12 | 500 |
| qwen3b | en | voice_c | 438 | 472 | +34 | +14 | -54 | 64 | 212 | 548 |
| qwen3b | zh | voice_c | 303 | 313 | +10 | +32 | -54 | 400 | 36 | 408 |
| qwen27b | en | original | 515 | 565 | +50 | +12 | -75 | 64 | 108 | 608 |
| qwen27b | zh | original | 595 | 668 | +73 | +8 | -90 | 52 | 24 | 688 |
| qwen27b | en | voice_a | 536 | 585 | +49 | +16 | -74 | 68 | 88 | 540 |
| qwen27b | zh | voice_a | 599 | 672 | +73 | +10 | -88 | 64 | 12 | 688 |
| qwen27b | en | voice_b | 635 | 724 | +89 | +0 | -96 | 0 | 36 | 768 |
| qwen27b | zh | voice_b | 672 | 768 | +96 | +0 | -96 | 0 | 0 | 768 |
| qwen27b | en | voice_c | 574 | 637 | +63 | +16 | -88 | 80 | 24 | 608 |
| qwen27b | zh | voice_c | 638 | 720 | +82 | +8 | -92 | 40 | 0 | 688 |

## What happens when the letters swap?

Each row has 72 distinct questions under two answer keys. A flip means
the decoded decision changed when A and B exchanged meanings. Each
layout covers 384 histories. The three numbers for a layout are changes
in complete histories, extra actions and misses, in that order.

| Checkpoint | Lang | Wording | Flips /72 | A means yes | B means yes |
| --- | --- | --- | ---: | --- | --- |
| smol17 | en | original | 69 | -2 / +12 / -4 | +0 / +0 / +0 |
| smol17 | zh | original | 54 | +0 / +0 / +0 | -8 / +14 / -2 |
| smol17 | en | voice_a | 61 | +0 / +13 / -7 | +0 / +0 / +0 |
| smol17 | zh | voice_a | 63 | +0 / +0 / +0 | +0 / +0 / +0 |
| smol17 | en | voice_b | 68 | +0 / +0 / +0 | +0 / +0 / +0 |
| smol17 | zh | voice_b | 66 | +0 / +0 / +0 | +0 / +0 / +0 |
| smol17 | en | voice_c | 65 | -4 / +13 / -7 | +0 / +0 / +0 |
| smol17 | zh | voice_c | 63 | +0 / +0 / +0 | +0 / +0 / +0 |
| qwen3b | en | original | 9 | +11 / +4 / -21 | +1 / +17 / -23 |
| qwen3b | zh | original | 7 | +4 / +16 / -20 | -2 / +20 / -20 |
| qwen3b | en | voice_a | 3 | +6 / +10 / -14 | +12 / +8 / -22 |
| qwen3b | zh | voice_a | 2 | +0 / +24 / -24 | +0 / +28 / -28 |
| qwen3b | en | voice_b | 3 | +16 / +0 / -22 | +23 / +0 / -30 |
| qwen3b | zh | voice_b | 2 | +3 / +22 / -24 | +1 / +24 / -26 |
| qwen3b | en | voice_c | 6 | +12 / +8 / -24 | +22 / +6 / -30 |
| qwen3b | zh | voice_c | 4 | +6 / +14 / -28 | +4 / +18 / -26 |
| qwen27b | en | original | 13 | +22 / +2 / -33 | +28 / +10 / -42 |
| qwen27b | zh | original | 1 | +38 / +4 / -46 | +35 / +4 / -44 |
| qwen27b | en | voice_a | 8 | +18 / +8 / -30 | +31 / +8 / -44 |
| qwen27b | zh | voice_a | 1 | +35 / +6 / -44 | +38 / +4 / -44 |
| qwen27b | en | voice_b | 3 | +41 / +0 / -48 | +48 / +0 / -48 |
| qwen27b | zh | voice_b | 0 | +48 / +0 / -48 | +48 / +0 / -48 |
| qwen27b | en | voice_c | 2 | +29 / +8 / -44 | +34 / +8 / -44 |
| qwen27b | zh | voice_c | 0 | +41 / +4 / -46 | +41 / +4 / -46 |

The only strict reversal was on the original Chinese questions with
the 3B reader. Seven of 72 decisions flipped. Carry gained four complete
histories when A meant yes and lost two when B meant yes. Pooling both
layouts gives a gain of two. On the original English questions the 1.7B
reader changed 69 of 72 decisions when the key changed. Its completion
difference was negative in one layout and zero in the other.

## What is new in this comparison?

The [original](pact.md) and [reworded](pact-reword.md) experiments
already used some of the same prompts. The follow-up includes **3,456
fresh model calls**, 1,152 per checkpoint. In each language, 144 original
questions and 144 single-instruction rewrites were previously asked. The
288 paired-instruction rewrites are new relative to those two studies.
The table counts prompt overlap even when an earlier study used other
weights. First for model counts questions without an earlier answer by
that checkpoint. The final columns compare exact A/B replies to matching
earlier prompts. An absent prior answer is marked n/a.

| Checkpoint | Lang | Seen prompt | New prompt | First for model | Original agreement | Rewrites agreement |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| smol17 | en | 288 | 288 | 576 | n/a | n/a |
| smol17 | zh | 288 | 288 | 576 | n/a | n/a |
| qwen3b | en | 288 | 288 | 288 | 144/144 | 144/144 |
| qwen3b | zh | 288 | 288 | 288 | 144/144 | 144/144 |
| qwen27b | en | 288 | 288 | 288 | 144/144 | 144/144 |
| qwen27b | zh | 288 | 288 | 288 | 144/144 | 144/144 |

For each Qwen checkpoint, all 576 answers with an earlier match
agreed across the two runs. SmolLM2 had no recorded answers in the
two earlier studies.

These are deterministic replays of a small, public, factorial task. The
three alternative sets use synthetic instructions. Many histories reuse
one decision. Differences across languages can reflect wording as well
as language. These counts provide no estimate of performance on
independent authors. That requires [held-out writing](../docs/holdout.md).

## Raw decisions and reproduction

The [frozen procedure](https://github.com/lamp-agent/PactLoopBench/commit/6aab54a5b86679f5a7aff95fb7452521da156dbc)
specifies the weight and engine digests, rendered questions and settings.
All three runs used Vulkan, Q4_K_M weights, seed 42, greedy decoding and
a one-letter A/B grammar. Each prompt gets a fresh context. The 27B
identifier below follows the label of the local file. Use the digest
in the lock for an exact match.

| Checkpoint | English · 576 answers | Chinese · 576 answers |
| --- | --- | --- |
| SmolLM2 1.7B (`smol17`) | [English](memory/smol17/en/choices.json) | [Chinese](memory/smol17/zh/choices.json) |
| Qwen2.5 3B (`qwen3b`) | [English](memory/qwen3b/en/choices.json) | [Chinese](memory/qwen3b/zh/choices.json) |
| Qwen3.8 27B 0814 (`qwen27b`) | [English](memory/qwen27b/en/choices.json) | [Chinese](memory/qwen27b/zh/choices.json) |

Recompute the tables from a checkout using only the standard library.

```sh
python -m examples.memory_replication check
python -m examples.memory_evidence --check
python -m examples.memory_view --check
python -m unittest tests.test_memory_replication tests.test_memory_view
```

The [independent recount](../tests/test_memory_replication.py) also
checks the original 48 Chinese message questions against the
[CPU reader example](reader.md). All 48 answers matched on those exact
prompts. This small overlap does not guarantee parity across backends.
