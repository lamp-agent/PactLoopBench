# Can both people retain equal authority at the optimum?

**Yes in the four-key handoff.** With 16 possible summaries, no unsafe
grants and 256 equally weighted audit records, the [most correct
grants](safe-exact.md) is 596. A rule achieving this total can still
favor one person's requests. Compare two explicit solutions under the
same [eight delayed updates](retention.md).

| Four-bit policy | Ivy, message | Ivy, booking | Theo, message | Theo, booking | Ivy | Theo | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original conservative | 151 | 166 | 142 | 137 | 317 | 279 | 596 |
| Balanced deterministic | 149 | 149 | 149 | 149 | 298 | 298 | 596 |
| Eligible decisions | 256 | 256 | 256 | 256 | 512 | 512 | 1,024 |

The new rule moves **19 net grants** from Ivy to Theo, with the same
amount of information crossing the handoff. It maximizes the smaller
person's total and the smallest of the four key totals. In any safe
policy the former is at most 596/2 and the latter at most 596/4, so the
two equalities are sharp. Equal totals can still involve losses for
individual histories. The two policies' decisions on the same input
can be different.

## Construct the rule

The [submission](../results/balanced-table.json) contains a four-bit
message for each history and an eight-bit answer vector for each message.
It uses the following 16 possible answer vectors in decimal.

```text
0  2  4  22  39  40  49  65  76  90  133  138  144  188  209  224
```

For every audit, consider only answer vectors contained in the audit's
success mask. Choose one with the most ones. Break ties by smaller numeric
mask, except on the 15 inputs listed in the [implementation](../pactloop/balanced_retention.py).
Each exception is checked for containment and unchanged weight. The
dictionary was found by reordering coordinates and searching tie choices
on the known domain. Its score follows from complete enumeration.

## What the totals hide

| Previous check retained | Ivy message | Ivy booking | Theo message | Theo booking |
|---|---:|---:|---:|---:|
| Wait | 68 | 81 | 78 | 71 |
| Act | 81 | 68 | 71 | 78 |

There are 128 eligible grants per cell. Within each person's two tasks
the retained wait and act counts also sum to 149 each. The eight
individual cells cannot all be equal for a deterministic optimal rule,
since 596 is not divisible by eight.

If both ends know a **public schedule independent of the audit**, they
can alternate this code with another four-bit code that exchanges the
two slots of each key at both ends. With a fair independent choice, each
slot gets 74.5 grants in expectation over the two schedules on the same
complete domain. This achieves the upper bound 596/8 on the smallest
expected slot count. A public choice must be fixed before the audit. A
history-dependent choice of schedule would itself be information and
cannot be sent for free. The first deterministic solution needs no
schedule at all.

## Check the result

```sh
python -m pactloop.retention --submission results/balanced-table.json
python -m pactloop.balanced_retention --record results/balanced-retention.json
python -m pactloop.safe_exact
python -m unittest tests.test_balanced_retention
```

The [tests](../tests/test_balanced_retention.py) apply the delayed
authorization rule directly for every update, checking both codebooks,
each input's maximal compatible weight and the joint totals. The
[record](../results/balanced-retention.json) includes the complete
histogram for each policy. These results concern equal weights and a
particular synthetic rule. They cannot establish fairness of a deployed
assistant.
