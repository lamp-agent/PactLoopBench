# When broader permission costs the owner points

[Open the offline experiment](../welfare.html) after downloading the source. The default example compares two actual simulator traces on a recipe site. Clara's agent proposes B. Jude's agent can initially use only C, so it counters with C and Clara's agent accepts. When Jude permits B as well, the same agent accepts that first proposal. Clara's benefit rises from 3 to 4. Jude's falls from 2 to 1. C remains available and just as valuable throughout.

The standard rule, `latest`, immediately accepts the first authorized proposal. Granting an additional option changes its behavior even though it can still negotiate for the old option. The experiment checks a property of a specified policy. It does not show that broader permission reduces people's welfare in general.

## A comparison with one change

Use [reopening](reopen.md) with a shared fallback. Hold the story, opening seat, option values, opener's permissions and delivery mechanism fixed. Give the **second mover** permission to agree to one additional option that the opener already has. Compare against the same history without that right. Use automatic delivery of current rights so that checks cost neither player anything.

| Second mover's outcome | Story and opening combinations |
| --- | ---: |
| Lower benefit | 13/48 |
| Unchanged benefit | 25/48 |
| Higher benefit | 10/48 |

Each of the 24 stories appears with both opening orders. Thirteen stories have at least one loss. All 48 comparisons have deals on both sides, so a change in the set of completed games does not explain this example. The 95% bootstrap sensitivity range for the loss fraction is calculated by resampling stories with both opening orders together. Its scope is the public, constructed cases.

When the added permission goes to the first mover instead, the **other** person can lose. The wider table covers 192 comparisons across both recipients of the right and both access mechanisms. Of these, 26 decrease the newly authorized owner's return and 26 decrease their counterpart's. The two comparisons within a game share the fully authorized outcome. Under this rule the push and pull comparisons have identical differences, as the same check fees are paid before and after. These duplicated contrasts must not be counted as independent replications.

## Reproduce

```sh
python -m pactloop.reopen run --left latest --right latest --out runs/latest.json
python -m pactloop.spillovers runs/latest.json --out runs/effects.json
python -m pactloop.spillovers runs/latest.json --rows --out runs/deltas.json
python -m examples.build_welfare_demo --check
```

Inspect `fallback.responder_granted_push` in the report. Rows show the change in who may agree, the chosen option before and after, and each person's net benefit, gross benefit and check count differences. Every contrast includes both worlds even if one does not reach a deal. The simulated quarter-point charge is an experimental assumption. The `split` frame addresses another question. There, the additional permission creates a first shared option. The same strategy improves both owners' returns on every paired comparison in that frame.

## Can a counteroffer fix it?

The [counteroffer experiment](counteroffer.md) fixes a second policy before comparing it against the original. Used on one side, it can improve that side's total return. When both agents adopt it, aggregate returns fall and 32 feasible deals are missed. Check losses, agreement rates and both owners' outcomes together. Aggregate success alone can hide a concentrated loss, while an analysis restricted to deals can hide failure to negotiate.
