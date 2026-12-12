# What the v0.1 pilot can distinguish

A policy that always selects menu position C matches the recorded team's
completion count in both seat placements. It reproduces **254 of 256 revised
negotiations** exactly. The pilot therefore gives little evidence that the
recorded policy adapted to these messages. This comparison cannot establish
why the model chose C. The original menus confound letter, position and action.

## Reproduce offline

Run the following Python from the repository root. Only the standard library
and the checked-out files are required.

```python
import json
from pathlib import Path
from pactloop.diagnostics import audit, profile

left, right = [
    json.loads(Path(f"results/qwen-{side}.json").read_text(encoding="utf-8"))
    for side in ("left", "right")
]
report = audit(left, right)
print(json.dumps(report, indent=2, allow_nan=False))
print(profile(left)["by_seat"]["left"])
```

The [implementation](../pactloop/diagnostics.py) reconstructs both traces from
their recorded decisions with `verify`. It checks the full ordered pilot, seat
assignments and canonical JSON digests of the published
[left](../results/qwen-left.json) and [right](../results/qwen-right.json)
records. Swapped, modified and partial inputs fail the paired audit. Replay
does not import the named agents or call a model. It verifies consistency with
the simulator and published files. It cannot authenticate a model invocation.
Use `profile(record)` for individual compatible traces, including subsets.

## Matched replacement

For each placement we replace Qwen with `always_c`, keep the scripted
`listener` partner and replay the same stories, openers and branch conditions
from scratch. The control offers option `c` and replies
`calm/later/acknowledge` without reading the message, utilities or history.
The partner can react differently as histories diverge.

| Qwen seat | Complete, recorded | Complete, always C | Revised resolved, both policies | Identical revised records |
| --- | ---: | ---: | ---: | ---: |
| Left | 45/128 | 45/128 | 80/128 | 126/128 |
| Right | 45/128 | 45/128 | 96/128 | 128/128 |

`identical_revised` compares each full `revised` object, including both
participants' turns, termination reason, choice and payoffs. The initial
history and reply are outside that comparison. Completion retains the v0.1
definition of both negotiations resolved and all three reply fields matched.

## Who did what

In each placement, Qwen gave the same reply 64 times, matching both timing and
style on 16/64 branches. Team completion was **5/64 when Qwen replied** and
**40/64 when the listener replied**. The opener is also the responder, so this
split describes roles and cannot isolate a causal effect of responding.

| Qwen seat | Qwen revised actions | Qwen payoff sum / feasible rounds | Qwen earned less than partner / deals |
| --- | --- | ---: | ---: |
| Left | 204 offers of c, 2 of d | 210/96 | 48/80 |
| Right | 264 offers of c | 224/96 | 32/80 |

Each `by_seat` histogram counts actions, including repeated offers. Missing
keys have zero occurrences. `ended_by_seat` counts terminal actions, excluding
timeouts. `walk_when_impossible_by_seat` counts that seat's correct exits over
all impossible rounds. With Qwen on the right, the listener walked 32 times
in revised negotiations. Only 16 were correct exits, accounting for every
successful walk in that placement. Qwen never accepted or walked.

Divide `payoff_sum_feasible` by `n_feasible` for mean utility including zero
for unsuccessful feasible rounds. `strictly_lower_payoff` counts only signed
deals and keeps equal splits in its denominator. A zero denominator means
unavailable. These allocation summaries depend on the authored utility
scales and seat assignments. Report them alongside the fraction of feasible
rounds attaining the largest possible minimum payoff.

## Public cue stress test

`posthoc_keywords` uses the built-in bargaining heuristic and three regular
expressions over the message to infer tone, timing and style. We selected the
patterns after inspecting the public cues. In self-play this control completes
**128/128** branches and achieves the maximin outcome on only **72/96**
feasible revised rounds. This documents how easily a fitted rule can saturate
completion. It provides no estimate for unseen language or unfamiliar partners.
The matched replacement uses the original listener, which knows the public
phrase bank. Keyword self-play is a separate comparison.

## Story-level sensitivity

`paired_stories` groups both placements, both openers and every related branch
under the same story. Initial rounds count once per placement and opener.
`focal_both_requests` restricts timing and style matches to replies by Qwen
or its replacement. Each row gives recorded successes, control successes and
their shared denominator. The rate difference is recorded minus control.

For each metric, omit stories with no eligible observations and require equal
denominators across retained stories. With *m* eligible stories, draw *m*
story IDs with replacement, keeping the paired results together. The code
computes the exact distribution of the summed success differences by integer
convolution and divides by the total denominator. The reported endpoints
are the smallest differences whose cumulative probability reaches 2.5% and
97.5%. There is no sampling seed or Monte Carlo error.

Initial resolution improves by 1/32, or 3.125 percentage points, with one
story higher and seven tied. Bootstrap endpoints are 0 and 9.375 percentage
points. All other reported contrasts tie in every eligible story. Revised
maximin has six eligible stories, the other metrics eight. These percentiles
describe sensitivity to reweighting this small authored pilot. A zero-width
range reflects identical observed story differences. It cannot establish
policy equivalence or quantify uncertainty on a wider population.
