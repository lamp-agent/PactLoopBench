# Implementing the four-option selector in seven turns

[The compiler](../examples/seven.py) takes the [public choice table](../results/optimal/choices.json)
and returns two policies, one for each role. For this table, all 22,201 ordered
pairs reproduce the target outcome within seven individual actions, counting
the final acceptance or walk. [Five actions are impossible](protocols.md)
for this fixed table. [Seven are necessary](top-first.md) under the additional
unique-favorite opening convention used here. A [second compiler](../examples/shorter.py)
reduces the mean duration and the information disclosed by both sides.

## How the two agents coordinate

The compiler treats opener types as rows and responder types as columns.
A public sequence of offers leaves a set of possible rows and columns. When
all remaining outcomes for a sender's type equal the pending offer, the sender
can accept immediately. If all imply no agreement, the sender can walk.

1. Each side starts with a top-ranked option. Ties go to the smaller group.
2. On turn three the opener divides its remaining types across permitted
   offers. The compiler favors higher ranks and smaller groups, with a penalty
   for repeating the opening offer.
3. On turn four the responder divides the remaining columns. The compiler
   places the most constrained column first and keeps a placement only when
   the next step can encode the resulting group. If the greedy assignment
   fails, it tries moving one opener type to another turn-three group.
4. On turn five, consider each remaining row's vector of outcomes across the
   surviving columns. Rows with identical vectors can send the same offer.
   Different vectors get distinct offers. The compiler checks up to 24
   assignments, requiring every sender to permit its assigned offer.
5. The responder now knows the relevant vector and its own column. It can
   accept, walk, or propose the target. In the last case the opener accepts
   on turn seven. The table has already been checked for mutual permission.

The search is heuristic and can fail on other tables. Each deployed callback
keeps only its role's decisions, indexed by its own ordinal type and the
current phase's public offers. Unknown histories trigger a walk. Pairing
either callback with a different protocol can change the outcome.

## Communication cost

The protocol takes 104,228 actions, including 82,027 offers, for a mean of
4.695 actions per pair. Under independent, uniformly distributed ordinal types,
an observer knows its own type and both policies. Comparing the full transcript
against the final outcome alone gives the following leakage about the peer.

| Observer | Additional information in bits, mean | Additional pairs with a uniquely identified peer type |
| --- | ---: | ---: |
| Opener | 2.369 | 661 |
| Responder | 3.311 | 2,961 |

These counts refer to ordinal types. Many raw ratings have the same ordinal
type. The same choice rule gives both seats symmetric outcomes, yet the
sequence reveals more to the responder.

## Reproduce from the repository root

```python
import json
from pathlib import Path

from examples.seven import build
from pactloop.data import digest
from pactloop.disclosure import audit

rows = json.loads(Path("results/optimal/choices.json").read_text(encoding="utf-8"))
report = audit(build(rows))
assert report["choice_sha256"] == digest(rows)
print(report["turns"])
for role in ("opener", "responder"):
    print(role, report[role]["extra_bits"], report[role]["newly_identified"])
```
