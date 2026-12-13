# A stronger disclosure bound from row and column slices

Every deterministic local protocol implementing the [fixed symmetric selector](../results/optimal/choices.json) reveals at least **3.103254 bits** about the two private ordinal types combined, beyond the public outcome. The average covers all 22,201 ordered pairs of independent uniform types, including 242 exits. Outcomes A through D stay distinct even when tied. Exit is a fifth outcome. Each party knows its own type. The bound concerns the sum of the two observers' gains in information.

The [earlier certificate](privacy-dual.md) proved 2.871822 bits. The new bound gains about 0.2314 bits on the same table. [Quieter](../results/quieter.json) achieves 3.884770 bits, leaving about 0.7815 bits between this lower bound and that implementation. The minimum remains open.

## Check the result

Run from a checkout with Python 3.10 or newer. The second command disables site packages and bytecode writes.

```sh
python -m pactloop.privacy_slices results/optimal results/privacy-slices.json
python -S -B -m pactloop.privacy_slices results/optimal results/privacy-slices.json
```

The exact bound is `3412064904513 / 2^40` bits. The [verifier](../pactloop/privacy_slices.py) pins the table by SHA-256, expands the 6,584 integer prices in the [certificate](../results/privacy-slices.json) and recomputes every reported statistic. It shares the [earlier checker's](../pactloop/privacy_dual.py) table digest, maximal-rectangle enumeration, price decoding and integer log bounds. Verification needs only the standard library, the table and the certificate.

## Why prices bound disclosure

Assume every input terminates, messages depend only on the speaker's type and public history, and both parties observe the complete transcript including stopping and the outcome. There is no randomness, hidden mediator or private communication. Each message restricts the possible inputs along only the speaker's axis. Each terminal transcript therefore describes a rectangle of input pairs sharing one outcome.

At cell $e$, let $r_e$ and $c_e$ count occurrences of that outcome in its row and column. For a transcript with $h$ rows and $w$ columns, the two observers' candidate counts fall from $r_e$ and $c_e$ to $w$ and $h$. Their posteriors are uniform. Together they learn $\log_2(r_e c_e)-\log_2(hw)$ additional bits.

Suppose each cell has a price $p_e$ in bits and every single-outcome rectangle $R$ satisfies

$$
\sum_{e\in R}p_e \ge |R|\log_2|R|.
$$

The terminal rectangles partition the table. Summing their inequalities counts each cell once, so the mean disclosure is at least

$$
\frac{\sum_e\log_2(r_e c_e)-\sum_e p_e}{22201}.
$$

This is a feasible dual solution for the [rectangle partition problem](privacy-dual.md). The certificate leaves open the best dual value and whether an optimal partition can be realized by local negotiation.

## Why check shapes

Every single-outcome rectangle lies inside a maximal one. Fix such a maximal rectangle $Q$. A shape $(h,w)$ specifies how many of its rows and columns to keep. The chosen rows and columns can be arbitrary subsets.

The previous prefix test required the price inequality for every set of $hw$ cells in $Q$. For instance, in the price matrix

$$
\begin{pmatrix}0&4\\4&0\end{pmatrix}
$$

the two cheapest cells sum to zero. They cannot form an area-two rectangle. Every complete row and column costs four bits and the full matrix costs eight, so all rectangle inequalities hold.

For a given width $w$, let $s_i(w)$ be the sum of the $w$ cheapest prices in row $i$ of $Q$. Any $h$-by-$w$ rectangle pays at least the sum of the $h$ smallest such row minima. The same argument on the transpose gives a column bound. The larger bound suffices because both hold for every rectangle of that shape. Sorting each line and taking cumulative sums gives all widths in one pass. A second sort and cumulative sum at each width gives all heights.

### Excluding expensive rows or columns

Let $T$ be the required integer price sum for this shape. When neither bound reaches $T$, let $P$ be the sum of the $h-1$ cheapest row minima, with $P=0$ if $h=1$. In any violating rectangle, each selected row $i$ must satisfy

$$
s_i(w) + P < T.
$$

Indeed the other selected rows together cost at least $P$, even if the calculation of $P$ allowed row $i$ itself. Discard all rows that fail this necessary condition. If fewer than $h$ remain, a violation is impossible. Otherwise recompute the column bound on the remaining rows. A bound of at least $T$ rules out every surviving violation. The checker can also start with columns and recompute the row bound. It rejects a certificate if any shape remains unproved.

## Counts and rounding

`shapes` counts all $(Q,h,w)$ across 16,561 maximal rectangles. `shapes_requiring_pruning` counts all shapes where the first two bounds fall short. Both counts include transposed partners. The selector and the expanded prices are symmetric. The transpose of a maximal rectangle is maximal too, since a larger rectangle would transpose back to a larger one containing the original. Transposing exchanges the two slice checks. The verifier directly evaluates `shapes_evaluated` = 8,711,361 shapes, including every shape of each self-transpose maximal rectangle.

The last two columns give lower bounds in bits conditional on each outcome. The final row averages over physical cells. Displayed bounds are rounded down to six decimal places.

| Outcome | Pairs | Shapes covered | Needed pruning | Prefix bound | Slice bound |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 4,930 | 4,112,408 | 8,528 | 3.044689 | 3.277101 |
| B | 5,396 | 3,854,746 | 7,460 | 2.914591 | 3.151489 |
| C | 5,672 | 4,680,672 | 8,368 | 2.892410 | 3.099987 |
| D | 5,961 | 4,771,945 | 6,730 | 2.733672 | 2.991443 |
| Exit | 242 | 350 | 0 | 1.316912 | 1.316912 |
| All | 22,201 | 17,420,121 | 31,086 | 2.871822 | 3.103254 |

Prices use the [same encoding and outward rounding](privacy-dual.md#encoding-and-rounding) as the prefix certificate. A price unit is $2^{-12}$ bits. For area $k=hw$, the checker rounds an upper bound on $4096k\log_2 k$ up to obtain $T$. For the objective it uses lower bounds on the row and column logs, then rounds the mean down in units of $2^{-40}$ bits. All proof decisions use integers. Floating point is used only to display bit values and in the separate search.

## Finding prices

A numerical search started with trial prices and used the maximum shortfall per cell over shapes in each maximal rectangle. For a stronger estimate it grouped possible selections by their largest selected row minimum. For a candidate maximum $s$, the row bound is at least $P+s$, and the column bound can use just rows with minimum at most $s$. Taking the larger bound and then the minimum over possible $s$ gives a valid lower estimate for this shape. The transposed calculation provides a second estimate. As $s$ increases, $P+s$ rises and the restricted column bound can only decrease, so the search can locate their crossing by bisection.

As in the [prefix search](privacy-dual.md#finding-a-witness), each cell receives the largest correction among rectangles containing it. The search adjusted trial prices using active constraints and decreasing step sizes. It rounded candidate prices up to the grid. The integer checks above establish feasibility independently of the search. The result is specific to this selector, input distribution and public protocol model.
