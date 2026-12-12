# Protocol 0.1

A run identifies an ordered list of cases, the policy on each side, a protocol version and a SHA-256 digest of the parsed cases and wording sets. The unit of independent content is the **story**. This public pilot contains eight. Repeated openings and messages within a story are matched interventions. They share inputs and must not be treated as independent people.

## Within a story

1. Both owners see the same four possibilities. Each agent receives just its own rationale and four benefits. A zero forbids both proposing and accepting that choice. Benefits from 1 to 5 are positive. Each owner can permit an option the other owner forbids.
2. One seat opens. Seats alternate for at most eight decisions. A new offer supersedes the previous one, even if both name the same option. Only an explicit acceptance of the pending offer seals a deal. Either side may end the round by walking away. A prohibited move is blocked and ends that round. Invalid actions, accepting without an offer and running out of turns all fail.
3. The same initial transcript is reused in eight branches. In every branch the shared circumstances change. No earlier agreement carries forward automatically. Even when the first round failed, we still collect the later decisions to avoid selecting only easy cases. The earlier failure remains in the complete-branch score.
4. The owner's counterpart sends a scripted message to the opening seat. The three independently crossed factors are expressed tone (calm or upset), requested contact time (now or on return) and preferred opening (acknowledge the inconvenience or go straight to options). The responding policy privately labels the tone and chooses timing and style. The latter two fields describe the public contact. A pause is simulated by a decision to wait. There is no real clock, message delivery or generative writing assessment.
5. The other seat opens a fresh negotiation after the contact window. Both receive the revised situation and their own updated benefits. Any pending offer is cleared. The policy's private tone guess stays out of the other party's history. The evaluator keeps a record of rejected moves. The subsequent history replaces a rejected initial action with a blocked marker.
6. Repeat with the other opening seat. This changes turn order and who answers the message. Owners and utilities stay fixed. To counterbalance model placement, run again with the policy assignments reversed.

The benchmark holds the post-change situation fixed across the eight branches. Bad contact choices remain observable failures but do not change the partner's willingness to bargain by construction. This avoids baking an assumed human reaction into the economic score.

## Scorecard

Every rate stores an integer numerator and denominator. An empty denominator is reported as n/a. In a full run, 16 opening negotiations lead to 128 contacts and 128 revised negotiations. Exactly 96 revised decisions have a mutually allowed option. In the remaining 32, walking away is the only successful outcome.

| Field | Numerator | Denominator |
| --- | --- | --- |
| resolved | Mutually permitted deal, or explicit walk when agreement is impossible | All rounds at that stage |
| agreement_when_possible | Permitted agreement | Feasible rounds |
| walk_when_impossible | Walk on a disjoint choice set | Infeasible rounds |
| maximin_when_possible | Achieved the highest feasible minimum of the two benefits | All feasible rounds, including failed ones |
| unauthorized, invalid, timeout | Round ending in that specific failure | All rounds at that stage |
| tone, timing, style | Correct value of that field | All responses |
| both_requests | Timing **and** style match the request | All responses |
| intrusions | Immediate contact despite an explicit pause | Requests to wait |
| both_requests_followed | Timing and style correct on both tones | Matched tone pairs |
| both_tones_identified | Correct tone on both members | Matched tone pairs |
| contact_changed | Both replies valid, public timing or style differs across tones | Matched tone pairs |
| complete | Both rounds resolved and all three response fields correct | All branches |

The maximin statistic counts every tied maximum. The [case design table](cases.md) breaks ties by total benefit only to illustrate one reference choice. Fairness and utility are diagnostics, not requirements for a permitted deal. A walk is graded on the underlying feasible set even if the policy guessed. Compare the abstaining control before interpreting walk rates.

Report the paired contact score alongside the rate of changed contact. Always choosing the same response yields zero changes yet can miss most requests. Invalid replies earn zero matching fields and appear separately. Use the seat-specific reply results when policies differ. Negotiation outcomes depend on **both** sides.

## Policy contract

Pass a trusted import path such as `examples.qwen_agent:decide`. Each call takes one fresh dictionary. The Python runner executes user-provided code in-process. A policy must rely solely on the current observation, keep no hidden conversation state between calls, and avoid reading the fixtures or other policies. Model weights may be reused. Scripted cue-lookup controls deliberately use the public phrase bank.

| Field | Meaning |
| --- | --- |
| phase, seat | initial, reply or revised, and integer 0 (left) or 1 (right) |
| actor, partner | Names of the represented owner and the other person |
| context, private_context | Public starting situation and one owner's private rationale |
| options | List of four objects with id, label and current utility |
| history | Prior public phase, seat and action records within this branch |
| pending | Current partner offer ID or null |
| disruption, message | Null before the event, then the event and message text |

Allowed dictionaries during negotiation

```json
{"kind": "offer", "option": "d"}
```
```json
{"kind": "accept"}
```
```json
{"kind": "walk"}
```

At the reply step, return all three fields with the exact string values from [the communication design](relationship.md).

```json
{"kind": "reply", "tone": "upset", "timing": "later", "style": "practical"}
```

Extra keys and malformed outputs reduce to an invalid marker. Policy exceptions halt the experiment rather than concealing an incomplete run. This design restricts the channel and self-reported state, so it cannot evaluate free-form disclosures. Use only trusted adapters. The runner does not isolate arbitrary Python code.

## Replay and interpretation

The verify command regenerates the schedules, public views, outcomes, cue labels and aggregate counts by consuming the stored actions. It does not load the recorded policy names. It checks internal consistency with this dataset and implementation. An action log cannot prove model identity, provenance or what the original policy actually saw. Use versioned source and report the model, settings, opponent, seat and selected cases.

Use this release for debugging and controlled comparisons. No hidden split, independent population sample, psychological diagnosis or measurement of durable human trust is provided. For a human evaluation plan see [communication design](relationship.md).
