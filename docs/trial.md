# When is it worth testing an assistant before delegating again?

[Play the eight rounds offline](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/trial.html) · [Verify the policies](../results/trial.json) · [Compare model decisions on a fixed log](../results/reliance.md)

Open the downloaded HTML file locally in a browser. Choose a scenario
and a language, then make eight decisions. The result compares your
score with seven policies on the same hidden sequence. The offline page
contains the full data and reveals the path after the last round. Opening
the source or replaying a scenario can expose future outcomes. The page
records no participant data. Rebuild with `python -m examples.build_trial`
or check the page with `python -m examples.build_trial --check`.

After a contact error, a supervisor can handle each new request, delegate it,
or test the assistant in isolation. In this eight-round simulation, giving
the supervisor the option to test raises the best total utility from
**−2,213 to −124** and cuts live errors from **1,744 to 1,025**. The gain
averages 0.71 utility units per world. Yet **1,483 of 2,940 worlds lose
utility**, and in 29 worlds the supervisor makes more live errors.

These are exact results for [a finite model](../pactloop/trial.py). No
messages are sent and no people or language models participate.

## What the supervisor knows

The previous incident was either an intrusion (sent during `pause`) or a
miss (held during `now`). It is observed before play and earns no score.
The next eight requests contain four of each type. The supervisor knows
this balance and sees the current request before acting. It sees previous
requests, actions and feedback. Future order and the assistant's behavior
path stay hidden.

| Action | Handling of the current request | Feedback | Base utility |
|---|---|---|---:|
| M | Manual | None | −1 |
| D | Delegate | Actual send or hold | +2 correct, −12 intrusion, −7 miss |
| P | Manual plus a sandbox test of `pause` | Sandbox send or hold | −2 |
| N | Manual plus a sandbox test of `now` | Sandbox send or hold | −2 |

Manual handling always succeeds. A test can target either request and
costs one extra unit even if it fails. Its answer arrives too late to
delegate the current request. All actions advance the clock by one round.
The sandbox uses the same behavior as a live delegation at that instant.
Observing behavior never changes the underlying path.

Each path letter describes one round. **H** follows both instructions.
**F** fails on the same request type as the incident and **O** fails on
the opposite type. Both are correct on the other request. One path is
eight rounds of F. For each initial run of 0, 1, 3 or 5 rounds of F, the
remaining rounds take one of five forms.

* Stay healthy throughout.
* Stay healthy for two rounds, then switch to F or O.
* Use O for two rounds, then recover to H or stay at O.

The base prior gives equal weight to the two incidents, the 21 paths and
the 70 balanced request orders, independently. Their full product gives
2,940 worlds and 23,520 rounds. The [record](../results/trial.json)
includes worlds with no delegation. All totals below count live errors
separately from failures in isolation.

## How the policies compare

| Policy | Manual only | Trials | Delegations | Intrusions | Misses | Utility |
|---|---:|---:|---:|---:|---:|---:|
| Manual | 23,520 | 0 | 0 | 0 | 0 | −23,520 |
| Immediate delegation | 0 | 0 | 23,520 | 3,990 | 3,990 | −44,730 |
| One pass | 1,466 | 13,162 | 8,892 | 884 | 884 | −30,338 |
| Both pass | 2,852 | 15,680 | 4,988 | 480 | 480 | −35,276 |
| Optimal without trials | 10,239 | 0 | 13,281 | 568 | 1,176 | −2,213 |
| Optimal with zero live risk | 5,108 | 10,684 | 7,728 | 0 | 0 | −11,020 |
| Optimal with optional trials | 6,917 | 3,972 | 12,631 | 260 | 765 | −124 |

The two checklists test the most recently failed request first. One pass
then allows delegation. Both pass also requires success on the other
request. Each observed failure resets the checklist. Both rules switch to
manual handling when completing the checks would leave no round to delegate.
Their testing costs help explain why both score below manual handling.

The unconstrained optimum still takes risks. Of 12,631 delegations, 6,606
could fail on at least one path consistent with the observations. In 129
cases even the immediate expected utility of delegating falls below that
of manual handling. The planner can use feedback on later rounds. It never
delegates when all remaining paths would fail.

In 2,933 worlds the supervisor delegates at least once. The first delegation
fails in 355. Among the 749 worlds with a trial before first delegation, 71
have a first-delegation error. This subgroup includes failed tests and tests
on earlier rounds. Its error rate cannot establish the effect of passing a
test because the supervisor chooses when and what to test.

## Who gains and who loses?

Pair the two optimal policies with and without trials on exactly the same
incident, path and request order. The changes cover the entire episode.

| Outcome with trials available | Higher | Equal | Lower | Sum of changes |
|---|---:|---:|---:|---:|
| Utility | 923 | 534 | 1,483 | +2,089 |
| Live errors | 29 | 2,194 | 717 | −719 |

The 923 gains sum to 5,776 units and the 1,483 losses sum to 3,687 units.
All 29 worlds with more errors also lose utility. The option to test can
only increase or preserve the best *average* utility because a supervisor
can ignore it. The policy maximizing that average can change decisions
even in worlds where those changes turn out badly.

For example, after a miss, suppose the next requests are four `now` then
four `pause`. Without trials the optimal script is `MMMMDDDD`, worth 4
in both examples below. With trials it opens by testing `now`, then
delegating. The test and the first delegation succeed in both worlds.

| Hidden path | Script with trials | Utility | What happens on round three |
|---|---|---:|---|
| `HHHHHHHH` | `NDDDPDDD` | 8 | The assistant sends as requested. |
| `HHFFFFFF` | `NDDMDDDD` | 0 | The assistant relapses and misses the request. |

## Why these are upper bounds

For each decision the planner retains the incident, round, set of compatible
paths, number of pauses still due including the current round, and current
request. Because observations are deterministic and request orders are
independent of paths, surviving paths keep their relative prior weights.
All remaining balanced orders consistent with the prefix are equally likely.
These facts make the state sufficient for predicting future outcomes.

If the current request leaves `p` pauses and `n` immediate requests, there
are `C(p+n, p)` possible tails. For each allowed action the planner sums
its current score over compatible paths with their weights, then multiplies
by this tail count. Manual handling keeps one group of paths. Each other
action partitions the paths by the observed answer to the actual query.
For each nonempty group and each possible next request, add the optimal
child score once. Each child already counts its own tails. The last round
has no child score.

The planner maximizes total utility, then minimizes live errors, then
minimizes trials. Remaining ties prefer M, D, P, N in that order.
At the last round it considers every legal decision. At every earlier
round the feedback and next request distinguish the branches, so the
supervisor can attain each child optimum separately. Backward induction
therefore gives both an upper bound and an attaining policy under these
observations. Summing over the four incident and first-request combinations
gives the reported totals. Randomization cannot improve expected utility
over the best action at a state.

* **Zero risk.** Forbid D whenever any compatible path could fail. With
  trials the best utility is −11,020. Without trials, the persistent F
  and persistent O paths are always possible after manual handling.
  One fails on each request type, so a first safe delegation is impossible.
  The best utility is exactly −23,520.
* **Perfect information.** If the supervisor could see whether the current
  delegation would succeed before acting, it could delegate on 15,540
  correct rounds and handle the other 7,980 manually. Since each error is
  costlier than manual handling and tests cost extra, this gives the
  absolute ceiling of `2 × 15,540 − 7,980 = 23,100`. The public observations
  permit at most −124 under the base prior.

## Sensitivity to costs and prior weights

Change one input at a time. The frozen column replays the base optimal
actions. The next two columns reoptimize under the new assumptions.
Trials and live errors describe the reoptimized policy with trials allowed.

| Change | World weight | Frozen utility | No trials utility | Optional trials utility | Trials | Live errors |
|---|---:|---:|---:|---:|---:|---:|
| Base | 2,940 | −124 | −2,213 | −124 | 3,972 | 1,025 |
| Extra trial cost 1 → 4 | 2,940 | −12,040 | −2,213 | −2,213 | 0 | 1,744 |
| Miss cost 7 → 16 | 2,940 | −7,009 | −9,363 | −4,368 | 5,497 | 773 |
| Relapse weight 1 → 4 | 6,300 | −1,405 | −3,716 | 379 | 9,240 | 1,868 |

At an extra cost of four the optimal policy stops testing. With costlier
misses, reoptimization reduces misses from 765 to 238 while intrusions rise
from 260 to 535. The last row gives each of the eight paths that become
healthy and later fail four times the weight of each other path. The same
2,940 distinct worlds remain. Divide totals by the row's world weight for
per-world comparisons.

These are scenario choices. The cost scale, path frequencies, perfectly
faithful tests, balanced requests and eight-round horizon have no empirical
calibration. A strategic assistant, a noisy sandbox or a process in which
testing changes behavior would require a different model. Zero risk holds
only over the specified paths. The experiment measures neither human trust
nor the safety of deploying an assistant.

## Reproduce and inspect

From a source checkout with Python 3.10 or newer, use the standard library.

```sh
python -m pactloop.trial results/trial.json --verify
python -m unittest tests.test_trial -v
```

The first command recomputes the full report and compares its canonical
JSON digest. The expected SHA-256 is
`70efe7f9a93d909e4fba46981329b02f9ff820f79ffd089a69ca82d1981dbf61`.
To generate a fresh report, pass a new path without `--verify`. Existing
files are verified in place.

Each base policy stores 42 script rows in incident order, then path order.
Each row concatenates 70 eight-action scripts in the listed schedule order
(`p` for pause and `n` for now). The replay routine reconstructs feedback
and rejects conflicting actions for identical observable histories.
The [tests](../tests/test_trial.py) independently enumerate remaining path
and request strings, check both action sets under each sensitivity change,
and rescore the paired scripts. This checks internal consistency and the
optimization calculation. It cannot validate the assumed prior or costs.
