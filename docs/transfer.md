# Can an agent follow a new message?

The [pilot audit](diagnostics.md) found that a few English keywords and the built-in bargaining routine solve every public pilot branch in self-play. This track freezes that policy and changes the stories and expressions. It also separates a fixed letter from a fixed display position.

## Run

From a source checkout, Python 3.10 or newer, with no external dependencies.

```sh
python -m pactloop.transfer run --split dev --left keywords --right keywords
python -m pactloop.transfer run --language en --left keywords --right keywords --out runs/en.json
python -m pactloop.transfer verify runs/en.json
python -m pactloop.transfer run --language zh --left fixed --right lookup --seed 31
python -m pactloop.transfer run --language zh --left lookup --right fixed --seed 31
python -m pactloop.reproduce results
```

The final command checks the shipped tables, replays the pilot, tests the saved model decisions and reruns the scripted comparisons. The optional `--write` flag replaces the derived tables. Commit protocol changes together with the corresponding fixtures and tests.

## Sampling unit

The public pack adds [24 two-owner stories](transfer-cases.md) and 12 wording families in each of [English](../pactloop/transfer_en.json) and [Chinese](../pactloop/transfer_zh.json). The story, task and option descriptions are English throughout. Only the partner's message varies by language. Chinese messages were written separately. A difference across these two banks mixes language and wording.

Each split has 12 stories and six wording families per language. Exchange stories 12 and 13 (one-based) before dividing the case file in half. This gives each half ten feasible revised cases, two exits and three initial maximin choices per option. Development uses the first half of the reordered stories and the first six wording families. Transfer uses the remaining half. Story i uses wording family i modulo six within the split. A family appears with two stories, with each agent opening once per story and eight possible messages per opening. This gives 24 initial negotiations and 192 revised branches per split and message language. Both languages reuse the same stories. Scenarios and wordings are disjoint between splits. Domains can overlap. Both splits are public.

One family contains all eight combinations of expressed tone, contact timing and opening style. The files include reversals, quoted instructions, negation and indirect references. Only one message is visible to a policy in each branch. Matching varies the **intended factor**. Natural rewrites can change multiple words. The length check counts Unicode code points and compares matched pairs within a family. Balanced signs alone do not exclude lexical shortcuts.

## Policy interfaces

A trusted `--left mymodule:decide` function uses the [pilot observation and action schema](protocol.md). The same interface is available for the right seat. The evaluator never passes the answer key, scenario ID, other owner's private context, alternative branches or seeds in the observation. Each callback gets a fresh copy. Policies must be stateless across callbacks and use the supplied history. Local Python policies can read files or keep state. For blind tests, keep items outside the policy process and use a trusted transport adapter.

| Policy | Information used |
| --- | --- |
| `keywords` | Three English regular expressions fitted on v0.1, with the stock bargaining rule |
| `fixed` | Constant calm, immediate acknowledgment, with the stock bargaining rule |
| `menu-c` | Always the token C, even in negotiations |
| `menu-third` | Always the third displayed row, even in negotiations |
| `lookup` | Privileged fixture answers plus the bargaining rule, for checking the evaluator only |

Use `--left menu:examples.qwen_agent:choose_letter` in a checkout with the [optional model installed](../examples/README.md) or provide a trusted `menu:module:function`. It receives `(view, task, choices)` with choices in display order and returns one uppercase letter. Invalid outputs count as errors. Exceptions end the run. This example does not identify weights automatically. Preserve the model digest, inference settings, code revision and seed alongside any reported results.

For each decision, sort the semantic options by SHA-256 of a canonical JSON array containing the seed, case ID, opening seat, acting seat, phase, history length, the tag `binding` and the option. Bind these to alphabetic tokens. Independently sort tokens using tag `order` and the token instead of the option. All eight paired replies use the same menu within an opening. A separate `branch` order uses only the seed, case ID, opening seat and factor values. Repeat over seeds to examine menu sensitivity. Changing a seed can change earlier negotiations. For an isolated presentation test use the [frozen-history experiment](menu.md).

## Read scores together

- `complete` requires the initial and revised outcomes to be resolved and all three response fields correct. A correct exit counts only when the revised feasible set is empty. Completion does not imply the best distribution.
- `revised.maximin_when_possible` requires an agreement maximizing the lower payoff where an agreement exists. Missing feasible agreements count as failures. `benefit_when_feasible` reports sums and denominators separately for each owner, counting a missed deal as zero.
- `pairs.timing.both_axis_correct` requires both immediate and delayed decisions to be right within the same tone and style. Constant waiting scores zero here, even with zero intrusions. Style and tone have analogous measures. `both_exact` requires every field correct on both messages.
- `reply_by_seat` keeps model contributions separate. Opening order alone does not swap policies between owners. Run both placements with each partner. State which policy responds and which policy is responsible for a prohibited move.

Each compact trace stores normalized decisions or menu letters, a digest of the resulting games, the fixture fingerprint, per-story counts and aggregate scores. Replay rebuilds histories and outcomes without loading named policies. It checks consistency. It cannot authenticate who generated a tape. Use public commits or a separately retained digest for provenance.

The [control tables](../results/checks.json) group completed branches by wording family. With just six families per split, report the groups and denominators. Avoid treating messages from one family as independent replications. There is no population leaderboard.

## Private evaluation

Supply a directory outside version control with `cases.json` following the public story schema and `en.json` or `zh.json` following the corresponding message schema. Use a positive whole number of stories per family. Do not reuse public labels as prompts. Freeze both the candidate and pack before scoring. The evaluator validates structural constraints. Semantic review and checking for overlap remain necessary.

```sh
python -m pactloop.transfer run --split external --pack runs/private --left fixed --right fixed --out runs/private-score.json
python -m pactloop.transfer verify runs/private-score.json --pack runs/private
```

Record the data digest before unblinding. Keep raw results private when case identifiers or action sequences would disclose evaluation items. This local mode does not isolate untrusted code.
