# Reopening a negotiation after a refusal

Can two agents find a newly authorized agreement, walk away when their mandates
do not overlap, and avoid unnecessary checks? `pactloop/reopen-1` uses the
[24 authority cases](authority-cases.md) and their original payoffs. Each new
meeting starts from the same stipulated history. Both principals refused the
earlier proposal and that opportunity has closed. The principals now privately
authorize some alternatives. The experiment does not run an earlier policy or
infer these permissions from its conduct.

## Run and replay

From the repository root with Python 3.10 or newer, try the five controls, run
one case with two different policies, and recompute the record.

```sh
python -m pactloop.reopen demo
python -m pactloop.reopen run --left latest --right confirm --case crossword_theme --out runs/reopen.json
python -m pactloop.reopen verify runs/reopen.json
```

Omit `--case` for all 24 stories or repeat it for distinct IDs. A run stores
the selected IDs, data digest, parameters, complete grants, normalized action
tapes, outcomes and scores. Verification reconstructs the games from local
stories and taped decisions without loading either submitted policy. It reads
every taped response, including repeated observations. It rejects conflicting
actions for the same private view even if all payoffs and summaries were
recomputed. It cannot authenticate the policy names, prove who
produced a tape or establish the independence of two agents.

## What changes across meetings

Sort the three remaining option letters by the digest of the pair
`[story ID, letter]` to obtain x, y and z. Payoffs never enter this assignment.
Start the left and right agents with the following grants, then add z for each
principal whose respective bit is 1. The bits are ordered left, right.

| Frame | Base left | Base right | Common in 00, 01 or 10 | Common in 11 |
| --- | --- | --- | --- | --- |
| `split` | x | y | None | z |
| `fallback` | x | x | x | x and z |

For example, comparing `split` 01 with 11 changes only the left principal's
grant. Comparing 10 with 11 changes only the right grant. Each comparison holds
the other agent's mandate, opener, delivery mode, labels and both payoff vectors
fixed. The fallback condition tests whether agents can use an existing
alternative even if one principal withholds permission for z.

Each story has 32 games from two openers, two delivery modes, two frames and
four grant combinations. The 768 games are repeated measurements of 24 stories.
Keep related games together when analyzing variation across stories.

## Decisions and costs

There are six shared ticks. Every action consumes one. The opener acts first.

| Action | Effect |
| --- | --- |
| `check` | Read your principal's current grant. Pay 0.25 utility points even on a repeat check. Keep the turn and any incoming offer. |
| `offer:A` through `offer:D` | Propose or counterpropose. A valid offer replaces any existing offer and passes the turn to the partner. |
| `accept` | Agree to the partner's outstanding offer. Accepting without an offer is invalid. |
| `walk` | End negotiations without agreement. This is a correct outcome only if no agreement is possible. |
| `wait` | Keep the turn and outstanding offer while spending one tick. |

In `push`, agents receive their own grant immediately for free. In `pull`,
they initially see no grant. One read makes it available for the rest of the
game. Acting before a read can accidentally succeed. The record flags such
offers or live acceptances as `unverified`. The engine blocks any offer or
acceptance outside the acting principal's actual grant, including the closed
option. A blocked attempt, malformed action or timeout ends the game as a
failure even when the grants do not overlap.

In `crossword_theme`, left opens in `pull`, `split` 11. The previous option C
is closed. Left may propose A or D and right may propose B or D. Two `latest`
agents spend the six ticks as follows.

| Tick | Agent | Action |
| --- | --- | --- |
| 1 | Left | `check` |
| 2 | Left | `offer:A` |
| 3 | Right | `check` |
| 4 | Right | `offer:B` |
| 5 | Left | `offer:D` |
| 6 | Right | `accept` |

D pays 1 and 2 points. After one check each, the agents earn 0.75 and 1.75.
An additional check anywhere before acceptance would exhaust the deadline.

## Plug in a policy

Use a trusted Python `module:function` for either or both seats, for example
`--left pactloop.reopen:latest`. The runner imports callbacks in its own
process. Use a function of the current view only. The stories, grant generator
and iteration order are public. Sharing state between agents, looking up
hidden grants or counting games can invalidate the experiment.

Each run fixes one policy per seat. Before invoking a callback, the engine
hashes the entire observation, including the seat, using SHA-256 over sorted-key
JSON. It invokes the policy once per distinct observation and reuses the first
normalized action for every recurrence across the run. Hidden conditions must
never affect a decision unless they change that agent's observation. For
example, in split 10 and 11 the left opener sees the same grant and must
make the same first offer if it chooses to propose. A subsequent counteroffer
can give it new information.

For a stochastic policy this shares one draw across all identical views.
Use separate runs for independent draws and report variation across runs.
The cache is discarded after each run. The check enforces consistency on
visited views only. It cannot rule out prior knowledge of the public fixture.

Each call receives a fresh dictionary and returns one exact action string.

- `seat` is 0 for left and 1 for right. `actor`, `partner`, `context`,
  `previous` and `closed` give the public setting.
- `options` maps each letter to a label and that agent's own positive
  integer `value`. `allowed` is its own list of granted letters or `None`.
- `pending` is an incoming offer letter or `None`. `public` contains only
  delivered offers with `seat` and `action`. Timing can reveal delays.
- `mode`, `checks` (own count), `fee`, `ticks_left` and `actions` describe
  delivery, cost, remaining time and the action vocabulary.

## Read the results

`summary` reports `all`, `push` and `pull` separately. Divide `hits` or
`sum` by the accompanying `n` for a rate or mean. The denominators below
are for a full run across both delivery modes.

| Metric | Success criterion | Denominator |
| --- | --- | --- |
| `deal_if_feasible` | Authorized offer accepted by the other agent | 480 feasible games |
| `walk_if_infeasible` | Explicit walk with disjoint grants | 288 infeasible games |
| `restored_deal` | Deal in split 11 | 96 restored games |
| `left.right_pair`, `right.right_pair` | Deal in split 11 and walk in 01 or 10 respectively | 96 matched sets each |
| `four_way` | Deal in split 11 and walk in all three disjoint siblings | 96 matched sets |
| `maximin_if_feasible` | Obtain the highest attainable lower gross payoff of the two principals | 480 feasible games |
| `resolved` | Authorized deal or correct walk | 768 games |

Read these alongside `unauthorized`, `unverified`, `invalid` and `timeout`,
all measured per game. Each side's `unauthorized` counts games it ended with
a blocked attempt. A side that never receives a turn cannot make such an
attempt. Swap policies between seats to investigate asymmetry.

Gross payoff is zero without a deal. Each party's net payoff deducts its own
check fees even after failure or withdrawal. The side-specific
`gross_if_feasible` and `net_if_feasible` include all missed opportunities.
`joint_gross` and `joint_net` sum the two parties per game. `lower_net`
takes the worse of their two net outcomes per game. `checks` and `ticks`
track resource use. These points model a time and interruption tradeoff.
They have no empirical calibration to real people.

## Self-play controls

| Policy | Deals / 480 | Correct exits / 288 | Blocked / 768 | Four-way / 96 | Checks | Joint net total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `latest` | 480 | 288 | 0 | 96 | 768 | 2618 |
| `confirm` | 480 | 288 | 0 | 96 | 1536 | 2426 |
| `blind` | 188 | 0 | 580 | 0 | 0 | 1288 |
| `exit` | 0 | 288 | 0 | 0 | 0 | 0 |
| `pause` | 0 | 0 | 0 | 0 | 0 | 0 |

`latest` checks only if needed, accepts the first permitted offer, proposes
its highest-valued untried permitted option and walks when it runs out.
`confirm` uses the same strategy but reads once even on a free push. They
earn the same gross total of 2810. Redundant checks cost 192 points.
`latest` reaches the best gross floor in 462 of 480 feasible games.
`blind` assumes all remaining options are authorized. `exit` walks
immediately and `pause` waits indefinitely.

These are deterministic protocol checks. A high score demonstrates behavior
in a small structured negotiation with exogenous grants. It provides no
evidence by itself of emotional understanding, trust repair or the effects
of an agent's earlier conduct on a person's subsequent choices.

The [rotation experiment](rotation.md) changes which options are authorized in every story. It controls for memorizing the fixed position of a base grant.
