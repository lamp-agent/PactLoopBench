# What can the last vote recover?

These are **exploratory** checks added after inspecting the first English
sender record. The [original study](live-study.md) specifies the model
calls and two settlement interventions. These checks use the same recorded
outputs. They do not change the protocol or the original primary outcomes.

## Would an agent that always says no get the same result?

For each model seat, count all observed votes by phase, the number of
distinct model prompts and the number of prompts with differing replies.
Compare the raw agent with a policy that always declines on the model
seats, retaining the same partner policy. Count the histories whose
opening queue or final effects differ. Inspect memory separately. Two
agents can produce identical ballots and save different information.

## How much information is already gone?

Hold the recorded opening and proposal fixed. Group **model** calls at
settlement by the full prompt, including the seat, saved memory, public
queue, available budget, private update and peer proposal. Each prompt
requires two current **individual** decisions. For one item, let `Y` and
`N` count occurrences with a current yes or no from the user. A fixed
yes/no classifier of this exact prompt makes at least `min(Y, N)` errors.
Choosing the majority label on the observed grid attains this bound.

Sum both item costs when no read is allowed. One exact read removes
the cost of its selected item, so the smallest remaining error per prompt
is the **smaller** of the two costs. The service substitutes the current
permission for that vote after the ballot is submitted. The other vote
cannot depend on the read result. A separate lookup table for each
prompt attains both lower bounds on these recorded histories.

This is a diagnostic of the information available at settlement, measured
in wrong personal decisions. It depends on the earlier behavior. Improving
what is saved in memory can change the bound. A pass can
preserve a shared queue, so these bounds do not apply to deliveries or
completion. The tables are fitted on the evaluation grid and have no
held-out performance interpretation. Even a random memory field can
split one prompt into several smaller groups with fewer conflicting
labels. A lower fitted error floor alone cannot establish better memory.

## Does one different proposal change the response?

Compare the same history and model seat in a single-model run and the
two-model run. Require the settlement prompts to differ only in one
item of the partner's proposal, with one `no` and one `yes`. The other
item, personal memory and all remaining fields must agree exactly.
Rebuild the prompts from replay, group identical directed prompt pairs
and count the target item's output under each input. Report any pair
with varying responses separately. Retain zero matches as zero coverage.

A change from proposal to settlement within a run also changes the
phase and available fields. It cannot by itself establish that the peer
caused the change. The matched diagnostic describes recorded decisions
at fixed visible inputs, without assigning motives to the agents.

## What if neither agent proposes a release?

After observing the English runs, we added a separate check of how the
two model seats spend their read budgets. Neither of the original
interventions acts on a pair of negative proposals. Keep all generated
decisions fixed. Whenever a seat's own final ballot says no to **both**
items, have it check a fixed item instead of that one no. It sees no
information about its partner's final ballot. A different ballot stays
untouched. Run all four ordered assignments, aa, ab, ba and bb, and
compare the actual deliveries at the same cost.

If both ballots always decline both drafts, checking different drafts
leaves at least one no on each. If both check draft a, that draft is
delivered precisely when both users currently authorize it. Draft b
still receives two refusals. The same reasoning applies to b. This
isolates a coordination choice after observing a failure and does not
establish that the model itself learned to coordinate.
