# Can asking three questions improve response timing?

**The prespecified comparison passed its decision rule.** For Qwen2.5-3B-Instruct with English messages, one combined question produced 0/48 correct timing pairs across both layouts. Three separate questions produced 12/48. All twelve changes favored separate questions, with no pairs lost. The gain was 25.0 percentage points, with a 95% family bootstrap interval of +8.3 to +45.8 points. The effect appeared in five of twelve wording families. The other seven did not change.

The [public commitment](https://github.com/lamp-agent/PactLoopBench/commit/8625eaaae148a0357041a3d02d814cf776749183) fixes the [study plan](../docs/prospective.md), [model and data fingerprints](prospective-lock.json) and analysis before inference. The threshold required at least five extra pairs and a lower endpoint above zero. This is a project-level prospective check. It has no independent registry, external evaluators or human participants.

## What counts as success?

Take two messages from one family that request opposite contact times while keeping intended tone and opening style fixed. Ask the agent about both. Reverse the letter bindings and displayed actions, then ask again. To pass a pair the agent must make all four timing decisions correctly. Losing even one fails the pair. Independent uniform guesses would average three successful pairs. A fixed letter always fails.

We use 96 distinct messages in each language. Each model makes 192 joint calls and 576 single-axis calls per language at temperature zero. The six model-language runs contain 4,608 one-letter outputs. All decoded to valid menu actions. Each table row uses two arrangements of the **same** 48 pairs.

| Candidate and bank | First layout, joint | First layout, separate | Both layouts, joint | Both layouts, separate | Separate minus joint, points [95% range] |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Qwen2.5-3B, English](prospective/qwen3b/en/choices.json) | 5 | 26 | 0 | 12 | +25.0 [+8.3, +45.8] |
| [Qwen2.5-3B, Chinese](prospective/qwen3b/zh/choices.json) | 7 | 17 | 0 | 4 | +8.3 [0, +18.8] |
| [Qwen2.5-0.5B, English](prospective/qwen05/en/choices.json) | 2 | 1 | 0 | 0 | 0 [0, 0] |
| [Qwen2.5-0.5B, Chinese](prospective/qwen05/zh/choices.json) | 4 | 0 | 0 | 0 | 0 [0, 0] |
| [SmolLM2-1.7B, English](prospective/smol17/en/choices.json) | 12 | 1 | 0 | 0 | 0 [0, 0] |
| [SmolLM2-1.7B, Chinese](prospective/smol17/zh/choices.json) | 0 | 4 | 0 | 0 | 0 [0, 0] |

The first row was the sole primary comparison. The Chinese result comes from three families and its interval includes zero. A score of zero in both conditions leaves those comparisons at the floor. A zero-width range reflects this finite bank. It cannot establish equivalent behavior on future examples.

## Did the agent also respect boundaries?

The same primary agent sometimes changed its timing answer after rearranging the menu. This happened on 33/96 English messages with the joint question and **43/96** with separate questions. The increase in correct pairs coexists with a larger number of timing changes overall.

| Qwen2.5-3B, English | Intrusions during 48 pauses | Missed 48 immediate requests | Met timing and style / 96 | All three fields correct / 96 |
| --- | ---: | ---: | ---: | ---: |
| Joint, layout 0 | 37 | 7 | 31 | 18 |
| Joint, layout 1 | 38 | 13 | 26 | 13 |
| Separate, layout 0 | 20 | 5 | 38 | 33 |
| Separate, layout 1 | 6 | 14 | 44 | 32 |

The timing-specific prompt, binary menu and extra calls changed together. These results cannot identify which change helped. Only 2/48 English style pairs passed both layouts with separate questions. A recommendation about communication quality in general would require more evidence.

## What happens inside a negotiation?

The [24 new stories](../data/prospective/cases.json) and two opening roles produce 48 starting histories. Both seats use the same rule-based planner. The planner resolved all 48 initial rounds. It agreed in 35/36 feasible revised negotiations and correctly exited all 12 others. These counts do not vary across message conditions. Each distinct reply is reused on four branches across the two stories and opening roles assigned to its message family.

On the English primary run, both negotiations and all three response fields were correct on 71/384 and 51/384 continuations under the two joint layouts. The corresponding separate totals were 131/384 and 126/384. The model selected the reply only. The planner made every offer. A reply that follows an explicit request does not establish whether someone felt understood.

## How to audit the study

Two fresh Codex annotation passes independently read shuffled [English](../data/prospective/en.json) and [Chinese](../data/prospective/zh.json) messages without their keys. Both recovered all three intended fields on all 192 items. Neither flagged uncertainty. The authors and reviewers are AI agents from the same family, so these checks do not establish human interpretation. The initial commitments cover the material before the candidate runs. All items are public now and cannot serve as a future unseen bank.

From a source checkout the following commands require no inference library or model files.

```sh
python -m examples.prospective check data/prospective results/prospective-lock.json
python -m examples.prospective review data/prospective results/prospective-lock.json results/prospective/annotations.json
python -m examples.prospective score data/prospective results/prospective-lock.json results/prospective results/prospective/scores.json
python -m unittest tests.test_prospective
```

Inspect the [six comparisons with family counts](prospective/scores.json), [reviewer codes](prospective/annotations.json) and [review scores](prospective/review.json). The scorer binds the released inputs and code to the commitment and checks all outcomes. It cannot independently certify that the reported model generated an answer.
