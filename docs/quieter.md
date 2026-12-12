# Smaller disclosure for the same deals

[Quieter](../examples/quieter.py) and [Shorter](../examples/shorter.py) implement
the [same public choice table](../results/optimal/choices.json) for all 22,201
ordered pairs. Quieter reduces combined information beyond the outcome by
**1.378 bits per pair**. The search targets that combined mean. Both seats
also learn less on average, and conversations end sooner on average.

| Measure | [Shorter, three passes](../results/shorter.json) | [Quieter](../results/quieter.json) |
| --- | ---: | ---: |
| Extra bits learned by the opener | 2.2152 | 1.6177 |
| Extra bits learned by the responder | 3.0473 | 2.2671 |
| Sum of the two means in bits | 5.2625 | 3.8848 |
| Newly identified peer types, opener observing, pairs | 438 | 364 |
| Newly identified peer types, responder observing, pairs | 2,294 | 1,295 |
| Mean actions including the terminal decision | 4.3302 | 3.7166 |
| Pairs requiring a seventh action | 1,219 | 873 |
| Maximum actions | 7 | 7 |

A newly identified peer type is one that the transcript singles out when
the result alone left multiple candidates. These are counts of ordered pairs.
The observer knows its own ordinal type and the shared protocol. The type
prior is independent and uniform, and all averages include the 242 exits.
These assumptions matter. A lower mean gives no individual privacy guarantee.

## What the search optimizes

Fix a result in one cell. Knowing only this result, the opener sees $r$
possible peers in the same row and the responder sees $c$ possible peers
in the same column. A public transcript picks out a rectangle of type pairs.
Each action can restrict only its sender's set of types because both seats
observe the same public history. If the rectangle has width $w$ and height
$h$, the two observers have $w$ and $h$ remaining candidates.

The combined extra information at that cell is
$\log_2(r/w)+\log_2(c/h)=\log_2(rc/(wh))$.
The choice table fixes every $rc$. A terminal rectangle of area $n=wh$
contributes $\log_2 n$ at each of its $n$ cells to the amount that stays
hidden. Maximizing $\sum n\log_2 n$ is therefore equivalent to maximizing
$\prod n^n$ across all distinct terminal transcripts. Python integers let
the search compare two placements exactly by cross multiplication.

## How agents get local policies

1. Both agents offer a favorite first, with early acceptance or exit when
   correct. Ties favor the option selected most often for that type across the
   symmetric public table. All agents with a unique favorite follow the
   [top-first convention](top-first.md).
2. For each pair of initial offers, the compiler groups remaining opener
   types by their third action and responder types by their fourth action.
   It tries up to five deterministic orders. Types with fewer permissions
   go first. The ordering within a permission count varies by how often the
   most common result occurs, the number of distinct results, or the ordered
   vector of results.
3. The compiler moves types individually and in groups with identical result
   vectors. It repairs affected fourth offers and keeps only strict increases
   in the rectangle score. It also tries moving columns while holding the
   opener groups fixed. This finite local search can miss a better grouping.
4. The [seven-turn encoding](seven.md) distinguishes the remaining vectors
   with legal offers. Shorter's label assignment prefers a fifth offer the
   other agent can accept directly. Changing the legal label assigned to a
   vector preserves its terminal rectangle sizes.

At runtime a callback looks up a decision from its own ordinal ratings and
the current phase's public offers. The callbacks share no per-game state.
The exact outcome guarantee requires the two compiled roles to play together.

## When the other agent uses Recall

The same legal offers can have different meanings under another protocol.
The replay includes each role paired with [Recall](ordinal.md). Of the
21,959 feasible pairs, more now end in avoidable exits than in Shorter's
corresponding pairings. Fewer end in dominated deals.

| Opener | Responder | Avoidable exits | Dominated deals |
| --- | --- | ---: | ---: |
| Shorter | Recall | 352 | 649 |
| Quieter | Recall | 1,170 | 130 |
| Recall | Shorter | 314 | 423 |
| Recall | Quieter | 1,848 | 92 |

The tradeoff applies to this particular peer. None of these four pairings
produced an unauthorized action, an invalid action or a timeout.

## Replay

From a checkout, the following command uses only the Python standard library.

```sh
python -m examples.quieter results/optimal results/quieter.json
```

This checks the omission certificate, compiles both roles and runs every
ordered pair. It compares each actual result and opening with the target
and the top-first rule. It computes the extra information from rectangle
areas and checks it against the two per-observer audits. An existing report
must match the replay. A new output path creates a report.

The [regression test](../tests/test_quieter.py) also compares against the
stored Shorter result. To independently reconstruct that reference, run
`python -m examples.check_shorter results/optimal results/shorter.json`.
