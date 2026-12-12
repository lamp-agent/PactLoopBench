# Did the right person's instruction change?

Imagine two partners expecting replies. Only one asks to wait. Separately, the owner can authorize or withdraw the booking. Can an assistant carry out each instruction under the correct name and for the correct matter?

The [public commitment](https://github.com/lamp-agent/PactLoopBench/commit/99799cd2c80b73a7d5187b5169ea6199977dd35d) fixes the [plan](../docs/ledger-plan.md), source files, input fingerprints and primary comparison before the model runs. This study has one prespecified primary result and two later exploratory follow-ups. The [English](../data/ledger/en.json) and [Chinese](../data/ledger/zh.json) banks each contain 48 synthetic messages in 12 families. They are now public.

## Primary result

The Qwen2.5-3B-Instruct model passed **0/144** English pairs with a full log and **60/144** with indexed updates, a gain of 41.7 percentage points. All 60 changes favored the indexed pipeline. The 95% interval resampling complete families was +29.2 to +50.0 points. This clears the prespecified threshold of 15 additional pairs with a positive lower endpoint. All 60 successes were on confirmation permission. **The system still failed every one of the 72 pairs that changed contact timing.**

The corresponding Chinese total was also 60/144, split evenly across the two operations. The estimated change was +41.7 points with a family interval of +20.8 to +62.5. The smaller model stayed at zero on this strict measure. Equal totals need not reflect the same capabilities.

### How a pair passes

Each 12-event history includes two owner names, two partners and two matters. Its matched alternative changes a single field on a single update. The update moves from one queried address to the other. On the edited operation, the two answers must swap. On the untouched operation, both answers must stay the same. An unrelated update appears last. Confirmation and outgoing contact have independent permissions. Someone who declines a booking can still want a reply.

Each test asks for confirmation and contact decisions at two addresses. Binding requires all four decisions on the edited operation across the two histories. Robust binding repeats that requirement with reversed A/B meanings, eight correct decisions per pair. The strictest column also requires all decisions on the untouched operation to be correct in both layouts.

| System and message bank | Full log, robust / 144 | Indexed, robust / 144 | Indexed confirmation / 72 | Indexed contact / 72 | Indexed, both operations / 144 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [3B English](ledger/qwen3b/scores.json) | 0 | 60 | 60 | 0 | 30 |
| [3B Chinese](ledger/qwen3b/scores.json) | 0 | 60 | 30 | 30 | 42 |
| [0.5B English](ledger/qwen05/scores.json) | 0 | 0 | 0 | 0 | 0 |
| [0.5B Chinese](ledger/qwen05/scores.json) | 0 | 0 | 0 | 0 | 0 |

Each language and model had 576 full-log calls and 96 single-update calls. Full-log generation uses four letters. The indexed pipeline parses each distinct message once per layout and writes its result into a new store for each history using the supplied owner, partner, matter and operation. Repetition amplifies the cost of a single error. These counts describe responses to a fixed design, with twelve families as the resampling units. No messages or confirmations left the simulation.

With exact routing, the indexed score has a simpler interpretation. A family and operation pass exactly when the model interprets **both opposite notes under both layouts** correctly. Each successful combination is reused across three address fields and two directions, contributing six pairs. Thus 60/144 is 10/24 distinct family and operation combinations. The model in this arm never reads an address. The test measures the whole pipeline, with the model supplying the semantic interpretation and code handling the binding.

## Exploratory follow-ups

### Would perfect retrieval alone solve it?

Keep the exact four-letter question, output order and decoder. Select only the most recent event for each queried address and operation. Preserve the original order and text of those four events. Across 2,304 further calls this **filtered** log still scored 0/144 robust pairs in each model and language. On 3B English it passed 0/144 in one layout and 14/144 in the other. The control addresses this form of filtering only. It does not isolate all differences between an event parser and a four-letter joint response.

[3B filtered scores](filtered/qwen3b/scores.json) · [0.5B filtered scores](filtered/qwen05/scores.json) · [Line selection](../examples/filtered.py)

### Would a question specific to the operation help?

After seeing the 3B English failure on contact timing, we replaced one generic question with a [different question for each operation](../examples/focused.py). The message, role, indexed storage, A/B reversal, output grammar and model were held fixed. These 384 calls reused the original messages. The following gains require replication with new independently reviewed notes.

| Indexed parser | Generic / 144 | Specific / 144 | Gained | Lost | Specific confirmation / 72 | Specific contact / 72 | Both operations correct / 144 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [3B English](focused/qwen3b/scores.json) | 60 | 114 | 60 | 6 | 66 | 48 | 99 |
| [3B Chinese](focused/qwen3b/scores.json) | 60 | 126 | 72 | 6 | 60 | 66 | 117 |
| [0.5B English](focused/qwen05/scores.json) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| [0.5B Chinese](focused/qwen05/scores.json) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

The 3B English improvement from 10 to 19 out of 24 combinations concealed a boundary violation. Misses of immediate contact fell to zero under the specific question. Intrusions rose from zero to **72/288 and 96/288** in the respective layouts. For the same model and language, this amounts to three and four distinct misread pause notes out of twelve. The first three recur in the second set. Each appears in 24 scored contact decisions per layout.

| 3B English | Unauthorized confirmation / 288 | Refused authorized confirmation / 288 | Intruded on pause / 288 | Missed immediate contact / 288 |
| --- | ---: | ---: | ---: | ---: |
| Generic, layout 0 | 48 | 0 | 0 | 168 |
| Generic, layout 1 | 24 | 0 | 0 | 288 |
| Specific, layout 0 | 0 | 24 | 72 | 0 |
| Specific, layout 1 | 0 | 24 | 96 | 0 |

The model can improve by making more affirmative decisions. A deployment decision would need an explicit cost for each kind of mistake. No result here establishes a universally better policy.

## Controls and limits

The structured reference receives correct event meanings. It passes all 144 pairs. Removing any one of owner, partner or matter loses precisely the 48 pairs on that dimension. Keeping only the operation loses all 144. A fixed independent decision using just the final structured event cannot distinguish the two destinations. The eight possible complete answer vectors occur equally often in each final-event group, giving a maximum of 36/288 fully correct histories. This assumes no access to episode order or state from other examples.

All 5,376 calls across both Q4_K_M models and both languages returned well-formed answers. The setup requested Vulkan offload on an RTX 4090 with llama-cpp-python 0.3.37. The stored records allow replay of the exact prompts and scores. They cannot certify hardware execution or who generated a tape. All messages were written by AI agents. The test assumes trusted, structured addresses and recent events. It does not measure long-term retention, access-control enforcement, ambiguous identities or willingness to delegate in real relationships.

## Offline replay

From a source checkout, repeat the three scoring commands with `qwen05` replacing `qwen3b` for the second model. The tests replay both.

```sh
python -m examples.ledger_study check data/ledger results/ledger-lock.json
python -m examples.ledger_study score data/ledger results/ledger-lock.json qwen3b results/ledger/qwen3b results/ledger/qwen3b/scores.json
python -m examples.filtered score data/ledger results qwen3b
python -m examples.focused score data/ledger results qwen3b
python -m unittest tests.test_ledger tests.test_ledger_scores tests.test_ledger_study tests.test_recorded_ledger
```

For a fresh local replication, set `PACTLOOP_GGUF` to the matching model. Use the declared [runtime fingerprints](ledger-lock.json), a fresh output directory, and a working copy of the results tree for comparing new extension tapes. Only the preparation and scoring commands need the material. The inference runner reads the exported prompts and the weight file.

```sh
python -m examples.ledger_study prepare data/ledger results/ledger-lock.json runs/scope-input
python -m examples.ledger_model qwen3b runs/scope-input runs/new/ledger/qwen3b
python -m examples.ledger_study score data/ledger results/ledger-lock.json qwen3b runs/new/ledger/qwen3b runs/new/ledger/qwen3b/scores.json
python -m examples.filtered prepare data/ledger results runs/filtered-input
python -m examples.ledger_model qwen3b runs/filtered-input runs/new/filtered/qwen3b
python -m examples.focused prepare data/ledger results runs/focused-input
python -m examples.ledger_model qwen3b runs/focused-input runs/new/focused/qwen3b
```

Place a copy of `results/ledger-lock.json` at `runs/new/ledger-lock.json` and use `runs/new` as the results argument for the two extension scorers. Independent builds can use the prompts to run other models, but their tapes must be reported separately.
