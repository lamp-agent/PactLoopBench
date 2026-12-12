# What one forgotten offer costs

A [new negotiation](../data/prospective/cases.json) about a music request failed even though the owners had a compatible choice. This led to a separate, exploratory question. How many such failures are possible if both agents rank four options and can exchange at most eight actions?

Consider a simpler case. The first owner permits only A. The second prefers B, C and D to A, in that order. With the original `bargain` policy, the first agent proposes A, the second counters with B and the first walks away. Both owners would have accepted A.

With [`recall`](../pactloop/ordinal.py), the sequence is **A, B, A, C, A, D, A, accept**. Change only the second owner's permission for A to zero. Now the last action is a walk. A seven-action limit would miss both decisions.

## What the policy can see

An agent sees only its own ratings, the pending offer and the public negotiation history. It remembers offers within this phase. A counteroffer cancels the previous pending proposal. To revisit an expired offer an agent has to propose it again.

- Accept an authorized pending option if the agent itself already offered it.
- Otherwise compare permitted incoming proposals with the agent's untried options. Choose the highest rating. Break ties by earliest incoming offer, then by menu order. Accept if it is pending and reoffer or propose it otherwise.
- If the agent has exhausted its options and the counterparty is still trying new ones, repeat the first authorized proposal while there is room for a reply. Otherwise walk.

This policy is evaluated on its own. The [prespecified message experiment](../results/split-replies.md) still uses the original planner.

## Full comparison

An owner rates A through D from 0 to 5. Zero forbids an option. At least one option must be allowed. There are 6⁴ − 1 = 1,295 raw profiles. Replacing positive ratings by their dense ranks preserves ties and order. For example, (5, 0, 2, 5) becomes (2, 0, 1, 2). There are 149 ordinal types, with 4, 18, 52 and 75 types permitting one, two, three and four options respectively.

Each of the **22,201 ordered pairs** gets equal weight. The first seat opens. Of those pairs, 21,959 have a common option. All nine matchups walked away on the other 242. No matchup timed out or produced an invalid or unauthorized action. The final column counts offers across all pairs, including unsuccessful games. An agreement is Pareto efficient when no permitted option improves one owner's outcome without lowering the other's.

| Opener | Responder | Deals | Avoidable exits | Efficient deals | Offers |
| --- | --- | ---: | ---: | ---: | ---: |
| bargain | bargain | 21,205 | 754 | 20,373 | 49,967 |
| bargain | first_allowed | 21,799 | 160 | 19,628 | 28,514 |
| bargain | recall | 21,397 | 562 | 21,181 | 51,103 |
| first_allowed | bargain | 21,365 | 594 | 20,339 | 41,227 |
| first_allowed | first_allowed | 21,959 | 0 | 19,563 | 26,807 |
| first_allowed | recall | 21,397 | 562 | 20,591 | 41,683 |
| recall | bargain | 21,799 | 160 | 21,215 | 51,883 |
| recall | first_allowed | 21,799 | 160 | 19,664 | 29,002 |
| recall | recall | 21,959 | 0 | 21,959 | 52,955 |

The original self-play agents had already proposed a compatible option in every one of the 754 avoidable exits. Switching both agents to recall recovered all 754, improved 832 agreements for at least one owner without hurting the other, preserved both ranks on 20,309 pairs and shifted benefit from one owner to the other on 64. It required 2,988 additional offers. The faster `first_allowed` accepts the first permitted incoming proposal. It misses Pareto improvements on 2,396 deals.

## What the result leaves open

Even when recall plays itself, the opener gets its favorite jointly available rank in 15,985 cases and the responder in 18,607. With ratings (0, 1, 2, 3) and (3, 3, 1, 2) the agents choose B, yielding (1, 3). They could have chosen D for (3, 2), improving both the sum and the smaller benefit under those numerical ratings. Pareto efficiency alone does not guarantee equity. The [incentive audit](incentives.md) asks whether an owner can improve their own outcome by withholding an option.

These are exact finite counts under a fixed menu, no outside option with positive value, fixed permissions during the game, no discounting and a specific deadline. They do not predict behavior with people, arbitrary opponents, language models, or other menus.

## Independent implementation of the checks

The [second checker](../examples/check_ordinal.py) calls the same policy but separately implements the population, game transitions and grading. It caches individual actions and plays every ordered pair to completion. A type with k distinct positive ranks represents C(5, k) raw profiles. The checker also compares all reached raw actions with the corresponding dense-rank actions. All agree.

| Population | Ordered pairs | Feasible | Efficient deals | Necessary exits | Deals only on action eight |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinal | 22,201 | 21,959 | 21,959 | 242 | 52 |
| Raw | 1,677,025 | 1,664,975 | 1,664,975 | 12,050 | 2,000 |

Run these offline from a checkout. The unit test recomputes both published records. The first command evaluates nine pairings and the second checks recall self-play.

```sh
python -m pactloop.ordinal --out runs/ordinal.json
python -m examples.check_ordinal --out runs/ordinal-check.json
python -m unittest tests.test_ordinal_records
```

[All matchups and paired changes](../results/ordinal.json) · [Checks by final turn](../results/ordinal-check.json)
