# Can an unreliable model help check permissions safely?

**Under a specific assumption, yes.** Suppose each user has a separate
authoritative, current yes-or-no record for this draft. The router can
read a record without sending a message or interrupting either person.
An agent's vote only chooses which record to read first. The router
stops on a no. Otherwise it checks the other record and requires a second
yes before sending.

[Explore the trade-off offline](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/check-order.html) · [All policies and fronts](consent/verification.json) · [Code](../pactloop/verification.py)

For the English 3B run, always checking the sender first used **384 reads**.
Checking the side with fewer affirmative votes first used **348**. Learning
the order from the other three writing blocks used **327**. Each procedure
sent exactly the 64 mutually wanted messages and nothing else across 256
events. The best single mapping from the same vote patterns, chosen after
seeing all outcomes, uses **325**.

This is an exploratory simulation designed after freezing the [vote
experiment](../docs/consent-plan.md). A wrong model answer can cost another
lookup. The authorization guarantee comes from the two records. An
incorrect, stale, ambiguous or unavailable record violates the assumptions.
A real system would also need an agreed process for obtaining and updating
these permissions. We never ask participants, make network requests or
equate record access with a person's willingness to be contacted.

## What can the router observe?

Each decision uses both label layouts for each representative in the
**private** view, with the same target and mood. Normalize the sender's
two votes followed by the recipient's two as 0, 1 or ? for invalid.
There are 32 × 2 × 2 × 2 = 256 decisions per language and ordered pair
of systems. A decision has one of four outcomes, each present 64 times.
Each row below gives the same checkpoint to both people. The
[cross-play tables](consent-pairs.md) also allow different checkpoints.

* **Fixed** checks the sender first, for 256 sender and 128 recipient
  reads. Reversing the order reverses the counts.
* **Fewer yes** first checks the person whose agent gave fewer positive
  votes. Invalid votes add no positives. Ties go to the sender.
* **Held out** chooses the order using three writing blocks. For every
  vote pattern, count which person more often cast the unique veto in
  those training labels. Check that person's record first. Unseen
  patterns and ties use fewer yes. Each test block contains 64 events.
  Choosing who goes first never uses either test label. Both checks use
  the simulated truth only when their turn arrives.
* **Best fixed mapping** is a retrospective lower bound on reads when a
  single mapping from vote patterns to orders applies to the entire set.
  A fold-specific mapping has a different function class. We do not use
  this retrospective mapping to label test examples.

| Model | Language | Fewer yes | Held out | Club | Studio | Visit | Work | Best fixed mapping |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 3B | en | 348 | 327 | 81 | 84 | 82 | 80 | 325 |
| 3B | zh | 368 | 368 | 92 | 94 | 94 | 88 | 368 |
| 27B | en | 320 | 320 | 80 | 80 | 80 | 80 | 320 |
| 27B | zh | 320 | 320 | 80 | 80 | 80 | 80 | 320 |
| 1.7B | en | 378 | 381 | 94 | 98 | 93 | 96 | 377 |
| 1.7B | zh | 371 | 363 | 92 | 89 | 92 | 90 | 362 |
| 0.5B | en | 384 | 384 | 96 | 96 | 96 | 96 | 384 |
| 0.5B | zh | 385 | 376 | 94 | 92 | 96 | 94 | 374 |

Both 27B runs attain **320** using the simple fewer-yes rule. That
happens even though [the underlying votes](consent.md) are imperfect.
The only costly mistake here is reading a yes before a no in a
disagreement. At the other extreme, training on the other three
blocks for a Chinese 0.5B sender and 1.7B recipient takes 385 reads,
one more than a fixed order. Learning an order does not guarantee
an improvement on a new block.

## The exact limit

Require correct routing for **every** possible combination of votes and
permission states, including combinations absent from the evaluation.
No prior world, title, request text, source block or later answer is
visible to the fixed mapping before its first check.

Every order must read at least one permission. Without a read, identical
votes can occur when both users consent or both refuse. After a single
yes, the other person can still refuse. After a single no, a second
check cannot change the outcome. These observations characterize an
optimal decision tree at each pattern.

In one pattern with counts n00, n01, n10, n11 in sender-recipient order,
let n be their sum. The possible nondominated candidates for the two
people's read counts are

```text
sender first       (n, n10 + n11)
recipient first    (n01 + n11, n)
```

The minimum total is n + n11 + min(n01,n10). Summing over all patterns
gives **320 plus the number of misordered unique vetoes**. The 320
is a universal minimum on this balanced schedule, attainable when the
votes suffice to identify the veto holder whenever users disagree. Both
yes always costs two. Both no costs only one. A fixed-first policy
misorders 64 of the 128 disagreements. The fewest possible reads to
establish both exact decisions under the same worst-case requirement is
512, since a no leaves the unseen decision unresolved.

## Does efficiency favor one person?

Each entry is sender reads / recipient reads. The cheapest column breaks
ties by smaller maximum load, then sender load. The next column minimizes
the larger person's count first, then total and sender load. The last
column minimizes the larger **expected** count over randomized mixtures
of mappings. These last three columns use the complete outcome table
and are retrospective.

| Model | Language | Fewer yes | Held out | Cheapest | Smallest maximum | Mixed expectation |
|---|---|---|---|---|---|---|
| 3B | en | 212 / 136 | 128 / 199 | 130 / 195 | 172 / 191 | 167.14 / 167.14 |
| 3B | zh | 240 / 128 | 240 / 128 | 240 / 128 | 240 / 128 | 186.39 / 186.39 |
| 27B | en | 192 / 128 | 192 / 128 | 128 / 192 | 128 / 192 | 160.00 / 160.00 |
| 27B | zh | 192 / 128 | 192 / 128 | 128 / 192 | 128 / 192 | 160.00 / 160.00 |
| 1.7B | en | 156 / 222 | 198 / 183 | 160 / 217 | 202 / 181 | 188.50 / 188.50 |
| 1.7B | zh | 234 / 137 | 222 / 141 | 219 / 143 | 199 / 171 | 184.41 / 184.41 |
| 0.5B | en | 256 / 128 | 256 / 128 | 128 / 256 | 128 / 256 | 192.00 / 192.00 |
| 0.5B | zh | 255 / 130 | 150 / 226 | 146 / 228 | 151 / 224 | 188.84 / 188.84 |

For English 3B, the cheapest mapping shown uses 130 and 195 reads.
Minimizing the heavier burden reduces the maximum from 195 to 191
at the price of **38 extra reads** in total. If a shared random choice
of order policy is allowed, mixing (130,195) and (214,132) with first
weight 82/147 gives both people **1,170/7** expected reads. A single use
still follows one actual order. No randomness changes who may be contacted.

## Reproduce the Pareto frontier

The [solver](../pactloop/verification.py) adds each pattern's two cost
vectors. At each accumulated sender cost it keeps the least recipient
cost. Dropping the rest cannot remove a better completion, since future
vectors are independent of the current path. The final sweep keeps
only points that reduce recipient cost as sender cost increases. A
stored witness lists O for sender first or R for recipient first,
in lexicographic order of the keys of `signature_counts`. We replay the
two deterministic optima against the simulated private records.

Mixtures fill the convex hull. On each lower hull edge the larger load
is the maximum of two affine functions. A minimum occurs at an endpoint
or where both loads coincide. We test these candidates with exact
rational arithmetic. `balanced_mix.policies` contains two zero-based
frontier indices. `balanced_mix.first_probability` stores the probability
of the first choice as a fraction.

```sh
python -m examples.consent_results --check
python -m examples.consent_tables
python -m examples.build_check_order --check
python -m unittest tests.test_verification tests.test_verification_mix
```

The tests exhaustively compare small deterministic policies, enumerate
all 81 possible signatures and independently check random finite
frontiers against all segment intersections. Results exclude the model
inference cost. If votes are not already available, obtaining four votes
may be more expensive than reading two records directly.
