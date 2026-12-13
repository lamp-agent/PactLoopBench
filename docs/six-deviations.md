# What would a six-action protocol have to give up?

For the [fixed choice table](../results/optimal/choices.json), the answer
to the unrestricted [six or seven actions question](protocols.md) remains
open. Two necessary conditions narrow the search.

* **If every conversation finishes within six actions**, then on at least
  **1,472 of 22,201 ordered pairs** one or both agents must make a first
  offer other than their unique favorite.
* **If each agent's first offer must be its unique favorite whenever one
  exists**, then at least **56 ordered pairs** must take more than six
  actions. This strengthens the [three small witnesses](top-first.md).

Both statements require deterministic local policies that reproduce every
outcome exactly. Each agent sees its own ordinal type and the public
transcript. An action is a permitted offer, an acceptance of the latest
offer, or a walk. Each agent's first offer is judged separately. Accepting
or walking before making an offer never counts as a deviation. A tied
favorite imposes no restriction. We count a conversation at most once,
even if both sides deviate.

## A test on a smaller table

There are 26 types with each of the four unique favorites and 45 types
with ties at the top. Pick two different letters `a` and `b`. Take the
26 opener rows with favorite `a` and the 26 responder columns with
favorite `b`. Here the letters stand for any ordered pair of different
options. Allow up to `r` rows and `d` columns to be deleted.

Can the remaining cells finish correctly by action six if the opener
offers `a` and the responder either ends the conversation or offers `b`?
We give both sides the benefit of knowing the reduced domain. Failure on
this easier problem rules out the same behavior inside a larger protocol.

The [checker](../pactloop/six_deviations.py) offers two replays. The
shorter one proves bounds of 894 and 36 using the following exclusions.
Each two-letter prefix names the two favorites. A budget counts whole rows
and columns in that order.

| Favorite pairs | Excluded budgets |
|---|---|
| ac, bc, cb, dc | (1, 1) |
| ab, ad, ba, bd, ca, cd, da, db | (0, 1) and (2, 0) |

For example, for `ac` the test still fails after removing any one opener
row and any one responder column. For `ab` we separately rule out removing
one column and removing up to two rows.

The extended replay proves the headline bounds using this second list.

| Favorite pairs | Excluded budgets |
|---|---|
| ab, ba | (0, 1), (2, 0) |
| ac, ad, bc, bd, cb, db | (0, 3), (1, 2), (2, 1), (4, 0) |
| ca, da | (1, 2), (2, 1), (4, 0) |
| cd, dc | (0, 3), (1, 1), (4, 0) |

Four rectangles can reuse searches. Exchanging the c and d coordinates
of both profiles and renaming the outcomes sends ad to ac, bd to bc,
da to ca and db to cb. This preserves the available offers by construction.
The checker verifies the favorite groups and all 676 entries for each
exchange. It assumes no symmetry elsewhere in the table.

## Why an exclusion is valid

**Action two.** A column is forced to continue if some retained row
requires a deal other than `a`. Such a deal rules out both accepting and
walking. Drop every column lacking this witness, free of charge. To account
for row deletions, first search with all currently forced columns. If a
column could become terminal because rows were removed, the removed rows
must contain its entire witness set. The checker also recursively removes
each such nonempty set that fits in the remaining budget and recomputes
all witnesses. The recursion strictly decreases the row budget.

**Action three.** After the prefix `ab`, each remaining row must choose
one permitted offer `x`, unless it can already end the conversation.
Drop rows with no required deal different from `b`. A row may also become
terminal after column deletions. For purposes of the test,
a row accepting `b` can join the group offering `b`. All its retained
outcomes are `b`, so it adds no constraint below. A row walking on every
retained column can similarly join any permitted group. This device only
represents early terminals in the search. It does not charge an extra offer.

**Action four.** For the rows assigned the same `x`, form a graph.
Include a column as a vertex only if at least one such row requires a
deal different from `x`. The responder cannot accept or walk there, so
the vertex needs a color chosen from that column's permitted offers.
Connect two vertices when one row requires **two different deals** across
them. If either outcome is exit, that row contributes no edge for the pair.

If adjacent columns offered the same fourth letter, the witnessing row
would see identical histories on action five. It could accept the same
deal on both, or make the same final offer on both. For a deal to occur
by action six the responder would have to accept that final offer. Neither
course produces two different deals. Hence every legal protocol induces a
proper coloring with the given lists of permitted letters. We need only
this necessary condition.

**Exhaustion.** The search branches over all permitted third offers for a
row and, if budget remains, the option to delete it. Adding a row to a
group can only add vertices or edges. After each assignment it intersects
the sets of possible column deletions across groups, so all groups must
use the same deletion. No search cutoff or external solver is used.

On the active columns with a deal in every row of a group, different
vectors of required deals need different fourth offers. A quick filter
keeps only deletion sets leaving at most four such vectors. To erase a
vector the set must delete **every** column with that vector in this
projection. The checker counts erased classes using bitsets, updating
the thresholds from largest to smallest so no class is counted twice.

The coloring routine tries every available letter on a chosen vertex,
merging letters with identical availability on all vertices. These choices
give the same child constraints up to a permutation of colors.
A vertex with no available color is a one-vertex obstruction under the
current restrictions. If every color fails, the chosen vertex together
with the union of its child obstructions is still uncolorable. Each child
failure applies when its parent color is chosen. Therefore every successful
deletion set must intersect the root obstruction. Partition the candidate
sets by the first vertex of that obstruction they delete, remove this
vertex and recurse with one less deletion available. If the remaining
graph is colorable, any further deletions preserve that coloring.

## Counting conversations

First suppose every pair finishes in six actions or fewer. Fix a letter
`a`. Let `k` of its 26 unique-favorite rows open with something else, and
let `t` tied rows open with `a`. The opener has no pending offer and cannot
walk, since the same type paired with itself requires a deal. The opening
action depends only on the row. Consequently the `k` deviations account for
exactly `149k` ordered pairs, including those that later exit.

For another favorite `b`, remove those `k` rows and remove each column
whose responder actually makes a nonfavorite offer after `a`. A column
that ends on action two stays in the test and is handled by the early
terminal rule. If `k ≤ r`, an excluded budget `(r,d)` forces at least
`d+1` nonfavorite responder columns. The three possible `b` groups have
disjoint types. Their bounds add. For the shorter replay this gives the
following counts for each possible opening letter.

| Deviating rows k | Mixed budget group | Other two groups combined | Minimum deviating columns |
|---:|---:|---:|---:|
| 0 | 2 | 4 | 6 |
| 1 | 2 | 2 | 4 |
| 2 | 0 | 2 | 2 |
| 3 or more | 0 | 0 | 0 |

For a given column, the responder sees exactly the same first offer on
all `26−k+t` rows that opened with `a` without deviating. A nonfavorite
response therefore affects that many additional conversations. We omit
any other rows that switched to `a`, since their opening deviations are
already counted elsewhere. The disjoint contribution for this letter is
at least

```text
149k + (26 − k + t) max(0, 6 − 2k) ≥ 6(26 + t).
```

Replacing the maximum by `6−2k` leaves a difference of
`k(91 + 2k − 2t)`, nonnegative because `t ≤ 45`. The four values of `t`
sum to 45. Summing the four bounds gives **6 × 149 = 894**.

## Counting with the extended exclusions

For each opening letter let `D(k)` be the sum across the other three
favorites of the strongest applicable lower bound `d+1`, using zero if
there is no applicable exclusion. For example, at k = 2 after opening a,
the bounds from ab, ac and ad are 1, 2 and 2.

| Opening letter | k = 0 | 1 | 2 | 3 | 4 | 5 or more |
|---|---:|---:|---:|---:|---:|---:|
| a or b | 10 | 7 | 5 | 2 | 2 | 0 |
| c or d | 11 | 8 | 5 | 3 | 3 | 0 |

Write `k[x]` for the number of rows with unique favorite x that deviate,
and `rate[x]` for the corresponding table entry. The 45 tied rows cannot
necessarily choose the cheapest opening letter. Each can use only its own
permitted set. There are 23 tied rows permitting all four options, four
for each three-option set and one for each two-option set. The total
number of affected conversations is therefore at least

```text
149 × sum over x of k[x]
+ sum over x of (26 − k[x]) × rate[x]
+ sum over tied rows i of min(rate[x] for x permitted by i).
```

The checker minimizes this expression over 6⁴ combinations, since moving
beyond five deviations in any one group only increases the first term.
The minimum is **1,472**. For example, counts (3, 0, 0, 0) give rates
(2, 10, 11, 11). The three terms are 447, 878 and 147. This is a minimum
of the lower-bound expression. We have no protocol attaining it.

## Counting long conversations under the favorite rule

Now suppose both first offers obey the unique-favorite convention. For any
excluded budget `(r,d)`, at least `r+d+1` conversations in that favorite
pair must exceed six actions. Otherwise delete the rows of up to r long
conversations, then the columns of the remaining ones. Restricting the
policies to the retained cells would pass the test, a contradiction.
The 12 favorite pairs are disjoint. The short replay gives **12 × 3 = 36**.
The extended replay gives **2 × 3 + 10 × 5 = 56**.

## Replay

From a source checkout with Python 3.10 or newer, run the shorter
certificate, the extended certificate and the smaller independent tests
separately. Both certificates use only the standard library.

```sh
python -m pactloop.six_deviations results/optimal/choices.json
python -m pactloop.six_deviations results/optimal/choices.json --extended
python -m unittest tests.test_six_deviations
```

Both commands check the table digest. The default performs 20 exclusion
searches. The extended replay performs 25 and checks four exchanges.
The result applies to this selector and action vocabulary. Different
tables with the same omission score can have different communication costs.
