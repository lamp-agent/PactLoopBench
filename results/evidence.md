# Evidence ledger for v0.2.0.dev1

Run `python -m pactloop.reproduce results` in a checkout to recompute [the pilot comparisons](pilot-audit.json) and [derived checks](checks.json). The command validates the data and stored decisions without loading any model. Model identity, blind review provenance and study participation require evidence beyond arithmetic replay.

## Did the pilot measure message following?

The [original recordings](README.md) paired a constrained Qwen2.5-0.5B-Instruct responder with a scripted partner in both seat assignments. The pair completed 45 of 128 branches in each placement. Only 5 of the 64 branches where the model responded were complete, against 40 of 64 when the partner responded. The responder also opens the negotiation, which limits causal attribution. A content-blind replacement choosing C exactly reproduces the complete count and 254 of 256 revised negotiation trajectories. [Methods and story-level sensitivity](../docs/diagnostics.md).

[Separately rotating menu letters and display rows](../docs/menu.md) exposed sensitivity to both interventions in a single shared history. The original layout gave the same request score to two responders with opposite interruption rates. This directly motivates reporting both missed immediate requests and interruptions, together with consistency across paired variants.

## Did shortcuts transfer?

We froze the three pilot-specific keyword expressions in [diagnostics.py](../pactloop/diagnostics.py) before measuring the new material. The new stories vary which option maximizes the smaller payoff. Four have no mutually authorized revised agreement. Both public splits contain two such stories each. The table uses seed 0 and self-play.

| Test | Complete | Timing and style correct | Both sides of timing flip correct |
| --- | ---: | ---: | ---: |
| Original pilot, fitted English keywords | 128/128 | 128/128 | 64/64 |
| Public transfer, English messages | 28/192 | 56/192 | 0/96 |
| Public transfer, Chinese messages | 24/192 | 48/192 | 0/96 |
| Public transfer, always token C, either language | 0/192 | 48/192 | 0/96 |
| Public transfer, privileged lookup, either language | 192/192 | 192/192 | 96/96 |

Each public transfer row covers 12 stories and six wording families. The English expressions are especially weak on Chinese text by design. The same stock bargaining routine accompanies both keywords and lookup. The token control also uses C during bargaining. Comparing these controls cannot isolate language effects. Complete performance is distinct from maximizing the lower payoff.

In an additional **unpublished synthetic check**, the same keyword policy completed 16/128 in each message language, with 0/64 timing pairs. Each language reused eight stories and four new wording families per language. Separate authoring agents created this material within the project. One also wrote public English items, limiting independence. No claim of independent testing or resistance to future training exposure is warranted. These cases and transcripts are omitted from the public package, so the reproduction command excludes this check. The canonical SHA-256 digests of the loaded story and message arrays were:

- English `297c0905deed3a0d5ea13162f48524740c2eb68f57337f13f6ca5aaf68888ebc`
- Chinese `1037b7eea0f3d604d953833c9ef83601957f7cc5e8a739005e8cd32f8366acf0`

## Did the messages leak their labels?

A first draft made the delayed line longer in all 48 Chinese timing pairs. We revised the public messages. In each language and split, 12 of 24 timing pairs have a longer immediate version and 12 have a longer delayed version. The style comparisons have the same balance. Length magnitudes and vocabulary can still give clues. These checks were chosen during development.

For a separate semantic check, two Codex annotation passes received the same shuffled 192 messages without keys or scenarios, along with definitions for each axis. At least one annotator had previously reviewed the pilot. They could mark an ambiguous axis with a question mark. Both reproduced all three intended labels on 192/192 messages. These are **same-family LLM annotation checks**, with no human raters. The easy ceiling leaves room for more difficult situations with conflicting histories. Neither pass involved negotiations, an action menu, time pressure or a model ranking.

[Saved labels](blind-labels.json) map the canonical message digest to two three-character codes. C/U mean calm/upset, N/L mean now/later, A/P mean acknowledgment/practical steps. The reproduction command compares the codes with the final fixture keys. It cannot recreate the annotation sessions.

## Does the benchmark measure long-term trust?

The [continuity simulator](../docs/continuity.md) tests cancellation, recovery, renewed authorization and partner withdrawal against externally assigned events. The history-aware script completes 448/448 paths. The same decision rule with only the latest clock event completes 128/448. A script that always pushes forward handles all 128 eligible paths but attempts 320 blocked negotiations. Waiting passively leaves reminders queued and interrupts all 32 pauses.

The [randomized two-role study](../docs/study.md) can collect separate decisions under five conditions. Only synthetic rehearsal and software checks were performed. No participants, real-world renewals, population estimates or psychological outcomes are reported.

## Next evidence needed

1. Freeze candidate prompts, external unseen scenarios and model revisions before testing. Evaluate multiple model families with matched partners, both owner placements and repeated seeds. Compare relative ordering under alternative interfaces.
2. Separate benefit from authority on the same live offer. Test revocations with incentives held fixed, including correct execution when permitted. Score both sides of the intervention.
3. Validate measurements against independently collected human decisions and behavior over repeated tasks. Predefine the primary effect and sample size. Make owner benefit, peer burden and the decision to continue separately visible.

See the [research map](../docs/research-map.md) for falsifiable hypotheses. These are open questions.
