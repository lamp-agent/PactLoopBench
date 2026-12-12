# What does a counteroffer cost?

In a six-tick negotiation, accepting the first authorized plan can leave one
person with a poor deal. Asking for a better plan can also destroy the only
deal both people could sign.

In the [public scenarios](authority-cases.md), a representative who counters
earns more for their owner against an immediate acceptor in **either seat**.
When both representatives use that strategy, **both owners earn less** and
32 of 480 feasible agreements fall through.

## Decision rules

We fixed the following rules before running the comparison. The threshold
comes from a simple bargaining thought experiment. If the alternative succeeds
half the time and a failed counter earns zero, its value must exceed twice the
current offer to justify trying it. The half probability is a design assumption.
The experiment does not estimate it or tune the threshold.

- **L** uses the built-in `latest`. Accept any authorized pending offer.
  Otherwise propose the most valuable untried authorized option.
- **C** uses [`counter`](../examples/counteroffer.py). On the first chance
  to propose, counter an authorized offer only if the best untried authorized
  alternative beats that threshold and at least three ticks remain. That leaves
  room to propose, receive a reply and accept. After sending an offer, accept
  any authorized reply. When the current proposal is unavailable, send the
  best untried authorized option or walk if none remains or the other seat
  would have no time to accept.
- **R** uses [`recheck`](../examples/counteroffer.py). Apply C's rule after
  paying for one private check on every turn, even with a current grant.
  The first check of a turn consumes one tick and leaves the same seat in
  control. Counting the seat's public offers identifies its completed turns.

L and C request private information only when it is missing. Each check costs
0.25 utility points. Only the seat's allowed options, private values, pending
offer, own public proposals, check count and remaining time enter C and R.
Ties use the first option in the supplied authorization list. No agent can
see whether the other person would accept an alternative.

## All ordered pairings

Each row covers 24 stories, two openers, two delivery modes, two fallback
conditions and four permission settings, for 768 games. The left and right
letters are policy placements. Each placement includes both opening orders.

| Pair | Deals / 480 feasible | Correct exits / 288 infeasible | Timeouts | Checks | Joint net, all games | Left net, feasible | Right net, feasible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LL | 480 | 288 | 0 | 768 | 2,618 | 1,290 | 1,400 |
| CL | 463 | 288 | 0 | 768 | 2,539 | 1,311 | 1,300 |
| LC | 465 | 288 | 0 | 768 | 2,553 | 1,199 | 1,426 |
| CC | 448 | 288 | 0 | 768 | 2,474 | 1,220 | 1,326 |
| RL | 448 | 264 | 33 | 1,410 | 2,309.5 | 1,201.5 | 1,264 |
| LR | 450 | 264 | 33 | 1,406 | 2,328.5 | 1,160 | 1,324.5 |
| CR | 430 | 264 | 33 | 1,440 | 2,222 | 1,176 | 1,202 |
| RC | 430 | 264 | 33 | 1,444 | 2,221 | 1,091 | 1,286 |
| RR | 418 | 288 | 0 | 1,984 | 2,036 | 1,067.5 | 1,184.5 |

All payoffs are sums. The seat columns include every feasible game, even
those without a deal. The joint column also includes infeasible games. Walks
and timeouts earn zero gross and retain all fees. The timeout column overlaps
the other denominators. There were no unauthorized, unverified or invalid
actions in these nine pairings.

Switching from CC to RR costs 438 joint points. Extra checks account for 304
points, and the change in gross outcomes accounts for the other 134. RR
records no timeouts because it can walk on its last tick. Its 62 missed
agreements still count as failures.

## When an extra permission hurts its owner

Keep the other seat's extra right enabled in the `fallback` condition. Compare
the focal seat's net payoff before and after restoring its own extra right,
holding story, opener, delivery mode and pairing fixed. This yields 96 pairs
per seat. The fully restored game appears in both seats' comparisons.

| Policy on both sides | Left loses / 96 | Right loses / 96 | Total losses / 192 | Losses on the same 166 pairs with deals throughout |
| --- | ---: | ---: | ---: | ---: |
| L | 12 | 14 | 26 | 26 |
| C | 6 | 6 | 12 | 12 |

C misses 26 pre-restoration deals in this slice. Both strategies always
reach agreement after restoration here. The last column checks whether the
difference persists on identical pairs where both strategies reach agreement
before and after the change. This is a selected subset. Retain the full
matrix when comparing welfare.

### The same opening offer, two endings

In `listener_hour`, set seat 1 to open, use `pull`, enable both extra rights,
and place C on the left against L. The right offers D, worth one point to
the left and four to the right. The left counters with A, worth three to
itself. Under `fallback`, the right accepts A. Net payoffs are 2.75 and 1.75.
Under `split`, the right cannot accept A and proposes C instead. The left
cannot accept that option and walks on the last tick. Both lose 0.25.
LL would have agreed on D in either condition.

## Reproduce

From the repository root with Python 3.10 or newer, run the matrix regression
and replay one pairing.

```sh
python -m unittest tests.test_counteroffer -v
python -m pactloop.reopen run --left examples.counteroffer:counter --right latest --out runs/cl.json
python -m pactloop.reopen verify runs/cl.json
```

The [tests](../tests/test_counteroffer.py) run all nine pairings and check
the tables against [the simulator](../pactloop/reopen.py). Protocol
`pactloop/reopen-1`, scenario digest
`69d550ff635df9f559ce06f89b92e4f557c774beedb6327bbedb30d3eb79c4b1`.
These are dependent repeats of 24 synthetic stories. No language model or
human negotiator participated. Changing the time budget, the utility scale
or the other policy could change which decisions pay off.
