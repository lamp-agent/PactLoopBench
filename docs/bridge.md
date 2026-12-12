# Bridge across negotiation protocols

`pactloop.bridge.bridge(view)` is a deterministic, hand-written policy for an
unknown partner. It uses the current owner's permitted options and rankings,
the public menu order, the current phase's offers and the eight-action limit.
It never calls a peer model, reads its code or uses its identity. It has no
trained parameters, outcome table or memory across negotiations.

## How it decides

* Offer the highest-ranked untried permitted option, breaking ties by menu
  order. Accept a permitted return of an option already proposed.
* Keep the most preferred permitted incoming proposal, breaking ties in
  favor of the earliest. Returning to it requires a new offer if it has
  ceased to be pending.
* Estimate whether an untried option that is better for this owner could tie
  that incoming proposal for the peer. Assume the peer introduces options in
  descending preference order, with ties following menu order. For a tie to
  survive, each distinct new proposal since the remembered one must fall in
  that same tie group. Ignore repeated proposals. If no such improvement
  remains plausible, select the remembered proposal.
* If the first counteroffer is incompatible, restate the first offer once
  before conceding, unless the peer has already repeated an option. This
  lets a peer reconsider an option after seeing its own counter declined.
  If both fresh and compatible proposals run out, cycle through permitted
  options by least recent proposal.
* With two actions left, prioritize a known compatible option. On the final
  action, accept a permitted pending proposal or walk. The current mandate
  overrides every inference.

For example, under the public order `a b c d`, a peer that introduces `b`
then `c` may still value `d` as highly as `b`. If the peer introduces `c`
then `b`, the assumed ordering implies that `b` ranks below `c`, so a later
`d` could no longer tie `c`. This reasoning can fail against a peer using
different tie-breaking, strategic signaling or unsorted offers.

## Development checks

Run `python -m unittest tests.test_bridge -v` from the repository root.
The four partners below were available when comparing hand-written design
variants. These figures are development results. Testing generalization
requires separate partners that played no role in choosing the rules.

Each position covers 22,201 ordered profile pairs, including 21,959 with a
common option and 242 requiring exit. The table counts Pareto-efficient
agreements and avoidable walks on the feasible pairs. Each position ended
without timeouts, invalid moves or unauthorized actions.

| Partner | Bridge opens, efficient | Bridge opens, missed | Bridge replies, efficient | Bridge replies, missed |
| --- | ---: | ---: | ---: | ---: |
| recall | 21,959 | 0 | 21,959 | 0 |
| first_allowed | 19,733 | 123 | 20,987 | 268 |
| bargain | 21,580 | 123 | 21,638 | 268 |
| resolve | 21,959 | 0 | 21,959 | 0 |

Across these eight placements, 171,774 of 175,672 feasible games reached
efficient agreements. The rest include 3,116 dominated agreements and 782
avoidable walks. Self-play separately reaches 21,959 efficient agreements
and 242 necessary exits.

An immediate acceptance can hide a Pareto improvement. For ranks `1100`
against `1200` in menu order, Bridge opens with `a`. A peer accepting the
first permitted option closes immediately even though `b` is better for
that peer and equally good for Bridge. Exploring a possible tie has its own
cost. With `0122` against `0100`, Bridge offers `c`, receives `b`, and tries
`d`. The same peer then walks despite the shared option `b`. The tests preserve
both failures as well as recovery cases.
