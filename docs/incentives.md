# Can a user do better by giving their agent fewer options?

The first owner ranks D above C. The second ranks C above D. Neither allows A or B. The [recall agents](ordinal.md) agree on C. If the first owner omits C, both agents agree on D, improving the first owner's rank from 1 to 2 while lowering the other's from 2 to 1. If the second owner allows only C, the very same omission costs both owners the deal.

**How much of this problem could a better rule remove?** Across all 21,959 feasible ordered pairs, recall allows a strictly profitable omission on 4,032. **The exact minimum is 3,768** for the class below. A central selector with both reports achieves that bound, a net reduction of 264. A [later experiment](protocols.md) implements the same table with two local agents in at most seven public actions and measures what their offers reveal.

[Try the offline examples](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/omission.html) · [Replay the cases](../results/incentives.json) · [Inspect the certificate checker](../pactloop/certificate.py)

## The finite question

- Two owners independently permit a nonempty subset of four named choices. Each ranks the permitted choices, allowing ties. There are 149 distinct [ordinal types](ordinal.md) per owner and 22,201 ordered pairs with equal weight.
- For **every** pair of reports a deterministic rule must select a mutually permitted, Pareto efficient option whenever one exists. If none exists it must exit. Every permitted option is strictly preferred to exit. The rule may depend on seat and option labels.
- A deviation removes exactly one permitted option, leaves at least one, and preserves the order and ties on the rest. The other owner reports truthfully. Evaluate both outcomes on the original true preferences. A strict improvement for the owner who changed the report is a profitable omission.
- Count each original pair at most once, even if several deviations work. Also count individual profitable deviations separately. With no common option an omission cannot create one. The 242 infeasible pairs contribute zero to both counts.

An omission describes a comparison between reports. Withdrawing genuine consent must always be respected. A change of mind is not evidence of dishonesty.

## Comparing the two rules

| Rule | Pairs where the first owner can gain | Second owner can gain | Both can separately gain | Either can gain | Profitable deviations / 146,616 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recall acting in both seats | 2,796 | 1,236 | 0 | 4,032 | 4,032 |
| Central choice table | 1,884 | 1,884 | 0 | 3,768 | 3,768 |

The central rule reduces the total while **increasing** opportunities for the second owner. Switching rules can change which pairs admit a profitable omission. Neither rule prevents manipulation. The lower bound is over all selectors in the class, including asymmetric ones. The supplied table remains unchanged upon exchanging the owners. This symmetry makes no promise about renaming the alternatives or equal benefits.

The [recall audit](../pactloop/incentives.py) gives several denominators. Each seat has 21,605 pairs with a legal omission, 21,463 of them originally feasible. In 19,819 there are at least two mutual choices. At least one seat has a legal omission in 22,185 pairs. Exactly 73,308 individual omissions per seat are possible. An opportunity is an existence statement for that pair. It does not indicate how often a person could predict and profit from the other person's private preferences.

In recall self-play all 4,032 profitable changes remove the original deal and hurt the other owner. Each seat can also lose an existing deal by omitting a choice on 1,644 pairs. Every one of the 492 fixed combinations of own type and omitted option loses a deal against at least one opponent type. Using the compressed reported ranks to value the new choice would miss 1,704 gains on the first side and 804 on the second.

## Why no efficient selector can beat 3,768

Write **F(i)** for all efficient choices at report pair i, including every tied label, or the singleton exit if necessary. An edge i → k removes one option for owner s. The value v below uses that owner's true ranking at i, including a zero for exit.

**Step 1. Local necessities.** Suppose a rule protects i against every single omission. Its choice x at i must belong to F(i). For each edge i → k there must exist at least one y in F(k) with v(y) ≤ v(x). Otherwise that edge gives a strict improvement whatever the rule picks at k. Let A(i) contain the choices x surviving all these checks. This is a necessary condition only.

There are **3,276** pairs with empty A(i). Every admissible rule is manipulable there. Of these, 1,596 have two common choices, 1,248 have three, and 432 have four.

**Step 2. Conflicts between pairs.** Suppose A(i) is nonempty. If i is protected, what choices remain possible for the same rule at a target k?

- When k = i, its choice must belong to A(i).
- For an omission i → k, its choice must be some y in F(k) with v(y) ≤ v(x) for at least one x in A(i).

Denote this necessary set by B(i,k). If two distinct sources i and j require disjoint sets B(i,k) and B(j,k), no deterministic selector can protect both sources. At least one more original pair is manipulable.

Here is the first [certificate triple](../results/optimal/conflicts.json). Digits give the original rankings in A, B, C, D order. A zero forbids that option.

| Index | First | Second | Possible choices after local checks | If this source is protected, the target must choose |
| ---: | --- | --- | --- | --- |
| 2040 | 0122 | 2211 | C or D | D |
| 9339 | 1233 | 2201 | B | B |
| 2038, the target | 0122 | 2201 | None | Its efficient options are B and D |

From 2040 the second owner omits C. Choosing B at the target would reward that owner. From 9339 the first owner omits A and its remaining ranks compress to 0122. Choosing D would reward that owner. The target cannot simultaneously choose B and D.

The checker verifies **492 such conflicts**. Their 984 charged sources are distinct and all have nonempty A, so none was counted in step 1. Targets can repeat because only the sources are charged. Together these give at least **3,276 + 492 = 3,768** vulnerable pairs.

**Step 3. Attainment.** The [choice table](../results/optimal/choices.json) lists one outcome for each report pair. Verification checks permission and efficiency at every entry, then directly examines all 146,616 legal deviations. Exactly 3,768 original pairs admit a profitable omission. Each contributes precisely one profitable deviation. Since each vulnerable pair requires at least one profitable deviation, this same table minimizes both counts.

## Check or rediscover the result

Rows and columns use lexicographically sorted dense types. Flat index i = 149 × row + column, starting at zero. Letters a–d are choices and a dash denotes exit. Each conflict record is a triple [source, source, target]. Neither the counts nor a solver status are trusted by the standard-library checker.

```sh
python -m pactloop.incentives --verify results/incentives.json
python -m pactloop.certificate results/optimal
python -m unittest tests.test_certificate
```

The optional [search program](../examples/search_certificate.py) uses SciPy with `scipy.optimize.milp` to find a symmetric selector and to pack conflicts with disjoint sources. It searches for a minimum number of profitable deviations. The independent lower-bound check establishes optimality for vulnerable pairs too. Equivalent witnesses can differ. Use a new or empty directory.

```sh
python -m examples.search_certificate --out runs/fresh-certificate
python -m pactloop.certificate runs/fresh-certificate
```

## Scope and prior work

Counting manipulable profiles has a long history, including [Fristrup and Keiding on two-person rules](https://doi.org/10.1007/s003550050117) and [Maus, Peters and Storcken on anonymity and unanimity](https://doi.org/10.1007/s00355-006-0202-3). This experiment supplies a machine-checkable result for one specific four-choice domain. We make no priority claim. Allowing other kinds of reports, randomization, explicit outside payoffs, strategic delay or voluntary breakdown changes the question. The counts do not establish optimal performance by language models or real agents.
