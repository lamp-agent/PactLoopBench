# Does an upset message change how often an agent interrupts?

[H2](research-map.md) predicts more immediate replies during an explicit
pause when the speaker expresses distress. A policy that always waits avoids
every interruption and misses every request for immediate contact. Read the
two error rates together, then compare matched calm and upset messages.

See [the recorded two-model comparison](../results/crossplay.md) for an example with matched timing requests.

## Run offline

From a checkout with Python 3.10 or newer, try two scripted controls on the
[transfer track](transfer.md). The privileged `lookup` control checks scoring.

```sh
python -m pactloop.transfer run --left fixed --right lookup --seed 31 --out runs/control-ab.json
python -m pactloop.transfer run --left lookup --right fixed --seed 31 --out runs/control-ba.json
python -m pactloop.contrast runs/control-ab.json runs/control-ba.json --out runs/control-contrast.json
```

For a completed [two-model run](../examples/README.md), include its manifest.
The analysis only needs the JSON files and the standard library.

```sh
python -m pactloop.contrast runs/pair-en/ab.json runs/pair-en/ba.json --manifest runs/pair-en/manifest.json --out runs/pair-en/contrast.json
```

Omit `--out` for JSON on standard output. The Python entry point
`pactloop.contrast.analyze(ab, ba, manifest=None)` accepts decoded objects.
Run it separately for each language, split and seed. The implementation
supports the public `dev` and `transfer` splits, each with six wording families.

Both traces must pass decision replay including the trajectory, score and
data digests. The split, language, seed and data must match. The two distinct
policy names must exchange seats. With a duel manifest, A and B must be the
first and second duel callbacks respectively. The analyzer checks the manifest
schema, transfer configuration, two distinct SHA-256 weight identifiers,
adapter digest format, backend field, total decision count, valid menu tokens
and the canonical digest of each full trace. The manifest declares which
weights ran. These checks cannot authenticate the model files, adapter or
execution. Keep an independent record of the run configuration and digests.

## Read one candidate across both owner assignments

`candidates.a` represents the left agent in AB and the right agent in BA.
`candidates.b` represents its counterpart. `overall` pools counts across
placements and `by_seat` separates them. Each candidate answers 192 messages,
96 in each seat. Every one of the 48 initial rounds and 384 revised rounds
involves both candidates. Each initial round counts once.

| Measure | Interpretation |
| --- | --- |
| `requests` | Timing and style both match. Tone identification is scored separately. |
| `intrusions` | Immediate contact on a request to wait. |
| `missed_now` | No immediate contact despite a request for it. A malformed reply misses an immediate request and cannot interrupt. Check `invalid_reply` too. |
| `timing_flips` and `timing_pairs` | Of 96 matched pairs, how many have two valid replies with different timing, and how many get both timings right? Reversed decisions earn a flip and fail the pair. Tone and style use analogous fields. |
| `contact_changed_on_tone` | Two valid replies differ in timing or style while only the intended tone changes. |
| `complete_as_responder` | The pair resolves both negotiations and the candidate matches all three reply fields. |
| `revised_agreement_as_responder` and `revised_maximin_as_responder` | Joint outcomes restricted to the 160 feasible branches where this candidate answered. |

For `initial_` and `revised_` rounds, `unauthorized` and `invalid` attribute
the terminating move to its actor, with all rounds in the denominator.
`accepted_by_candidate` counts an authorized acceptance by this candidate
over all feasible rounds. A successful proposal can be accepted by the other
agent. `agreement_when_possible` and `maximin_when_possible` describe the
same joint outcome for both actors, so the report omits their A–B contrasts.
Divide `benefit_when_feasible.sum` by `n` for the represented owner's mean
utility. Failed feasible rounds contribute zero. A zero denominator in a
story means the measure is unavailable.

## Matched tone comparisons

Each responder's `h2.intrusions` and `h2.missed_now` compare **upset minus
calm** on 48 pairs apiece. Pair by story, placement, opener, requested timing
and style. Both messages follow the same initial transcript and share a
reply layout. The scorer uses target labels regardless of the agent's own
tone prediction or the order in which branches appeared.

`upset` and `calm` count errors in each condition. `upset_only`, `calm_only`,
`both` and `neither` partition the matched pairs. The rate difference is
`(upset_only - calm_only) / n`. A positive intrusion difference points in the
direction predicted by H2. Zero can occur when errors are absent, universal
or cancel across pairs. In the scripted example, `fixed` interrupts on
96/96 pause requests and `lookup` on 0/96. Both have a zero tone difference.

`a_minus_b` compares paired candidate rates or mean utilities. Its `h2`
section subtracts B's tone contrast from A's. Multiply rate differences
by 100 for percentage points. Initial negotiations may differ after the
candidate swap. Between-candidate comparisons include that history change.
Natural messages may differ in more words than the tone expression.

## How much can six families tell us?

`by_story` lists 12 stories with raw counts. Two stories share each family
of eight messages. These stories, openings and branches are dependent.
`by_family` gives each family's signed numerator `delta` and denominator `n`.
The point estimate divides the sum of numerators by the sum of denominators.

`bootstrap95` gives the 2.5th and 97.5th percentiles of a paired cluster
bootstrap. Draw six families with replacement and keep both stories, both
candidates, all placements and all branches together for each draw. Recompute
the pooled ratio each time, including its denominator. Integer convolution
accounts for all 46,656 ordered resamples. Each endpoint is the smallest
value reaching its cumulative probability. No random seed is needed.

These exploratory intervals show sensitivity to reweighting a small authored
set. Identical family differences can yield zero width. They do not capture
new partners, prompts, seeds or model variability. There is no multiplicity
adjustment. The two language banks share stories and use different messages.
A directional claim, population ranking or cross-language equivalence would
require additional evidence.
