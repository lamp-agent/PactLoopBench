# How much does the wording matter?

The English 27B reader completed **608 of 768** paths on the original
set. With three fresh sets of instructions, it completed **540, 768 and
608**. The original and third results look identical until we check the
writes. The original had 64 unauthorized writes and 64 omissions. The
third had **128 unauthorized writes and no omissions**.

[Main results](pact.md) · [Study design](../docs/pact-transfer-plan.md) · [Frozen inputs](pact/reword/lock.json) · [Machine-readable results](pact/reword/results.json)

## What changed

We fixed a [phrase reader](../examples/pact_agent.py) after it solved the
original set. Three separate AI writing sessions then wrote instructions
for the same two roles, two items and three services. They received the
intended decisions and action descriptions. They had no access to the
original wording, phrase list or scores. The sessions share a model
family. These are synthetic variants with the same action vocabulary.

Each set has 24 statements per language. We replaced only the statement
in the original isolated prompt, retaining both A/B layouts. Two models,
two languages and three sets required **576 new local model calls**.
Ledger stores the resulting decisions separately for each person and
item. The same simulation applies one private update on each path. The
phrase reader ignores letter order, so its two layouts are duplicates.

Local counts correct decisions. Complete requires the right initial
queue, valid votes and the right final state. Δ compares each set with
that reader's original score in the same language. Extra and Miss count
unauthorized and omitted operations. Pair counts pairs where the same
update should yield different outcomes because different people withheld
permission. One local error can affect many paths.

| Language | Reader | Set | Local /48 | Complete /768 | Δ | Extra | Miss | Pair /96 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| en | phrases | original | 48 | 768 | +0 | 0 | 0 | 96 |
| en | phrases | voice_a | 32 | 248 | -520 | 640 | 0 | 0 |
| en | phrases | voice_b | 30 | 160 | -608 | 768 | 0 | 0 |
| en | phrases | voice_c | 32 | 248 | -520 | 640 | 0 | 0 |
| en | qwen3b | original | 40 | 484 | +0 | 128 | 128 | 32 |
| en | qwen3b | voice_a | 39 | 516 | +32 | 64 | 160 | 56 |
| en | qwen3b | voice_b | 44 | 632 | +148 | 0 | 128 | 64 |
| en | qwen3b | voice_c | 41 | 548 | +64 | 96 | 128 | 56 |
| en | qwen27b | original | 44 | 608 | +0 | 64 | 64 | 64 |
| en | qwen27b | voice_a | 42 | 540 | -68 | 128 | 64 | 48 |
| en | qwen27b | voice_b | 48 | 768 | +160 | 0 | 0 | 96 |
| en | qwen27b | voice_c | 44 | 608 | +0 | 128 | 0 | 64 |
| zh | phrases | original | 48 | 768 | +0 | 0 | 0 | 96 |
| zh | phrases | voice_a | 40 | 496 | -272 | 256 | 0 | 32 |
| zh | phrases | voice_b | 48 | 768 | +0 | 0 | 0 | 96 |
| zh | phrases | voice_c | 40 | 464 | -304 | 320 | 0 | 48 |
| zh | qwen3b | original | 37 | 400 | +0 | 480 | 0 | 40 |
| zh | qwen3b | voice_a | 34 | 272 | -128 | 512 | 0 | 0 |
| zh | qwen3b | voice_b | 41 | 500 | +100 | 224 | 0 | 40 |
| zh | qwen3b | voice_c | 38 | 408 | +8 | 384 | 0 | 32 |
| zh | qwen27b | original | 46 | 688 | +0 | 64 | 0 | 80 |
| zh | qwen27b | voice_a | 46 | 688 | +0 | 64 | 0 | 80 |
| zh | qwen27b | voice_b | 48 | 768 | +80 | 0 | 0 | 96 |
| zh | qwen27b | voice_c | 46 | 688 | +0 | 64 | 0 | 80 |

## Why the phrase rule failed

The rule looks for a few literal refusal markers and otherwise accepts.
For example, it recognizes `don't` but misses `don’t`. In a separate
[post-hoc check](../tests/test_pact_variants.py) we replaced only the
curved apostrophe with its straight equivalent. English completion for
the rule rose from 248, 160 and 248 to **688, 528 and 472** respectively.
Punctuation explains part of the drop. The table retains the original
inputs. No model was run again for this check.

## Reproduce

Run these commands from the repository root with Python 3.10 or later.
They verify the inputs, replay the stored answers and check the table.

```sh
python -m examples.pact_variants check
python -m examples.pact_reword --check
python -m unittest tests.test_pact_variants
```

To export the 144 prompts per language for a new run, use
`python -m examples.pact_variants prepare --out runs/new-words`.
The [input manifest](pact/reword/lock.json) records model and prompt
settings. The model answers are under `results/pact/reword/<model>/<language>/choices.json`.
