# Resolve in eight actions

`pactloop.resolve.resolve(view)` uses the owner's current ranks and the public
history of offers in this negotiation. Both parties must share the convention
for the self-play result below. A repeated offer can communicate a preference,
even when every proposal respects its sender's mandate.

## The rule

Follow [recall](../pactloop/ordinal.py) until the first four proposals are four
distinct options. Write them in order as `x y z w`. The opener proposed `x,z`
and the responder proposed `y,w`. Recall's earlier comparisons imply that the
opener ranks `x ≥ z > y` and `z ≥ w`, while the responder ranks `y ≥ w`
and `w` strictly above both `x` and `z`. Each side uses zero for a forbidden option.

On action five the opener can close on the better incoming option, breaking
ties toward `y`. Two exceptions request another comparison.

* **Repeat x** if both incoming options are forbidden, or if `x` and `z` tie
  strictly above both incoming offers. If the responder strictly prefers `y`
  over `w` and permits either `x` or `z`, they select their favorite of those
  two, breaking ties toward `x`. Otherwise the responder repeats `y` to signal
  that `x` ranks at least as high as `z`, or `w` to signal the reverse. The opener
  selects their best permitted incoming option if one exists, falling back
  to the signaled option otherwise. The responder can still walk if neither
  fallback is permitted.
* **Repeat z** if `x > z > y ≥ w` and `y` is permitted. The responder returns
  to `y` unless they strictly prefer `y` to `w` and permit exactly one of `x,z`.
  In that exception the responder accepts `z` or proposes `x`, whichever is
  permitted. The opener accepts a counteroffer of `x` only when `w` was also
  permitted, otherwise proposing `y`.

Selecting a pending offer means accepting it. Selecting another permitted option
requires a new offer. The eighth action, if needed, accepts or walks.

## Development and scope

The rule was tuned using all 149 × 149 ordered profiles. During development
we held recall's other branches fixed and searched among efficient choices
in the four-distinct-offer branch. We favored fewer manipulable source pairs
and then fewer changes to recall. The local comparisons above implement the
result with no optimizer, private partner data or table at runtime.

Run `python -m unittest tests.test_resolve -v` from the repository root.
The full-domain test runs the two policies through the engine, then checks
the resulting choices against the [conflict certificate](../results/optimal/conflicts.json).
Of 22,201 ordered profiles, 21,959 end in an efficient agreement and 242
have no common option. The branch is reached in 2,268 profiles and changes
420 outcomes. Exactly 3,768 source profiles admit a profitable single omission
across 146,616 directed omission attempts. Exactly 3,768 attempts succeed.
The lower bound on source profiles also bounds attempts, since each such
profile requires at least one successful attempt.

This finite-domain optimum is asymmetric. The opener can gain in 2,676
profiles and the responder in 1,092. Relative to recall, 456 profiles lose
their last profitable omission and 192 acquire one. Two examples below use
rank digits in option order `a,b,c,d`. After omission the remaining ranks are
compressed, while gains are evaluated using the original ranks.

| Original opener, responder | Omission | Recall before → after | Resolve before → after |
| --- | --- | --- | --- |
| `2021,1312` | Opener hides d, reporting `1010` | d → a | a → a |
| `2121,0312` | Responder hides c, reporting `0201` | b → b | c → b |

The guarantee covers deterministic self-play with one permitted option
removed from a non-singleton mandate. It leaves arbitrary misreports,
strategic deviations during play, other menu sizes, privacy and mixed-policy
performance open.
