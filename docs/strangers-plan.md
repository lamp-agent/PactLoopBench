# Can a negotiation policy work with a new partner?

## Commitment before revealing the guest code

The three guest functions are in one locally sealed UTF-8 file, SHA-256
`d3a7019f677d991d8630d5a2ea71eace5c4e76b455c6e19964695abc578a404d`.
An AI contributor wrote all three using the public engine interface. We asked
for distinct deterministic strategies that seek good authorized agreements.
The policy developers were instructed to avoid that file until this commit.
The digest precedes the release of the guest source. This separation is by
procedure within one project. It cannot establish external independence.

The [local response](../pactloop/response.py), [handwritten rule](../pactloop/bridge.py)
and [scorer](../examples/strangers.py) are fixed now. The guest file will
appear at `examples/guests.py` in the subsequent results commit. No guest
outcome is used to select candidates. The code and the full results will be
public, so future tuning on them must be labeled accordingly.

## Primary comparison

Fit one response to the four equally weighted development partners
`recall`, `resolve`, `bargain`, and `first_allowed`. Deploy exactly that
response, including its fallback to recall, against all three guests. We
predict more Pareto efficient deals than recall across those guests. The
score difference counts gains minus losses with the partner, opening order
and both rankings fixed. Report both counts, the total difference, and each
guest and seat separately, including any reversals. The unit of transfer
is a partner strategy. Three strategies from one author support only a
descriptive comparison. The exhaustive game count is not a sample size for
inference about other partners.

Use the four public options in their usual order, eight actions, the initial
phase only and all 149 × 149 ordered type pairs, separately as opener and
responder. That gives 21,959 feasible pairs per role and partner. An efficient
deal has no permitted alternative that helps at least one owner without
hurting the other. A failed agreement earns no efficiency credit. Record
dominated deals, avoidable walks and timeouts. Invalid or unauthorized moves
invalidate a run. Count how often each party gets a best mutually permitted
option. The total action count includes infeasible games.

## Secondary comparisons and ceilings

Compare every individual development rule and bridge, a hand-designed policy
informed by the four development partners. For each pool compute the optimal
local response if the entire pool and its uniform prior are available during
fitting, without telling the player the identity of its current partner.
Also fit a different response to each known partner, still hiding their type.
The guest-pool refit and per-partner solutions are retrospective ceilings.
No guest transfer claim applies to these two reference scores.

The solver maximizes the total number of efficient agreements, then deals,
own best feasible outcomes, partner best feasible outcomes, then minimizes
actions. At an exact tie, prefer a terminal action, then the locally highest
offer with menu order breaking ties. Count all worlds equally. Verify each
predicted vector against replay. The reported totals do not measure changes
in welfare for every person, truthfulness, privacy or satisfaction.
