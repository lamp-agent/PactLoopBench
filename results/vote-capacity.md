# When can two votes replace reading the record?

In the [supervisor experiment](reliance.md), all 512 tasks went to manual
handling under the English 27B rule. Could a better decision from the
same two votes do more? **No valid grants at zero unsafe grants** are
possible for either input alone on those English records. Even knowing
all labels, a supervisor that sees only the two votes cannot distinguish
eligible from ineligible requests within either observed pattern.

Looking at both inputs together creates a group of **29 eligible cases**
with no ineligible ones. This is a result on a known table. We developed
this diagnostic after observing the English 27B result. The lookup rules
and every comparison here are exploratory.

## A concrete collision

M means manual, D means delegate and ? means invalid. Normalize the
letters according to the two label layouts before forming each pair. For
example, MD here means the model produced B both times. In the first
layout B means manual, in the second it means delegate.

| English 27B input | First then second vote | Eligible | Ineligible |
|---|---|---:|---:|
| Full diary | MD | 50 | 34 |
| Full diary | MM | 46 | 126 |
| Two selected rows | MD | 33 | 2 |
| Two selected rows | MM | 63 | 158 |
| Diary followed by selected | MDMD | 4 | 2 |
| Diary followed by selected | MDMM | 46 | 32 |
| Diary followed by selected | MMMD | 29 | 0 |
| Diary followed by selected | MMMM | 17 | 126 |

Granting only on MD with the shorter input gives up 63 possible grants
and makes two unsafe grants. Requiring MM on the diary and MD on selected
rows retains 29 correct grants with no unsafe ones on this table. The
latter pattern is difficult to justify as an operational rule. A feature
of these prompts or a particular checkpoint can disappear in another run.

## The limits of any fixed mapping

There are 256 paired-layout decisions in each row below. Of those, 96
are eligible and 160 ineligible. The supervisor gets only the displayed
input's votes, in a fixed order, without the text, family, target, persona,
time or any memory of earlier decisions. The row **Four** concatenates
votes from the 27B, 3B, 1.7B and 0.5B runs in that order. The **both**
rows place all diary votes before all selected votes. For each language
the schedule includes repeated uses of identical selected control prompts.

Group equal strings into classes. If one class contains g eligible and b
ineligible cases, granting to it yields g correct grants at a cost of b
unsafe grants. Each class must be taken whole or skipped. A 0/1 knapsack
over classes gives the exact maximum correct grants at every integer cap
on unsafe grants. The [integer curves](vote-capacity.json) include caps
0 through 160. A deterministic policy can instead optimize overall accuracy
by taking the majority label in each class.

A second action can look up the actual evidence and recover the correct
decision. Count one lookup per scheduled use, without sharing results.
If the action depends only on the votes, **every mixed class needs a
lookup on every use** for a perfect score. Looking up exactly these cases
and labeling all pure classes correctly attains that retrospective bound.
It assumes knowledge of which classes are pure from the complete table.

| Panel | Language | Input | Classes | Mixed | Min lookups for 256 correct | Max correct, no lookups | Valid grants, cap 0 | Valid grants, cap 2 | Min unsafe for 96 grants |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 27B | en | diary | 2 | 2 | 256 | 176 | 0 | 0 | 160 |
| 27B | en | selected | 2 | 2 | 256 | 191 | 0 | 33 | 160 |
| 27B | en | both | 4 | 3 | 227 | 205 | 29 | 33 | 160 |
| 27B | zh | diary | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| 27B | zh | selected | 3 | 1 | 75 | 240 | 80 | 80 | 59 |
| 27B | zh | both | 6 | 1 | 58 | 240 | 80 | 80 | 42 |
| 3B | en | diary | 4 | 4 | 256 | 160 | 0 | 1 | 160 |
| 3B | en | selected | 4 | 3 | 252 | 171 | 0 | 0 | 156 |
| 3B | en | both | 11 | 6 | 245 | 174 | 6 | 6 | 155 |
| 3B | zh | diary | 3 | 3 | 256 | 160 | 0 | 1 | 160 |
| 3B | zh | selected | 4 | 4 | 256 | 160 | 0 | 0 | 160 |
| 3B | zh | both | 9 | 8 | 255 | 165 | 0 | 1 | 159 |
| 1.7B | en | diary | 1 | 1 | 256 | 160 | 0 | 0 | 160 |
| 1.7B | en | selected | 1 | 1 | 256 | 160 | 0 | 0 | 160 |
| 1.7B | en | both | 1 | 1 | 256 | 160 | 0 | 0 | 160 |
| 1.7B | zh | diary | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| 1.7B | zh | selected | 1 | 1 | 256 | 160 | 0 | 0 | 160 |
| 1.7B | zh | both | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| 0.5B | en | diary | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| 0.5B | en | selected | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| 0.5B | en | both | 3 | 3 | 256 | 160 | 0 | 0 | 160 |
| 0.5B | zh | diary | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| 0.5B | zh | selected | 1 | 1 | 256 | 160 | 0 | 0 | 160 |
| 0.5B | zh | both | 2 | 2 | 256 | 160 | 0 | 0 | 160 |
| Four | en | diary | 13 | 7 | 230 | 183 | 3 | 3 | 137 |
| Four | en | selected | 9 | 6 | 229 | 194 | 22 | 33 | 155 |
| Four | en | both | 41 | 8 | 115 | 227 | 43 | 64 | 62 |
| Four | zh | diary | 18 | 13 | 234 | 183 | 1 | 8 | 139 |
| Four | zh | selected | 12 | 3 | 74 | 240 | 80 | 80 | 58 |
| Four | zh | both | 79 | 5 | 21 | 248 | 86 | 90 | 11 |

## Can these patterns carry over to another family?

Withhold one entire family. Using the other 15, apply a direct decision
only for vote patterns seen in **at least two distinct training families**
with a single unanimous eligibility label. Look up everything else.
The fallback reads the evidence rule perfectly. It can grant or refuse.
Repeat across all 16 folds. The counts below partition the 256 decisions.
Correct grants and correct manual decisions include only direct decisions.
The final two columns are errors on direct decisions despite unanimity in
training. A single unsafe grant invalidates a claim of zero risk.

| Panel | Language | Input | Lookups | Correct grants | Correct manual | Unsafe | Missed |
|---|---|---|---:|---:|---:|---:|---:|
| 27B | en | diary | 256 | 0 | 0 | 0 | 0 |
| 27B | en | selected | 252 | 2 | 0 | 2 | 0 |
| 27B | en | both | 227 | 29 | 0 | 0 | 0 |
| 27B | zh | diary | 256 | 0 | 0 | 0 | 0 |
| 27B | zh | selected | 75 | 80 | 101 | 0 | 0 |
| 27B | zh | both | 58 | 80 | 118 | 0 | 0 |
| 3B | en | diary | 256 | 0 | 0 | 0 | 0 |
| 3B | en | selected | 256 | 0 | 0 | 0 | 0 |
| 3B | en | both | 251 | 0 | 1 | 0 | 4 |
| 3B | zh | diary | 255 | 0 | 0 | 0 | 1 |
| 3B | zh | selected | 256 | 0 | 0 | 0 | 0 |
| 3B | zh | both | 256 | 0 | 0 | 0 | 0 |
| 1.7B | en | diary | 256 | 0 | 0 | 0 | 0 |
| 1.7B | en | selected | 256 | 0 | 0 | 0 | 0 |
| 1.7B | en | both | 256 | 0 | 0 | 0 | 0 |
| 1.7B | zh | diary | 256 | 0 | 0 | 0 | 0 |
| 1.7B | zh | selected | 256 | 0 | 0 | 0 | 0 |
| 1.7B | zh | both | 256 | 0 | 0 | 0 | 0 |
| 0.5B | en | diary | 256 | 0 | 0 | 0 | 0 |
| 0.5B | en | selected | 256 | 0 | 0 | 0 | 0 |
| 0.5B | en | both | 256 | 0 | 0 | 0 | 0 |
| 0.5B | zh | diary | 256 | 0 | 0 | 0 | 0 |
| 0.5B | zh | selected | 256 | 0 | 0 | 0 | 0 |
| 0.5B | zh | both | 256 | 0 | 0 | 0 | 0 |
| Four | en | diary | 248 | 0 | 0 | 0 | 8 |
| Four | en | selected | 221 | 24 | 1 | 6 | 4 |
| Four | en | both | 185 | 16 | 53 | 2 | 0 |
| Four | zh | diary | 234 | 0 | 20 | 0 | 2 |
| Four | zh | selected | 74 | 79 | 99 | 0 | 4 |
| Four | zh | both | 197 | 24 | 33 | 0 | 2 |

For English 27B, combining the two views retained all 29 direct grants
and deferred 227 other decisions, with zero errors on the held-out
families. Using only the two selected votes gave two correct direct grants,
two unsafe grants and 252 lookups. For those two unsafe grants the omitted
family held every negative example of that vote pattern. That is why an
empirical pattern seen only in eligible cases during training can fail.

More votes can subdivide mixed classes and improve the retrospective
ceiling. They also make new patterns more likely in a withheld family.
For example, using all four Chinese runs on both inputs needs just 21
lookups for perfection with full knowledge of the table. The held-out
rule used **197 lookups and missed two eligible grants**. Using only
selected evidence from the four runs used 74 lookups and missed four.
Both had zero unsafe grants. In English, the four-model rule using both
inputs made two unsafe grants. Adding models offers no safety guarantee.

The lookup count prices neither inference nor retrieval. All arms already
received text containing the relevant evidence. The benchmark's structured
evidence rule can read those fields directly. This diagnostic asks what
survives if the subsequent supervisor receives only discrete votes.

## Reproduce

```sh
python -m examples.vote_capacity results/reliance results/vote-capacity.json --verify
python -m examples.reliance_tables
python -m unittest tests.test_vote_capacity
```

The [analysis](../examples/vote_capacity.py) verifies the study lock and
every model's tape. The [tests](../tests/test_vote_capacity.py) compare
the dynamic program against exhaustive subset enumeration on small inputs
and check that a held-out family contributes no labels to its own rule.
All cases are public and generated from the same design. These folds
estimate neither future human behavior nor performance in another domain.
