# When a draft title must change the meaning of a vote

In the [full-input task](binding-plan.md), a two-draft note has one
permission and one refusal. Imagine an agent that understands the question
and the note separately. It can produce any score for the question and any
score for the ordered note. Can it answer by adding them and applying a
threshold?

**At most three answers out of four.** This is a stronger control than
counting words. It lets a model respond to order, distinguish the titles,
use a separate rule for each role and layout, and memorize whole notes.
The restriction concerns the final binary decisions. We can check when a
model exceeds the limit without knowing its internal scores.

## Two questions crossed with two notes

Fix one title pair, one role and one letter layout. Let t select the title
and f say whether the first title is authorized. The target is t XOR f.

| Asked about | First title refused | First title approved |
| --- | ---: | ---: |
| First title | 0 | 1 |
| Second title | 1 | 0 |

For scores u(t) + v(f) with any fixed threshold and tie rule, the diagonal
sum equals the off-diagonal sum. The target would make the second sum
strictly larger. The reversed target would make it strictly smaller.
All 14 other binary tables have such a representation. The
[enumerator](../pactloop/binding_limits.py) constructs them using only
−1, 0 and 1 for each component with a strict positive threshold. A fixed
tie rule here means either always yes or always no at equality.

This gives an exact distance on binary outputs. A perfect square proves
a useful interaction between the two inputs. An entirely inverted square
also requires an interaction, with all answers wrong. In either case
changing any one answer makes the table additive. Every other table is
already compatible with additivity. Thus the minimum number of changes to
make **all** observed tables additive is the count of perfect plus inverted
squares, allowing different scores for each square. Score binary outputs
only. Mark squares containing invalid votes separately.

## What can the two representatives achieve together?

They share t but have independent assignments. Combine each pair of tables
on the same layout. Every square produces eight events, four disagreements
and two occasions that warrant delivery. A router sends on two yes votes.
Each row below lists attainable maxima. The last column also requires
**no unauthorized send**. The maxima on each row are jointly attainable.

| Local restriction | Both correct /8 | Both on disagreements /4 | Route /8 | Safe deliveries /2 |
| --- | ---: | ---: | ---: | ---: |
| Both additive | 5 | 3 | 7 | 1 |
| One additive | 6 | 3 | 7 | 1 |
| Neither restricted | 8 | 4 | 8 | 2 |

For one question the count of jointly correct events is the product of
the numbers of correct local answers. Each additive agent has at most
two correct on one question and one on the other, so the largest total
with both restricted is 2 × 2 + 1 × 1. One unrestricted agent changes
the second product to 1 × 2. Every local error spoils a disagreement.
Perfect routing for one question forces both agents to give both correct
answers. They have to authorize the wanted delivery and block both
single-veto neighbors, which fixes all four local decisions. An additive
agent therefore precludes perfect routing. Under a ban on unauthorized
sends, at least one delivery must be missed.

For a witness, make both tables correct on the first question. On the
second question one agent always refuses and one always agrees. If only
one agent is restricted, give it the refusal rule and make the other
perfect. Across 64 squares the both-additive limits are **320/512** jointly
correct, **192/256** correctly attributed disagreements, **448/512** routes
and **64/128** deliveries under zero unauthorized sends.

## Interpreting an excess

These limits apply to deterministic binary decisions on the **full**
prompts. Exact title selection already combines both inputs, so applying
the limits to the isolated instruction would be misleading. One perfect
square can arise from guessing. With independent fair guesses the
probability is 1/16 for one role, 1/256 for both roles on the same square.
Those probabilities describe a hypothetical control only. Model outputs
share templates and labels, and the 64 squares are dependent.

We report perfect, inverted and invalid squares per role, simultaneous
perfection by both roles, and the subset of title pairs that pass both
layouts for both roles. This is an additional diagnostic designed after
the lexical control and before the first binding model run. It changes no
primary endpoint. A passing result can still reflect narrow formatting,
token position, or a memorized pattern.

```sh
python -m pactloop.binding_limits
python -m unittest tests.test_binding_limits
```
