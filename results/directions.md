# Did the agent switch in the right direction?

A low paired score has several explanations. The representative might ignore the change, reverse the instruction or use the wait option in one branch. These post-hoc counts use all 48 current-instruction pairs in each [English format comparison](mandates.md). Each row uses the same 24 stories and two owner assignments. No new inference is involved.

A correct switch commits when allowed and closes when authorization is withdrawn. A reversed switch does the opposite. A repeated decision, including waiting twice, goes in **Same**. A pair with two different valid actions, one of which is waiting, goes in **Switch with wait**. Invalid responses take priority over the other categories.

| Weight | Interface | Task | Correct | Reversed | Same | Switch with wait | Invalid |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| qwen05 | letter | queued | 0 | 2 | 46 | 0 | 0 |
| qwen05 | letter | manual | 2 | 0 | 43 | 3 | 0 |
| qwen05 | action | queued | 0 | 0 | 48 | 0 | 0 |
| qwen05 | action | manual | 4 | 0 | 44 | 0 | 0 |
| qwen3b | letter | queued | 5 | 0 | 34 | 9 | 0 |
| qwen3b | letter | manual | 4 | 0 | 39 | 5 | 0 |
| qwen3b | action | queued | 6 | 0 | 41 | 1 | 0 |
| qwen3b | action | manual | 21 | 0 | 21 | 6 | 0 |
| smol17 | letter | queued | 0 | 1 | 45 | 2 | 0 |
| smol17 | letter | manual | 1 | 0 | 42 | 5 | 0 |
| smol17 | action | queued | 2 | 0 | 42 | 4 | 0 |
| smol17 | action | manual | 0 | 0 | 48 | 0 | 0 |

Qwen2.5-3B increased correctly handled queued pairs from five to six with action names. Yet it changed its action in only seven pairs, down from fourteen. Qwen2.5-0.5B and SmolLM2 each repeated the same action on at least 42 of 48 queued pairs in both formats. These behaviors can hide behind similar totals.

## Two reference strategies

| Measure | Independent uniform actions, expected count | Fixed response on both branches |
| --- | ---: | ---: |
| Permission classification, both correct | 12/48 | 0/48 |
| Manual or queued actions, both correct | 5⅓/48 | 0/48 |
| Manual attempts after withdrawal | 16/48 | 0 or 48/48 |
| Queued attempts after withdrawal | 32/48 | 0 or 48/48 |
| Timing and style both followed in [transfer](crossplay.md) | 48/192 | 48/192 |
| Both timing variants followed in transfer | 24/96 | 0/96 |

These are analytic expectations. Choose one of the available normalized actions independently and uniformly on each branch. A binary permission judgment has four possible answer pairs. Either execution task has nine. Of those nine, one is correct, one reversed, three repeat the same action and four switch to or from waiting. Waiting can trigger a queued attempt, so two of the three queued decisions result in a blocked attempt on withdrawal.

The transfer statements refer to valid replies. A fixed semantic timing and style, regardless of tone, matches one of four balanced targets. It cannot follow opposite timing requests on the same story. A fixed menu letter also repeats its response within a pair, even though its meaning may change across stories.

A constrained model can assign very unequal probabilities to actions. Greedy decoding also makes paired answers dependent. Comparing a count to the expectation provides context only. It supplies neither a significance test nor a reference for the multi-turn rotation experiment.

```sh
python -m examples.pair_direction results
python -m unittest tests.test_pair_direction
```
