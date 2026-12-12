# When your agent has never met mine

[Bilingual offline explorer](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/strangers.html) · [Game counts and fingerprints](strangers.json) · [Rank changes](guarantees.json) · [Universal limit](../docs/universal.md)

**A better negotiation score can hide a loss for the person represented.**
On three previously unseen partner rules, a response optimized on four
development partners reached 1,422 more efficient agreements than Recall.
It also lost 60 deals and gave its own principal a worse result in 12,692
games. The rewards are ranks within each owner's mandate. No real people
were involved.

## A visit that never gets booked

Suppose I prefer D to B or C, with A last. You can take only A. With the
[aspiration](../examples/guests.py) partner the two paths below start with
me offering D and you countering with A.

| Our policy | Public actions in order | Outcome |
| --- | --- | --- |
| Recall | D A B A C A accept | A |
| Transfer | D A D A B A C walk | Missed deal |

You have already offered the only workable option three times. I spend
the penultimate turn testing C. There is no time left to return to A. The
same pattern of failed agreements affected 20 feasible pairs as opener
against each of the three guests. There were no failures to agree as the
responder. The [per-partner record](guarantees.json) stores one example
for every slice with a lost deal.

## Test design

The [public commitment](https://github.com/lamp-agent/PactLoopBench/commit/da614b69bb8c054b4b61301bc03dbbc5b9a5c34b)
contains the [primary prediction](../docs/strangers-plan.md), candidate
code, analysis and SHA-256 of the withheld file. The guest author saw the
game interface and was asked to write three legal, deterministic negotiators.
The source was set aside until the prediction was published. This was
internal procedural separation. One AI contributor wrote all three, and
they share an opening and a deadline rule. They are now public and do not
stand in for three products, organizations or independent samples.

The only shared interface is an ordered four-option menu, public offers,
acceptance, walking away and an eight-action limit. Each player sees only
its own mandate and the transcript. For each partner we evaluate both roles
over all 149 × 149 ordinal types. A deal is Pareto efficient if no other
mutually permitted option improves at least one person's rank while
preserving the other's. All counts below have 131,754 feasible games in
the guest pool. An additional 1,452 impossible games enter only the
transcript and action totals.

## Held-out result

| New partner | Role of tested agent | Recall | Transfer | Net gain |
| --- | --- | ---: | ---: | ---: |
| Aspiration | Opener | 21,437 | 21,843 | 406 |
| | Responder | 21,743 | 21,911 | 168 |
| Early settlement | Opener | 20,504 | 20,800 | 296 |
| | Responder | 21,391 | 21,766 | 375 |
| Balanced concessions | Opener | 20,880 | 20,959 | 79 |
| | Responder | 21,751 | 21,849 | 98 |

The single descriptive prediction held in aggregate and all six slices.
There were **2,522 gains and 1,100 losses** of efficient agreements.
The net gain is 1.08 percentage points. The same ordinal pairs are reused
for every partner. Treating 131,754 decisions as independent samples from
a population of partners would greatly overstate the evidence.

| Policy | Efficient | Dominated | Missed deals | Own top | Peer top |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recall | 127,706 | 4,048 | 0 | 110,812 | 92,872 |
| Resolve | 127,256 | 4,444 | 54 | 111,466 | 91,732 |
| Bargain | 124,330 | 6,186 | 1,238 | 109,734 | 89,372 |
| First allowed | 119,933 | 10,583 | 1,238 | 81,805 | 118,920 |
| [Bridge](../docs/bridge.md) | 128,410 | 3,344 | 0 | 102,953 | 103,114 |
| Transfer | 129,128 | 2,566 | 60 | 102,152 | 104,883 |
| Refit on guests | 129,507 | 2,247 | 0 | 127,301 | 81,683 |
| Identified guests | 129,537 | 2,217 | 0 | 129,139 | 80,389 |

Own top and peer top refer to each party's best mutually permitted option.
They can overlap. A changed deal can move a person between two lower ranks
without affecting either top count.

## What is the strongest possible response to this pool?

For each role and own type, start with one world for each possible partner
policy and ranking. At a partner turn partition the remaining worlds by
their next action. Sum the optimal future vectors over the observed
branches. At our turn evaluate every legal choice on the same worlds, then
keep one lexicographically best vector. A final offer can only time out,
which scores the same as walking. The objective prioritizes efficient
deals, deals, own top outcomes, peer top outcomes and finally fewer actions.

Backward induction proves optimality. Every local policy must choose the
same action in worlds with identical observations. Different observed
branches can use separate future decisions. The [solver](../pactloop/response.py)
retains only the reachable local decisions. The [independent checker](../docs/check-response.md)
reconstructs the optimization and validates nine policies using a different
state representation, objective encoding and search order.

| Pool | Feasible | Recall | Refit, unknown partner | Known partner rule | Value of identity |
| --- | ---: | ---: | ---: | ---: | ---: |
| Four development rules | 175,672 | 170,199 | 172,130 | 172,349 | 219 |
| Three guest rules | 131,754 | 127,706 | 129,507 | 129,537 | 30 |

**Transfer** takes the response fitted on the four development policies
unchanged to the guests. For a previously unseen prefix it uses Recall.
The guest refit knows the whole guest pool at training time. Knowing the
particular rule at runtime allows a further 30 efficient agreements, still
without access to private rankings. These are retrospective ceilings for the
specified equally weighted pools. A single guest or a different population
can have a different optimum. The frozen transfer policy finishes **379**
efficient deals below the anonymous guest ceiling.

## An exploratory repair after seeing the guest results

We reran the development optimization under three increasingly strict
promises. For each possible outcome and public prefix, a bit mask identifies
worlds where that outcome would break the promise relative to Recall. One
violation eliminates a branch by costing more than the maximum number of
efficient deals achievable at that root. Recall is always a feasible policy.
The [algorithm](../examples/guarantees.py) fits only on the development
rules. The choice to investigate these constraints was informed by the guest
results. They need a new reserved pool before making a transfer claim.

| Promise in every development game | Development efficient | Guest efficient | Lost guest deals | Owner worse | Peer worse | Either worse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None, original transfer | 172,130 | 129,128 | 60 | 12,692 | 1,947 | 14,573 |
| Preserve all deals | 172,056 | 128,922 | 0 | 12,318 | 1,514 | 13,832 |
| Preserve owner's rank | 170,795 | 128,206 | 0 | 42 | 898 | 940 |
| Preserve both ranks | 170,666 | 128,022 | 0 | 36 | 425 | 461 |

Preserving both ranks gave the development pool 467 extra efficient deals
and no losses of rank. On the guests it gained 370 efficient deals and lost
54, a net gain of 316. The 461 rank regressions show that a development
promise can fail even when every feasible game still ends in agreement.
[The first differing action](../docs/universal.md) explains why a universal
guarantee would rule out even this net gain on these guests.

## Verification

Run from a checkout. The full engine option checks all 2,308,904 games
including the two reference solvers, both seats and the impossible games.

```sh
python -m examples.strangers results/strangers.json --verify --full-engine
python -m examples.check_response results/strangers.json
python -m examples.guarantees results/guarantees.json --verify
python -m examples.check_promises results/universal.json --verify
python -m examples.build_strangers --check
```

The frozen scorer sets seat zero as opener and swaps the players. After
the study, the public policy adapter was corrected to select its opening
role from the history length when an external caller starts with seat one.
For the scored games these keys always coincide. A complete engine replay
after this change produced exactly the same results and transcript hashes.
