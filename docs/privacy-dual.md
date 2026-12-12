# How much can a public negotiation hide?

For the [fixed symmetric choice table](../results/optimal/choices.json), every deterministic local protocol reveals at least **2.871822 bits** about the two private rankings combined, beyond what the public result already reveals. This is an average over independent uniform draws of two [ordinal types](ordinal.md). Each side knows its own type and the protocol. One participant may learn more than the other.

The [earlier weighted bound](../results/privacy-bound.json) was 2.013277 bits. Both calculations concern exactly the same 22,201 ordered pairs. The [protocol comparison](protocols.md) gives attainable costs for implementations of this table. For example, [Shorter](../results/shorter.json) reveals about 5.262 bits. The minimum disclosure remains open.

## Verify the certificate

From a checkout, run either command with Python 3.10 or later. The second also works with site packages disabled.

```sh
python -m pactloop.privacy_dual results/optimal results/privacy-dual.json
python -I -S -B pactloop/privacy_dual.py results/optimal results/privacy-dual.json
```

The [checker](../pactloop/privacy_dual.py) needs just the table and a [19 KB witness](../results/privacy-dual.json). It pins the table by SHA-256, expands 6,584 prices, checks 17,420,121 inequalities and recomputes the entire summary. The exact certified lower bound is `3157601731033 / 2^40` bits. Numerical search and model inference play no part in verification.

## Why a price on each cell gives a lower bound

Assume every paired input terminates with the specified public result. Each message depends only on the speaker's type and the public history. Both parties observe the complete transcript, including stopping and the result. There is no hidden mediator, randomness or private communication.

A fixed prefix leaves a rectangle of possible input pairs. Initially every pair is possible. The next message can restrict only the speaker's axis. Every completed transcript therefore occupies a rectangle of a single result label. Labels `a` through `d` remain distinct even when tied in a ranking. The 242 exits form a fifth label, `-`.

At a cell $e$, let $r_e$ and $c_e$ count occurrences of its label in its row and column. If its transcript rectangle has $u$ rows and $v$ columns, the opener's possible partner types fall from $r_e$ to $v$ and the responder's from $c_e$ to $u$. Each posterior is uniform. The sum of the two reductions in entropy is

$$
\log_2(r_e c_e)-\log_2(uv).
$$

The first term is fixed by the table. To bound the second term, allow a fractional partition into any nonempty single-label rectangles $R$ of area $k_R$. Choose nonnegative weights $x_R$ that cover each cell exactly once, maximizing

$$
\sum_R x_R k_R\log_2 k_R, \qquad \sum_{R\ni e} x_R = 1 \quad \text{for each cell } e.
$$

Every protocol gives a feasible integral partition. The linear program's dual minimizes the sum of cell prices $p_e$ subject to

$$
\sum_{e\in R} p_e \ge k_R\log_2 k_R \quad \text{for every } R.
$$

Multiply each inequality by $x_R$ and sum. Each price is counted exactly once. The average extra disclosure of any protocol is therefore at least

$$
\frac{\sum_e \log_2(r_e c_e) - \sum_e p_e}{22201}.
$$

## How to check every rectangle

For one label at a time, record each row's matching columns as a bit mask. Close the nonempty masks under nonempty intersections. For each resulting column set take every row containing it. These are precisely the maximal rectangles. Indeed, taking all those rows preserves the intersection that generated the column set. Conversely, each maximal rectangle contains every column common to its rows and every row covering its columns.

Checking only maximal rectangles would miss cheap subsets. Four prices of 0, 0, 4 and 4 pass the area-four test, yet the zeroes could share a row and fail the area-two test. The checker sorts all prices in each maximal rectangle and checks that the first $k$ sum to at least $k\log_2 k$ for **every** positive prefix length. This suffices for every subset of $k$ cells. Every rectangle lies inside a maximal one.

| Outcome | Ordered pairs | Maximal rectangles | Prefixes checked |
| --- | ---: | ---: | ---: |
| A | 4,930 | 4,384 | 4,112,408 |
| B | 5,396 | 3,680 | 3,854,746 |
| C | 5,672 | 4,308 | 4,680,672 |
| D | 5,961 | 4,175 | 4,771,945 |
| Exit | 242 | 14 | 350 |
| Total | 22,201 | 16,561 | 17,420,121 |

The prefix test also covers nonrectangular subsets. This extra restriction can weaken the resulting bound. The certificate establishes feasibility of these prices. It leaves open both the best dual objective and whether any optimal partition can be implemented by a protocol.

## Encoding and rounding

Each label has a separate Base64 block of unsigned big-endian 16-bit integers in units of $2^{-12}$ bits. In that label's mask list, assign equal masks the same integer ID in first occurrence order, starting at zero and including empty masks. Give a matching cell $(i,j)$ the sorted pair of IDs for rows $i$ and $j$. Store one price per distinct pair in lexicographic order. Symmetry allows this sharing. The proof counts all physical cells after expansion, including both orders of each off-diagonal pair.

All inequalities use integers. To enclose $2^{40}\log_2 n$, normalize $n$ to a power of two times a mantissa in $[1,2)$. Square 40 times, each time doubling the exponent and renormalizing. Lower and upper mantissas use 96 fractional bits, rounding down and up respectively after squaring and any division by two. Monotonicity preserves enclosure. The final lower exponent and upper exponent plus one bound the scaled logarithm. Powers of two are exact.

For the prefix test the checker rounds the upper bound on $4096k\log_2 k$ up to an integer. For the objective it uses lower bounds on the row and column logarithms. Symmetry makes the two sums equal. The final division by 22,201 rounds down in units of $2^{-40}$ bits. Only the human-readable bit fields need conversion to floating point.

## Finding a witness

The search used a numerical heuristic. For trial prices $z$ and a maximal rectangle $Q$, let $S_Q(k)$ be the sum of its $k$ cheapest trial prices. Compute

$$
d_Q = \max_{1\le k\le |Q|}\left(\log_2 k- S_Q(k)/k\right),
\qquad p_e = z_e + \max_{Q\ni e} d_Q.
$$

Every cell of $Q$ receives a correction of at least $d_Q$. Any $k$ cells in it therefore have corrected sum at least $S_Q(k)+k d_Q$. This gives feasible prices in exact arithmetic. To improve them, minimize the sum of corrected prices using subgradients from the active rectangles and prefixes. The search shared parameters as above, used adaptive steps with cosine decay and retained the lowest sum found. It rounded the corrected prices up to the published grid. Anyone can try different prices and check them against the same integer tests.

The result covers protocols implementing this exact table. A different selector, a nonuniform population or a protocol with hidden information requires separate analysis. The bits describe inferences about ordinal types in this finite model. They do not measure disclosure of human identities.
