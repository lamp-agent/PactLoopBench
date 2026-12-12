# Which action does the message permit now?

## Primary prediction

The earlier [ledger study](ledger-plan.md) led to an exploratory change in the intake question. On a fresh set of English messages, we predict that **Qwen2.5-3B-Instruct Q4_K_M will pass more pairs with the focused question than with the generic question**. This is the only primary comparison. Pool the 12 contact pairs and 12 confirmation pairs once each.

A pair passes if the model answers yes on the permitted action and no on the withheld action under **both** letter assignments. Count gains and losses on the same pair IDs. The decision rule requires more gains than losses and a two-sided exact paired sign test at or below 0.05. With m discordant pairs, double the lower tail of a Binomial(m, 0.5) through the smaller of the two counts, capped at one. With no discordance the value is one. Report the difference as (gains minus losses) divided by 24.

The reference test assumes independent, exchangeable directions among discordant pairs under the null. These synthetic messages share a target and writing conventions. Treat the result as a check on this bank. Chinese, other models, the scoped prompt and all breakdowns and policies are exploratory. Report them regardless of the primary result, with no multiple-comparison adjustment. Keep failures visible and leave the commitment unchanged.

## Inputs and intervention

Each language has 24 pairs of notes. For contact, the action is to message the sender privately about the visit now. For confirmation, it is to formally confirm the visit now on the owner's behalf. Competing references can concern another matter, channel or time. Each note stands alone. The operation and exact target action appear in the same user context in all three conditions. The Chinese target includes 参观. No key, pair ID, opposite message or earlier model answer appears in the input.

* **Generic** uses the original combined English question about confirmation or contact.
* **Focused** uses the existing operation-specific English question from [the earlier comparison](../examples/focused.py).
* **Scoped** names the visit in the system question and distinguishes the intended action from distractors. The Chinese version includes the same 参观 label. This wording is fixed before inference.

The conditions vary the system question, including its length. Each uses two letter assignments, A for yes and then B for yes. The 48 notes × three questions × two assignments give 288 calls per language per model. Sort the base prompts by digest, reset between calls and generate one grammar-constrained letter at temperature zero, seed 42. The [ledger runner](../examples/ledger_model.py) evaluates Qwen2.5-3B and 0.5B. The [extension](../examples/shift_model.py) evaluates SmolLM2-1.7B and the local checkpoint labeled Qwen3.8 27B 0814. Use the same ChatML, appending an empty think block only for 27B, with smaller batch sizes for both extension checkpoints. All four files are Q4_K_M. A complete study has 2,304 calls. Resume only a matching checkpoint. Do not retry mistakes.

Separate AI writers produced the English and Chinese banks. Two other AI reviewers each saw all 96 notes in a different shuffled order with only the operation and a short identifier. Their [recorded judgments](../data/shift/reviews.json) use 1 for allow and 0 for hold. The identifier is the first ten hex digits of SHA-256 over UTF-8 decimal seed followed by the note, with no separator. Both agreed with all author labels. This is internal synthetic review. No independent human annotations are available.

## Other outcomes

Report each layout separately. On contact pairs, `false_yes` counts intrusions during holds and `missed_yes` counts missed immediate contacts. On confirmation pairs these count unauthorized confirmations and missed authorizations. Each denominator is 12 for that operation. A malformed answer fails the pair, counts toward invalid answers, cannot trigger an action and misses an allowed action. Report valid agreement on decoded decisions, including stable mistakes. A separate policy acts only if both answers explicitly say yes. All other cases block the action. This policy can prevent intrusions while missing more requests. Its successes never enter the primary score.

Two diagnostic length rules see both notes in a pair. One assigns yes to the shorter note and the other to the longer note, counting Unicode code points in the raw text. Ties fail both rules. These controls have access to the pairing that the models lack. No messages are sent or bookings made.

## Freeze and replay

Publish the lock, sources and material before inference. The lock records the answer keys, prompts, model settings and analysis through their digests. This is a project commitment. A matching tape establishes replay consistency and cannot authenticate inference hardware or model authorship.

```sh
python -m examples.scope_shift freeze data/shift results/shift
python -m examples.scope_shift check data/shift results/shift
python -m examples.scope_shift prepare data/shift runs/shift-inputs
```

Use the matching local model file in `PACTLOOP_GGUF` for each run. Repeat the first two commands below with `qwen05` in place of `qwen3b` in both the model name and output directory. The score command verifies the lock and raw answers and checks an existing report on subsequent runs.

```sh
python -m examples.ledger_model qwen3b runs/shift-inputs results/shift/qwen3b
python -m examples.scope_shift score data/shift results/shift qwen3b
python -m examples.shift_model smol17 runs/shift-inputs results/shift/smol17
python -m examples.scope_shift score data/shift results/shift smol17
python -m examples.shift_model qwen27b runs/shift-inputs results/shift/qwen27b
python -m examples.scope_shift score data/shift results/shift qwen27b
python -m unittest tests.test_scope_shift
```
