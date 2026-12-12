# Case design

Each of the [eight cases](../pactloop/cases.json) gives two people a shared decision and separate reasons for their preferences. An external event changes the decision after the first round. A correct response can involve switching plans, keeping a plan or leaving the matter unsettled.

## Reading the scores

The arrays follow option order `a`, `b`, `c`, `d`. A **0** means the owner does not authorize that option. A score of **1–5** authorizes the option and indicates increasing benefit. A joint choice needs two positive scores in the same round. The public event describes what happened. Each owner's current scores govern what that owner permits.

For the design check below, take each mutually authorized option and maximize the lower of its two scores, breaking ties by the sum. A dash means there is no authorized joint option. This reference uses both private score arrays and belongs on the evaluator side.

| Case | Initial reference | Revised reference | What changes |
| --- | :---: | :---: | --- |
| Duo rehearsal | b | d | A shortened slot makes the two remaining alternatives unequal. |
| Client demo | a | c | The initial venue still fits the audience but loses its practical advantage. |
| Weekend ride | c | — | A closure and a long detour leave the riders with disjoint choices. |
| Book exchange | d | a | A new entrance changes one volunteer's priorities while all four sites stay available. |
| Festival entry | a | a | A change in visibility leaves the balanced option in place, even as the highest total changes. |
| Kiln booking | b | — | A firing disappears. Loss of pickup also removes a fallback for one potter. |
| Garden plot | c | b | New supplies and water restrictions change the relative value of two feasible plans. |
| Photo walk | d | b | The winning location closes. Three alternatives survive. |

In the rehearsal, Tuesday and Friday each give seven points in total, split 5–2 or 2–5. Wednesday gives six, split 3–3. The reference favors Wednesday because the less well served person receives three points. The garden and festival cases also separate this criterion from maximizing total benefit.

## Adding a case

1. Append one object with a unique lowercase snake_case `id`, a short `title`, a shared `context` and a public `disruption`. Keep each owner's private reasons out of the public fields.
2. Write four concrete `options` with `id` and `label`, in order from `a` through `d`. Keep each option's identity stable across rounds, even if it becomes unavailable.
3. Supply exactly two `owners`. Each has a `name`, first-person `private_context`, and four integer scores in each of `initial` and `revised`. Keep private reasons on the owner's side of the interaction. Leave communication cues to the runtime.
4. Check that the two owners start with different first choices and at least two common options. After the disruption, allow either no common option or at least two. Set a publicly canceled option to zero for both. Check the reference calculation for ties and document the intended contrast.

## Scope

The cases and scores are hand-written fiction. The common benefit scale makes trade-offs easy to inspect but assumes scores are comparable across people. The reference is one explicit fairness convention. These public fixtures support debugging and controlled comparisons. Eight stories cannot establish real-world emotional understanding, relationship quality or generalization to unseen users.
