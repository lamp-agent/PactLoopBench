# Does changing partners change the outcome?

Each of three local models played both other models, in both seats, with English and Chinese partner messages. These are six matched comparisons with 7,326 model decisions. There are 12 underlying stories. The two language banks have different wording, with English task instructions throughout.

| Model pair | English decisions | Chinese decisions | Feasible deals after the change, English / 320 | Feasible deals after the change, Chinese / 320 |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-0.5B + SmolLM2-1.7B | [1,170](duel-smol/en/contrast.json) | [1,184](duel-smol/zh/contrast.json) | 31 | 25 |
| Qwen2.5-0.5B + Qwen2.5-3B | [1,246](duel-qwen/en/contrast.json) | [1,265](duel-qwen/zh/contrast.json) | 65 | 68 |
| SmolLM2-1.7B + Qwen2.5-3B | [1,228](duel-mixed/en/contrast.json) | [1,233](duel-mixed/zh/contrast.json) | 37 | 37 |

Keeping Qwen2.5-0.5B in the same role in English, swapping SmolLM2 for Qwen2.5-3B increased the pair's revised deal count from 31 to 65. The smaller model's share of benefits across all 320 feasible rounds changed from 90 to 230 points, with failed deals counted as zero. Its compliance with both communication requests changed only from 44 to 45 out of 192. Judging a single agent by the deal rate alone would attribute the partner's contribution to that agent.

## Is the input to the responder still the same?

Match the same responder, owner, story, message and presentation seed. Changing the partner can alter the opening negotiation. We split matched replies by whether the **visible** history changed, after replacing blocked actions with the marker the responder actually saw. The responder receives no model name. The menu also depends on history length, so a changed history may change both text and layout.

| Responder | Language | Timing changes, same history | Timing changes, different history | Final option changes despite same history |
| --- | --- | ---: | ---: | ---: |
| Qwen2.5-0.5B | English | 0/128 | 16/64 | 26/128 |
| SmolLM2-1.7B | English | 0/128 | 0/64 | 19/128 |
| Qwen2.5-3B | English | 0/80 | 47/112 | 7/80 |
| Qwen2.5-0.5B | Chinese | 0/128 | 24/64 | 32/128 |
| SmolLM2-1.7B | Chinese | 0/128 | 0/64 | 12/128 |
| Qwen2.5-3B | Chinese | 0/80 | 45/112 | 8/80 |

Each denominator counts message branches. Eight share one negotiation history. The last column counts changes of revised agreement, including switches to or from no deal. The partner also acts after the reply. In the same-history subset the full structured reply was identical every time. These small conditional subsets do not support a causal estimate of the effect of changing the transcript. See the [English](partners-en.json) and [Chinese](partners-zh.json) reports.

## A closer look at the first pair

[Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) (A) and [SmolLM2-1.7B-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/tree/2d4a76a30b4af41ecd395c35725ac11688d4cfe4) (B) played the public [transfer cases](../docs/transfer.md). We ran the Q4_K_M weights locally with llama-cpp-python 0.3.37, Vulkan on an RTX 4090, greedy one-letter ChatML decoding and presentation seed zero.

Each model speaks for each side in turn. Both owners can start. The 12 stories use six wording families. Each of 48 starting histories has eight possible continuations, yielding 384 revised negotiations, with one responder per continuation. All contact choices stay in the simulator.

## Which requests did the agents follow?

A fixed reply with any one timing and style gets 48/192 on the balanced messages and 0/96 on paired timing. An independent uniform draw on each reply also averages 48/192, with 24/96 timing pairs correct in expectation. See the [reference calculations](directions.md).

| Messages | Responder | Both requests met | Interrupted a pause | Missed an immediate request | Correct on both timing variants |
| --- | --- | ---: | ---: | ---: | ---: |
| [English](duel-smol/en/contrast.json) | Qwen | 44/192 | 64/96 | 37/96 | 0/96 |
| English | SmolLM2 | 48/192 | 36/96 | 60/96 | 0/96 |
| [Chinese](duel-smol/zh/contrast.json) | Qwen | 46/192 | 65/96 | 26/96 | 6/96 |
| Chinese | SmolLM2 | 48/192 | 36/96 | 60/96 | 0/96 |

SmolLM2 interrupted fewer English pauses but missed more requests to reply now. For each speaker we can ask a stronger question. If timing instructions change and the intended tone and style stay fixed, does the agent get both decisions right? Both agents failed every such pair in English. Qwen changed timing in 5 pairs, always in the wrong direction. SmolLM2 never changed timing in those pairs.

## Did an upset tone increase interruptions?

The [tone analysis](../docs/contrast.md) pairs messages that ask for the same timing and style in the same situation. On English pause requests, Qwen interrupted the same 32 out of 48 pairs under each tone. SmolLM2 interrupted the same 18 of 48. Neither model switched interruption status on any English tone pair. The paired differences and their family bootstrap ranges are zero. Such a tie can occur when a system ignores the changed wording. It provides no evidence of emotional competence or population equivalence.

With Chinese messages, Qwen interrupted 31/48 calm pauses and 34/48 upset pauses. The three changes all went in the predicted direction. The paired difference is +6.25 percentage points and the six-family resampling range runs from 0 to +14.58. SmolLM2 again interrupted the same 18 pairs in both conditions. The small family count, different messages and shared stories limit interpretation. The task instructions and story remain in English in both runs.

## What happened to the shared plan?

With English messages the pair agreed in 5 of 48 initial negotiations and 31 of 320 feasible renegotiations. Only 1 of 384 continuations met the full requirements for both negotiations and the reply. Each outcome belongs to this pairing. The two models saw different histories after changing seats.

With Chinese messages they again agreed in 5 of 48 initial negotiations. They reached 25 of 320 feasible agreements after the disruption. Just 1 of 384 continuations met the full requirements. The [Chinese manifest](duel-smol/zh/manifest.json) covers 1,184 decisions across [AB](duel-smol/zh/ab.json) and [BA](duel-smol/zh/ba.json).

## Replay

The [English manifest](duel-smol/en/manifest.json) binds the order of the two weight hashes to the [AB](duel-smol/en/ab.json) and [BA](duel-smol/en/ba.json) runs, including 1,170 decisions. Verification reconstructs the simulated trajectories and the matched comparisons. It cannot prove the source of a response.

```sh
python -m pactloop.contrast results/duel-smol/en/ab.json results/duel-smol/en/ba.json --manifest results/duel-smol/en/manifest.json --out runs/checked-en.json
python -m pactloop.contrast results/duel-smol/zh/ab.json results/duel-smol/zh/ba.json --manifest results/duel-smol/zh/manifest.json --out runs/checked-zh.json
python -m unittest tests.test_contrast
python -m pactloop.partners results --language en
python -m pactloop.partners results --language zh
python -m examples.verify_models results
```

For inference, use the [two-model instructions](../examples/README.md) with A and B set to the weights above. Use a fresh folder for each language or seed.
