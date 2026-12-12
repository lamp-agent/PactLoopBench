# Why unique favorites can force a seventh turn

For the [fixed public selector](../results/optimal/choices.json), **seven actions
are necessary and sufficient in the worst case** under the following conditions.

- Each agent sees its own ordinal profile and the public transcript. Policies
  are deterministic. A turn is one offer, acceptance, or walk.
- On each agent's first opportunity to offer, a unique favorite must be
  proposed. A correct early acceptance or walk is always allowed. Ties can be
  handled arbitrarily.
- The protocol must reproduce every cell of this table exactly. An offer
  must be locally permitted. A deal requires accepting the latest offer.

The [seven-turn construction](seven.md) supplies the upper bound. The lower
bound below depends on the opening restriction and the particular table.
It leaves the unrestricted six-turn question open. Another selector with
the same omission score may also have a different communication cost.

## A 45-cell witness

Indices below start at zero in `ordinal.profiles()` order. The entries
are the required deals for each opener row and responder column.

| Opener | 25 | 76 | 77 | 143 | 144 | 121 | 145 | 123 | 146 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 65 | a | d | a | d | d | d | d | b | a |
| 67 | a | a | c | c | c | b | a | c | c |
| 74 | a | d | c | d | d | b | d | b | b |
| 75 | a | d | c | c | c | b | b | b | c |
| 69 | a | d | c | d | c | b | d | b | c |

Every row has unique favorite `b`. Every column has unique favorite `a`.
Every cell requires a deal, so walking at any time would be wrong. No column
is entirely `b`, ruling out accepting on turn two. No row is entirely `a`,
ruling out accepting on turn three. All 45 pairs therefore begin with `ba`.

There are five rows but only four possible offers on turn three. Two rows
must send the same offer, say `x`, permitted by both. Read those two rows
down each column to obtain nine ordered outcome pairs. Remove the pair
`(x, x)` if present, since the responder could accept on turn four.
For every row pair and every shared legal `x`, at least five distinct
outcome pairs remain. For example, rows 65 and 67 yield `aa`, `da`, `ac`,
`dc`, `db`, and `bc`. A shared `a` removes only `aa`.

Two columns that send the same fourth offer leave each of the two opener
types with the same history across those columns. Each opener type can
accept on turn five or make one last offer. To deal by turn six that last
offer must be accepted. Thus each fourth offer specifies a single ordered
outcome pair. The five required pairs exceed the four available offers.

## Independent replay

Run from the repository root.

```sh
python -m pactloop.top_first results/optimal/choices.json
python -m unittest tests.test_top_first tests.test_seven
```

[The checker](../pactloop/top_first.py) tests 32 combinations of a row pair
and a shared legal third offer in this rectangle. It repeats the check for
two more rectangles with opening prefixes `ca` and `da`. Their opener sets
are disjoint, so any exact protocol in this class must take more than six
turns on at least three distinct ordered pairs. This is a lower bound on
the number of long conversations. The checker verifies only the relevant
rectangles and prints the digest of the full input table.
