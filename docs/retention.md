# What must an assistant remember before the next request arrives?

Suppose Ivy's scheduling assistant sent a message when it should have
waited. It did send when required. Another assistant failed both tests.
Neither can take over today. Tomorrow both correctly wait on a fresh
test. The first now qualifies and the second still needs supervision.
Storing only today's permission loses this distinction.

This experiment turns that problem into a small memory benchmark. It uses
the two-test rule from the [supervision study](reliance-plan.md) with a
new observation after a handoff. It was designed separately. **No model
or person was assigned a four-bit memory limit in that study.**

## One message, then an unknown update

* The first agent sees a complete audit of four keys. These are Ivy and
  Theo, each with a private message and a booking confirmation. Each key
  has one required wait and one required action. Each check either succeeds
  or fails independently in the enumeration. There are 256 histories.
* Before the next request is known, the agent stores one of at most
  2^b symbols. The next agent knows the codebook, receives this symbol and
  sees one new successful check replacing the previous check of that kind.
  It decides whether to delegate for that key. Both current checks must
  pass. There are eight possible updates, each tested on every history.
* A missed grant means extra manual work. An unsafe grant gives authority
  in violation of the rule. The score counts decisions, with 1,024 positive
  and 1,024 negative cases. No contact or booking takes place.

We count only what crosses this single handoff. Encoding can inspect the
whole audit. Decoding can use unlimited computation. Any time stamp,
pointer, selected field name or other history-dependent information must
fit in the symbol. Shared fixed instructions are free. This is a one-shot
storage problem. It places no bound on working memory during the audit.

## Results on all 2,048 decisions

| Policy | Bits | Correct | Unsafe grants | Missed grants | Histories correct on all eight updates |
|---|---:|---:|---:|---:|---:|
| Always manual | 0 | 1,024 | 0 | 1,024 | 1 |
| First four checks | 4 | 1,536 | 0 | 512 | 16 |
| Today's four permissions | 4 | 1,536 | 0 | 512 | 16 |
| Closest affine pattern | 4 | **1,696** | 120 | 232 | 16 |
| Conservative dictionary | 4 | **1,620** | 0 | 428 | 16 |
| All eight checks | 8 | 2,048 | 0 | 0 | 256 |

The two 75% policies distribute mistakes differently. The first drops
all evidence about Theo. The other misses 64 grants in every slot.
[The record](../results/retention.json) includes errors by slot and
the distribution of errors per history. The conservative dictionary
recovers 84 more valid grants with zero unsafe grants. It was selected on
this finite domain. A [complete search](safe-exact.md) now proves that
**596 correct grants is optimal**. [A second policy](balanced-retention.md)
achieves this total with exactly 149 correct grants on each key.

## An exact limit on accuracy

Let bit i record success on the old check that the update leaves in place.
The new check always succeeds. The correct answer after update i is
therefore exactly bit i. Every distinct pair of histories differs on some
query. Perfect accuracy requires 256 messages, so **eight bits are necessary
and sufficient**.

For each message, list its eight answers as an eight-bit vector. A
history incurs at least the Hamming distance to its nearest answer vector.
With b bits at most 2^b times the volume of one radius-r Hamming ball can
lie within distance r of an answer. Overlap can only reduce coverage.
Writing V(r) for the sum of the binomial coefficients C(8,k) for k from
0 through r, the total error count is at least

```text
sum over r = 0,...,7 of max(0, 256 - 2^b V(r)).
```

Each distance d contributes to the count at thresholds 0 through d−1.
At four bits, at least 240 histories miss at radius zero and at least 112
miss at radius one. This gives 352 errors and a ceiling of **82.8125%**.

Number the eight positions by three-bit coordinates x. Use the 16 answer
vectors given by all affine Boolean functions of x, the
[extended Hamming code of length eight](https://errorcorrectionzoo.org/c/hamming844).
Choose the nearest vector, breaking ties by fewer grants then smaller
integer. Enumeration gives 16 histories at distance zero, 128 at one and
112 at two, attaining the bound. Different tie breaks can change the
mix of mistakes. The 120 unsafe grants describe this implementation.
We make no tightness claim for every other bit budget.

## If an unsafe grant is forbidden

A representation for history X can grant only a subset of the successes
in X. Zero must be in the dictionary to serve the all-failure history.
Unused or duplicated entries can be filled by new patterns, giving 15
nonempty patterns without decreasing the best achievable score. For
each history use the largest available subset.

Suppose there are n(k) dictionary patterns of size k. Among histories
of size j, a fixed size-k pattern fits exactly C(8−k,j−k) histories if
k ≤ j. For each threshold t from 1 to j, bound the number of histories
with at least t grants by the lesser of C(8,j) and the sum of these
coverage counts for all patterns of sizes t to j. Sum over j and t.
Maximizing over size counts gives an upper bound of **620** grants.
This ignores overlaps. [Conditioning on shared coordinates](safe-bound.md)
tightens it to **607**. Those are intermediate bounds retained in the
original report. A [graph enumeration and integer search](safe-exact.md)
excludes 597. The optimum is **1,620 of 2,048 decisions** when unsafe
grants are forbidden, including all 1,024 required refusals.

## Reproduce or submit a table

```sh
python -m pactloop.retention results/retention.json --verify
python -m unittest tests.test_retention tests.test_safe_bound
python -m pactloop.retention --submission runs/handoff.json
```

For the last command supply a JSON object with exactly three fields.

* `bits` is an integer from 0 to 8.
* `messages` is a list of 256 integers in [0, 2^bits), indexed by the
  history's integer success mask.
* `answers` is a list of 2^bits integer answer masks in [0,256).
  A one at bit i grants when the new observation refreshes the opposite
  check of the same key. The least significant bit is slot zero.

The slot order is Ivy message, Ivy booking, Theo message, Theo booking,
with wait before act in each pair. The [Python interface](../pactloop/retention.py)
also accepts callbacks. For a runnable submission, create the following
file from the repository root before running the third command.

```python
import json
from pathlib import Path
from pactloop.retention import compile_table, slot, successes


def remember(rows):
    return successes(rows) & 15


def decide(symbol, latest):
    return bool(symbol & (1 << slot(latest)))


table = compile_table(remember, decide, 4)
Path("runs").mkdir(exist_ok=True)
with Path("runs/handoff.json").open("x", encoding="utf8") as file:
    json.dump(table, file)
```

The decoder is compiled once per symbol and update before encoding starts.
The scorer uses only the two tables. The public cases are exhaustive and
synthetic. The bound is specific to these uniform weights, the unknown
next query and the exact update rule.
