# The exact safe four-bit optimum is 596

Four bits suffice for **596 of the 1,024 possible grants** with zero false
grants. This retains 58.203125% of possible grants. A uniformly random input
and uniformly random query yield a grant with probability 596/2,048.
The full search below closes the gap in the [607 upper bound](safe-bound.md).

Run the [integer verifier](../pactloop/safe_exact.py) from the checkout with
Python 3.10 or later. The first command replays the proof. The second runs
the [short unit tests](../tests/test_safe_exact.py) separately.

```sh
python -m pactloop.safe_exact
python -m unittest tests.test_safe_exact
```

The verifier computes the score of this codebook directly.

```text
0  3  4  8  12  29  42  48  51  82  97  133  152  192  202  228
```

It then attempts to exclude a score one higher. An unresolved branch raises
an exception. Only a completed search prints the optimum. No file of search
results, solver, numerical tolerance or sampling seed enters the proof.

The replay reports the following counts. A triple leaf fixes all triples
for a profile and marked graph. A four-element node starts or continues
the selection of those masks. The marginal bounds reject every remaining
branch before its final four-element selection, which explains the zero
in the last row.

| Output field | Value |
| --- | ---: |
| `optimum` | 596 |
| `excluded_target` | 597 |
| `size_profiles` | 554 |
| `marked_graphs` | 2,950 |
| `triple_leaves` | 4,290,403 |
| `quad_nodes` | 134,969 |
| `quad_leaves` | 0 |

## Reduction to coverage

A state specifies which of the eight possible queries receive a grant. Its
mask must be a subset of every input assigned to the state. For each input
choose a contained mask of largest size. The sum of those sizes over all
256 inputs is the objective. The empty input requires the empty mask, and
unused states can take distinct extra masks without reducing the score.
Thus we can search for 15 distinct nonempty masks and zero.

An input of size `j` contributes one point at threshold `t` if it contains
a mask of size at least `t`. Its total points equal the largest contained
mask size. We refer to all size-`j` inputs at one threshold as a layer.

Enumerate the 15 nonzero sizes as an unordered multiset, respecting the
number of distinct masks at each size. Apply the elementary union bound
and then the [recursive coverage lemma](safe-bound.md#recursive-coverage-bound)
separately to each layer. These are the early stages of the earlier proof.
Keep the profiles whose upper bounds reach 597. There are **554**.
Write `Hj` for the sum of these recursive bounds at input size `j`.
In particular `H5` through `H8` can be used independently of the choices
of smaller masks below.

## Enumerating the small masks

Size-two masks form the edges of a simple graph on the eight bits.
The remaining profiles need at most seven edges. Starting with the empty
graph, add every possible missing edge to every retained representative,
then identify isomorphic graphs. Deleting an edge proves inductively that
every graph arises this way. For a canonical name, group active vertices by
the sorted degrees of their neighbors. Assign consecutive labels to each
group and minimize the sorted edge list over all orders within groups.
Isolated vertices take the remaining labels. The signature is invariant
under relabeling and equal canonical names describe isomorphic graphs.
The numbers of representatives for zero through seven edges are
`1, 1, 2, 5, 11, 24, 56, 115`.

Mark the vertices whose singleton masks are present. Enumerate all graph
automorphisms, including permutations of isolated vertices, and retain
one marking from each orbit. Keep the subgroup preserving this marking.
Every relabeling preserves the total reward since it bijects the inputs.

## Safe pruning rule

If `r` masks are still required and a branch needs `D` additional points,
assign each candidate an upper weight. In each application the sum of
weights of any completion bounds its additional points. This follows by
counting the union of its new hits with multiplicity. A candidate of weight
`w` can be discarded when `w` plus the largest `r-1` weights is below
`D`. Allowing the candidate itself among those companions only increases
the upper bound. Fewer than `r` survivors rules out the branch.

The search takes the first surviving candidate and recursively explores
all completions using the remaining list. It then proceeds to candidates
that omit that first choice. At the first triple only, it may skip the
entire orbit of the first choice after exploring its branch. The weights
are invariant under the marked graph's subgroup, so the initial surviving
set is a union of orbits. Removing complete orbits maintains that property.
Any solution using a member of the current orbit can be relabeled to contain
the first candidate. Its other triples are still in the list explored by
that branch, including any other members of the same orbit.

## Scoring triples and four-element masks

Write `q, u, v` for the counts of masks of sizes four, five and six.
The graph and marks give the exact current reward on sizes one through
three. A triple adds exactly three minus its current reward on its own
size-three input. No other triple changes that input.

At size four, reserve all 210 points of thresholds one through three
plus the `q` points at threshold four. For thresholds two and three, deduct
the numbers of uncovered inputs beyond the `q` holes four-element masks
could fill at each threshold. A candidate triple can restore at most its
newly covered inputs in each layer. Add those two counts to its size-three
gain for the pruning rule. Each triple has just five size-four supersets,
so the total restoration per layer is also capped by five times the number
of remaining triples and by the deduction itself. At this stage use the
upper bounds `H5 + H6 + H7 + H8` for larger inputs.

After the triples are fixed, let `A1, A2, A3` be the remaining holes in
the first three size-four layers. Deduct all these holes from the reserved
score. A size-four mask restores exactly one point per set `Ai` containing
that mask. Call this gain `g`. Each layer can recover at most `q` points.

For a first filter on four-element masks, keep `H6 + H7 + H8` and bound
size five as follows. Allow 112 points for thresholds one and two and
`u` for threshold five. Threshold four contributes at most `4q + u`.
For threshold three count the inputs already covered by triples and allow
`u` more, plus the newly covered size-five inputs of each candidate.
Thus a candidate's weight is `g` plus its hits among the size-five inputs
missing a triple. There are at most four such hits.

The verifier calculates these 70 weights simultaneously using bit sets.
The three sets of holes are nested. Their XOR gives the low bit of `g`,
and membership in `A2` gives its next bit. For each power of two `b`, a
size-four mask `x` missing bit `b` has extension `x + b`. Shifting the
missing size-five bit set right by `b` tests all such extensions at once.
Three binary digits suffice since the combined weight is at most seven.

## Completing the upper bound

During selection of four-element masks let `Qj` be the size-`j` inputs
containing a selected four-element mask. Let `F` be the size-five inputs
containing a triple or selected four-element mask. With `r` more
four-element masks to choose, use the following allowances.

| Input size | Thresholds | Points allowed before adding candidate weights |
| --- | --- | --- |
| 5 | 1, 2 | 112 |
| 5 | 3 | `min(56, size(F) + u)` |
| 5 | 4 | `min(56, size(Q5) + 4r + u)` |
| 5 | 5 | `u` |
| 6 | 1, 2, 3 | 84 |
| 6 | 4 | `size(Q6) + 3u + v` |
| 6 | 5, 6 | `3u + 2v` |
| 7, 8 | All | `H7 + H8` |

Each five-element mask belongs to three size-six inputs. Each size-six
mask can cover only itself there. Larger masks cannot affect these sizes.
The only unreserved gains are therefore `g`, hits outside `F` at size
five, and hits outside `Q6` at size six. Their sum is a valid candidate
weight for the same pruning rule. When no more four-element masks remain,
take the smaller of the table's sums and `H5` and `H6` separately.
All choices of larger masks are accounted for even if these allowances
cannot be attained simultaneously.

The verifier finds no branch with an upper bound reaching 597.
Together with the feasible codebook this establishes the integer optimum.
