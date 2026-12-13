# What repeated negotiations reveal

An observer using [Quieter](quieter.md) can identify **any of 149 synthetic
peer types in at most four sessions** from either seat. Four is the smallest
worst-case budget. Seeing only the final results takes six. Both bounds
assume the peer keeps the same type and the observer can choose a fresh
ranking and permission set after each session. An observer with a fixed
strict ranking cannot get this guarantee by changing permissions alone.

## Two conversations with the same opener

The opener's hidden type is `[1,1,1,2]` in menu order A through D. It prefers
D and ranks A, B and C equally. The responder permits only B in the first
session and only A in the second. It can choose both inputs in advance.

| Session | Responder input | Public actions | Result | Types matching this trace alone | Types matching all traces so far | Types matching all results so far |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 1 | `[0,1,0,0]` | `dbb+` | B | 11 | 11 | 124 |
| 2 | `[1,0,0,0]` | `dada+` | A | 7 | 1 | 104 |

Letters are successive offers. A `+` accepts the pending offer and a `-`
ends the session without agreement. In the first session the opener proposes
D, the responder counters with B, the opener offers B back and the responder
accepts. The second conversation leaves seven possible openers on its own.
Only **one** of those seven could also have produced the first conversation.
The two deals alone tell the responder that the opener permits both A and B,
which holds for 104 types.

## How many peer types can the observer identify?

Each session starts a fresh negotiation under the same known deterministic
protocol. The observer stays in one seat, knows its own input and can link
the sessions. Both agents follow their local policies within each session.
The observer chooses among all 149 [ordinal types](ordinal.md) between
sessions. A zero forbids an option and higher positive ranks are better.
The three protocols implement the same [symmetric result table](../results/optimal/choices.json)
on all 22,201 ordered pairs, including 242 exits. The result-only comparison
shows the agreed option or the exit. The other rows use the full sequence
of public actions, including the final decision.

Each count below is the maximum number of hidden types, out of 149, that a
single strategy can identify uniquely within that budget. In the fixed pair
column the observer chooses both inputs upfront. Adaptive strategies can use
earlier observations to choose the next input. The final column gives the
minimum adaptive budget that works for every type.

| What the observer sees | 1 session | 2 fixed | 2 adaptive | 3 adaptive | 4 adaptive | Sessions for all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Result only, either seat | 1 | 6 | 8 | 28 | 74 | 6 |
| Seven, opener | 10 | 42 | 84 | 144 | 149 | 4 |
| Seven, responder | 29 | 77 | 120 | 149 | 149 | 3 |
| Shorter, opener | 9 | 30 | 72 | 140 | 149 | 4 |
| Shorter, responder | 23 | 65 | 116 | 149 | 149 | 3 |
| Quieter, opener | 9 | 32 | 53 | 116 | 149 | 4 |
| Quieter, responder | 17 | 49 | 99 | 143 | 149 | 4 |

The B-only, A-only pair above attains the Quieter responder's fixed maximum
of 49. The stored adaptive strategy starts with **A only** and chooses its
next input from the first trace. It identifies 8 types in the first session
and 91 more in the second, reaching 99. It resolves another 39 in the third
and the last 11 in the fourth. The columns are optimized separately. A
strategy that attains the minimum depth can fall short of earlier maxima,
as this one does in sessions one and three.

## What if the observer has less control?

The first two numeric columns below use independent uniform draws of the
observer's input with replacement. The hidden peer type is drawn uniformly
once. The remaining columns hold the observer's strict preference order
fixed and let it vary only which options it permits. They give the smallest
and largest counts across all 24 strict orders. The peer still ranges over
all 149 types, including ties.

| What the observer sees | Identified after 4 random inputs | Mean bits remaining | 4 adaptive permission sets | All 15 nonempty sets |
| --- | ---: | ---: | ---: | ---: |
| Result only, either seat | 3.54% | 3.580 | 18–24 | 21–33 |
| Seven, opener | 33.94% | 1.254 | 123–141 | 123–141 |
| Seven, responder | 64.65% | 0.523 | 139–145 | 139–145 |
| Shorter, opener | 24.28% | 1.557 | 113–139 | 113–139 |
| Shorter, responder | 54.56% | 0.763 | 137–147 | 137–147 |
| Quieter, opener | 18.12% | 2.078 | 109–129 | 109–129 |
| Quieter, responder | 27.71% | 1.667 | 137–145 | 137–145 |

For every fixed order and each transcript protocol, four adaptive permission
sets identify as many types as trying all 15. If two peer types produce the
same observations for every permitted input, no longer sequence can separate
them. Repeating one unchanged input also gives the same observation each time.

## Calculation and checks

The [audit](../pactloop/long_disclosure.py) puts observer inputs in rows
and hidden types in columns, transposing the transcript table for the
responder. A row splits the remaining candidates by the observed signal.
The search tries each input, sums the best singleton counts from its
branches and takes the largest sum. A separate search tests increasing
depths until every branch can end in a singleton. The [report](../results/repeated-privacy.json)
stores a decision tree for each minimum depth. Its input indices start at
zero in `ordinal.profiles()` order. Only ambiguous observations need a
`continue` branch. Replaying the tree checks that the reported depth
suffices. Ruling out smaller depths requires the search.

Under the uniform prior, a leaf with $k$ candidates leaves $\log_2 k$ bits
of uncertainty. Minimizing the mean over hidden types is equivalent to
minimizing $\prod k^k$ over leaves, so the search compares integer products
exactly. It optimizes this objective separately from the singleton count.
The adaptive gaps in the report compare separately optimized result and
transcript strategies, which may choose different inputs. The random-input
reference weights every type and input sequence equally, with $149^{h+1}$
cases for $h$ sessions. Counts are exact. The reference rounds logarithms
to units of $2^{-44}$ bits before averaging.

These results concern synthetic ranks and permissions. Multiple raw ratings
can share a type. The experiment does not identify people or estimate how
often these input sequences arise in practice. Changing the peer's type,
the menu, the protocol or the ability to link sessions changes the problem.

## Replay

From the repository root with Python 3.10 or later and the standard library,
run both commands.

```sh
python -m unittest tests.test_long_disclosure
python -m examples.repeated_privacy results/optimal results/repeated-privacy.json
```

The [replay](../examples/repeated_privacy.py) checks the choice certificate,
rebuilds Seven, Shorter (three passes) and Quieter, and checks each
one-session baseline against the [disclosure audit](protocols.md). It
recomputes the tables, decision trees and two-session example. An existing
report must match the replay. A new output path creates a report.
