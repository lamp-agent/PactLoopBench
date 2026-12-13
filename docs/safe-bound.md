# A certificate for safe four-bit retention

The original certificate bounded the optimum between **596 and 607 grants**
out of 1,024 possible grants. A [subsequent complete search](safe-exact.md)
closed this interval at 596. To replay the original upper certificate
and its independent tests from the checkout, use Python 3.10 or later.

```sh
python -m pactloop.safe_bound
python -m unittest tests.test_safe_bound
```

The [certificate](../pactloop/safe_bound.py) prints `607`. It enumerates
integer histograms and incidence counts using the standard library.
The [tests](../tests/test_safe_bound.py) check the lower endpoint and
compare the coverage bound with all 32,768 families of nonempty masks
on four bits.

## What is being bounded?

An encoder sees a uniformly distributed eight-bit input once and retains
one of 16 states. Only then does a uniformly random bit index arrive.
For each state, collect the indices that would receive a grant into one
mask. Safety requires the mask to be a subset of every input assigned to
that state. There is no other input-dependent information at query time.

For input `x`, write `r(x)` for the largest cardinality of an available mask
contained in `x`. Choosing such a mask maximizes the number of safe grants
for that input. The objective is the sum of `r(x)` over all 256 inputs.
Divide by 2,048 for the unconditional probability of a grant or by 1,024
for the fraction of possible grants retained. The all-zero input forces an
empty mask. We can fill unused or duplicate states with additional distinct
masks without reducing the maximum. It therefore suffices to consider 15
distinct nonempty masks plus zero.

One feasible codebook in decimal is

```text
0  3  4  8  12  29  42  48  51  82  97  133  152  192  202  228
```

For each input, retaining the largest compatible mask from this list gives
596 grants in total. The certificate computes the upper endpoint without
using this list. The [handoff benchmark](retention.md) uses a different
dictionary with the same score.

## Count the covered inputs

Write `C(n,k)` for the binomial coefficient, taken as zero outside
`0 <= k <= n`. Let `a[k]` count size-`k` masks. Enumerate all nondecreasing
lists of 15 sizes from 1 through 8, discarding counts above `C(8,k)`.

For each threshold `t = 1,...,8`, keep masks whose **original** size is at
least `t`. A covered input contains at least one retained mask. Each input
is covered for exactly `r(x)` thresholds, so summing the coverage counts
gives the objective. For inputs of size `j`, the elementary upper bound is

```text
min(C(8,j), sum over k=t..j of a[k] C(8-k,j-k)).
```

Each term counts all size-`j` supersets of one size class, allowing
repetitions. This gives a cheap first bound before accounting for overlaps.

## Recursive coverage bound

For one threshold, `_cover(n, j, counts)` bounds the number of covered
size-`j` inputs on `n` remaining bits. Masks larger than `j` cannot help.
Projected masks can coincide. We can enlarge their distinct family to
exactly `min(counts[k], C(n,k))` masks of each size. Every original covered
input stays covered. Thus we may assume distinct masks at each recursion.

No size-`j` input exists when `j > n`. An empty family covers nothing.
An empty mask covers everything. For `j = n` the sole input contains
every mask. If there are `s` singletons, they already cover
`C(n,j) - C(n-s,j)` inputs. On the remaining bits we may keep all larger
counts as upper bounds and recurse. With no singletons and `j <= 2`,
the elementary bound suffices.

Otherwise choose one distinguished bit. Let `b[k]` count size-`k` masks
containing it. For the smallest occupied size `q`, some bit has
`b[q] >= ceil(q a[q] / n)`, since the sum of the degrees is `q a[q]`.
Enumerate every vector satisfying this inequality and the capacities

```text
0 <= b[k] <= C(n-1,k-1)
0 <= a[k] - b[k] <= C(n-1,k).
```

Inputs missing this bit can use only the `a[k] - b[k]` masks avoiding it.
For inputs containing the bit, delete it from the input and every mask.
This gives `a[k] - b[k] + b[k+1]` masks of size `k`, counting multiplicity.
These two branches have input sizes `j` and `j-1` on `n-1` bits. Sum their
recursive bounds and maximize over admissible vectors. The actual family
has at least one such vector. Taking the smaller of that maximum and the
elementary bound preserves the upper bound, completing the induction.

## Reuse the same bits across thresholds

The separate bounds permit different arrangements at different thresholds.
To constrain them, choose one distinguished bit in the full family by the
same degree argument. Fix its degree vector across **all** thresholds.
First discard masks below each threshold, then split the surviving counts
and their incidences. Sum the bounds on the seven-bit branches over all
input sizes and thresholds. This is `_single`.

With at least two singleton masks, choose their two distinct bits.
Both satisfy the degree condition for size one. Their degree vectors
`b,c` may coincide, so enumerate unordered pairs with replacement.
For each size `k`, let `h` count masks containing both bits. The four
disjoint classes must fit the following capacities.

| Bits in mask | Count | Capacity |
| --- | --- | --- |
| Neither | `a[k] - b[k] - c[k] + h` | `C(6,k)` |
| Left only | `b[k] - h` | `C(6,k-1)` |
| Right only | `c[k] - h` | `C(6,k-1)` |
| Both | `h` | `C(6,k-2)` |

`_overlaps` enumerates all integers for which every count is nonnegative
and within capacity. For each threshold, `_pair` splits the masks on the
left bit and also splits the right-bit incidences using the overlap counts.
Splitting again on the right bit gives four disjoint input branches on six
bits. Summing their coverage bounds is valid for the same physical family.

Finally take the minimum of all applicable bounds for each fixed choice
of counts, degrees and overlaps. Maximize over those choices. The running
maximum starts at zero. A branch is skipped only when a bound already
computed for it cannot raise that maximum. The resulting 607 is an upper
bound because every feasible family is represented and every relaxation
can only increase its allowed coverage.
