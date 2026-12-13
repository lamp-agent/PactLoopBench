# What does an optimal deal reveal?

Two personal agents can match the [central selector](incentives.md) without reading each other's ratings. They can do so in at most **seven public actions**, counting the last acceptance or walk. The price is visible in the offers. In one case the same agreement leaves 124 possible rankings for an observer who knows only the outcome. After watching the proposals that number falls to 51 under recall and to one under seven.

[Download the bilingual replay](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/signals.html) · [Comparison record](../results/protocols.json) · [Improved compiler](../results/shorter.json)

## Five ways to negotiate

The [population](ordinal.md) is the same for every row. The agents know their own ordinal type, the public offers and the protocol. They may propose only a permitted option. The current proposal must be accepted explicitly. The first seat always opens and the menu is fixed. A designer can use the entire public table during compilation. At runtime the two callbacks receive only their own observation.

| Shared protocol | Pairs with a profitable omission | Opener / responder | Worst case | Mean actions | Pairs ending on action seven or later |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Recall](ordinal.md) | 4,032 | 2,796 / 1,236 | 8 | 3.385 | 316 |
| [Resolve](resolve.md) | 3,768 | 2,676 / 1,092 | 8 | 3.454 | 1,360 |
| [Seven](seven.md) | 3,768 | 1,884 / 1,884 | 7 | 4.695 | 5,897 |
| [Shorter](../examples/shorter.py), three passes | 3,768 | 1,884 / 1,884 | 7 | 4.330 | 1,219 |
| [Quieter](quieter.md) | 3,768 | 1,884 / 1,884 | 7 | 3.717 | 873 |

All five combinations choose a Pareto efficient outcome for every one of the 21,959 feasible pairs and walk on all 242 infeasible ones. The first two policies are local rules. The three compilers reproduce the exact seat-symmetric table at all 22,201 cells. Shorter reduces the total from 104,228 to 96,135 actions. Quieter optimizes disclosure and also reduces actions to 82,512. The minimum average duration is open.

Resolve requires no offline table at runtime. It starts like recall, then interprets particular repeated offers differently. Relative to recall, it eliminates the last profitable omission on 456 pairs and creates one on 192. All 420 changed deals improve the opener's rank and lower the responder's. Minimizing how many pairs admit an omission does not settle who benefits from the agreement.

## What a partner can infer

Assume independent uniform types, a known deterministic protocol and perfect observation of the offers. For a fixed observer and their own type, the possible partner types are just the ones producing the observed outcome or transcript. If the outcome alone leaves r candidates and the transcript leaves s, the extra information for that observer is log₂(r/s) bits. We average over all pairs, including exits. The [auditor](../pactloop/disclosure.py) checks the offers and every action against the acting type and the public prefix. Two identical local observations must produce the same decision.

| Protocol | Extra bits learned by opener | Extra bits learned by responder | Unique partner type from full transcript, opener / responder |
| --- | ---: | ---: | ---: |
| Recall | 1.192 | 1.986 | 298 / 520 |
| Resolve | 1.317 | 1.949 | 472 / 544 |
| Seven | 2.369 | 3.311 | 765 / 3,065 |
| Shorter | 2.215 | 3.047 | 542 / 2,398 |
| Quieter | 1.618 | 2.267 | 468 / 1,399 |

Counts in the last column are out of 22,201 for each observer. Knowing the outcome alone identifies the peer in 104 cases per observer for each of these rules. The estimates concern **ordinal preferences**. They make no statement about real people's identities. Time between proposals and other side channels are outside the model.

For this public table, the [original bound](../results/privacy-bound.json) of 2.013 bits improved to 2.8718 bits using [a rectangle pricing certificate](privacy-dual.md). [Row and column slices](privacy-slices.md) now prove **at least 3.103254 bits**. [Quieter](../results/quieter.json) achieves 3.88477 bits, leaving a gap of about 0.782 bits. The optimum remains unknown. A different selector can have a different bound.

For a fixed unknown peer, repeated play poses a different question. The [multi-session analysis](repeated-privacy.md) compares the minimum worst-case number of encounters needed to distinguish all synthetic types with and without the public offers.

## Why the information bound holds

A fixed public prefix leaves a rectangle of possible opener and responder types. At the next turn only the acting side can restrict its own set. A completed transcript therefore describes a rectangle with one outcome. At a cell with r matching outcomes along its row and c along its column, the sum of the two extra disclosures is log₂(rc/a), where a is the transcript rectangle's area.

The [checker](../pactloop/privacy_bound.py) enumerates 16,561 nonempty maximal rectangles across all five outcomes, including exit. Taking the largest available area for each cell gives an initial 1.206-bit lower bound. A stronger calculation assigns each cell a positive weight w. It checks using integer arithmetic that every maximal rectangle has total weight at most one. Every transcript rectangle then satisfies the same constraint. The arithmetic–geometric mean inequality gives mean(log₂ w) ≤ −log₂ a within each transcript rectangle. Averaging log₂(rcw) across all cells gives the 2.013-bit lower bound. Weights use a common denominator of 2⁴⁸ and logarithms are bounded from below.

## Why five actions cannot suffice

This uses the [communication complexity rank method](https://www.cs.columbia.edu/~toni/Courses/CC2022/Lectures/lecture2.pdf). Fix an agreement label, say C. Mark cells that end in C with a one and all other cells with zero. Any partition of those ones into rectangles gives a sum of binary rank-one matrices. Their number is at least the matrix rank over the two-element field.

With at most five actions, acceptance on turn two contributes at most one rectangle for C. Acceptance on turn three contributes at most four, one for each first offer followed by C. For each of the 64 possible three-offer prefixes, the last two actions together contribute at most one further rectangle.

If the third proposal differs from C, only an offer of C followed by acceptance can lead to C. If it equals C, the responder can accept or propose C again. In the latter case both sides demonstrably permit C. The opener must then accept on the last turn because a feasible pair cannot walk or time out. The two subsets have the same row set and merge into one rectangle.

This gives at most **1 + 4 + 64 = 69** rectangles per label. [Binary elimination](../results/rounds.json) gives ranks 70, 76, 84 and 81 for A, B, C and D. Any one of them rules out five actions. The tests independently invert the reported minors using column operations.

Thus the unrestricted local protocol for this table needs **at least six and at most seven** actions in the worst case. Under the additional rule of opening with a unique favorite whenever making a first offer, [three small counterexamples](top-first.md) rule out six. All three compiled protocols obey that convention. Seven is tight for that class. The bounds do not apply to arbitrary messages, all selectors attaining 3,768, or users who can talk outside the protocol.

The [extended certificate](six-deviations.md) quantifies how often this issue arises. Under the favorite-first rule at least 56 pairs must take more than six actions. Any deterministic protocol that finishes every pair in six must depart from the rule on at least 1,472 pairs. The existence of such a protocol is open.

## Does an upgrade work with an older partner?

| Opener | Responder | Avoidable exits / 21,959 feasible | Dominated agreements |
| --- | --- | ---: | ---: |
| Resolve | Recall | 198 | 0 |
| Recall | Resolve | 90 | 0 |
| Seven | Recall | 591 | 748 |
| Recall | Seven | 674 | 887 |
| Shorter | Recall | 352 | 649 |
| Recall | Shorter | 314 | 423 |
| Quieter | Recall | 1,170 | 130 |
| Recall | Quieter | 1,848 | 92 |

The agents stay within their permissions, but a proposal may be interpreted differently. An unexpected history can trigger a walk. Sharing a protocol is a substantive requirement for the self-play guarantee. These comparisons fix the older partner to recall. They are not estimates against unknown agents.

## Verification

Run from a checkout. All of these commands use only the Python standard library. The three-pass search and exhaustive replays can take a few minutes.

```sh
python -m examples.protocols results/optimal results/protocols.json --verify
python -m examples.check_shorter results/optimal results/shorter.json
python -m examples.quieter results/optimal results/quieter.json
python -m pactloop.privacy_dual results/optimal results/privacy-dual.json
python -m pactloop.rounds results/optimal/choices.json
python -m pactloop.top_first results/optimal/choices.json
python -m pactloop.privacy_bound results/optimal --check-seven --verify results/privacy-bound.json
python -m examples.build_signals --check
```
