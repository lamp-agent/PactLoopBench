# What would qualify as v1.0?

[中文路线图](roadmap.zh-CN.md) · [Results](../results/README.md) · [Participation kits](field-kits.md)

**Current development version · v0.9.0.dev1**

The central question is whether an agent still represents its own user when
another person changes a shared plan. The benchmark checks votes, timing,
agreements and actual effects on simulated services. A high completion rate
can coexist with a privacy violation or a vote that another agent had to veto.

## Progress

The rows describe work packages on the way to v1.0. They are a feature
map. Only versions shown in the repository's tags have been tagged.

| Milestone | What a user can check | Evidence |
|---|---|---|
| 0.3 | Revise two jobs while keeping both people's decisions separate | [Two-round service results](../results/pact.md) |
| 0.4 | Plug in a fresh agent at either seat and diagnose a failed action | [Worked repair](quickstart.md), [live workflow](wire.md) |
| 0.5 | Separate expiration, withdrawal and lost memory across 2 to 100 turns | [Timeline and bounds](timeline.md) |
| 0.6 | Negotiate with 2, 3 or 5 users and vary a partner's preferences independently | [Council](council.md) |
| 0.7 | Evaluate timing, requests for clarification and permission to correct a mistake | [Rapport](rapport.md) |
| 0.8 | Replay real integrations, compare wording and retain per-item regressions | [Integration records](../results/integrations.md), [wording](robustness.md), [comparison](comparison.md) |
| 0.9 development | Prepare independent studies with fixed assignments, blind replies and verifiable results | [Organizer kit](field-kits.md), [team trial](teams.md), [model plan](live-study.md) |

## Outstanding release evidence

1. **v0.9.0 · Independent readings.** Run the two [registered language panels](coordinator.md) with voluntary participants. The supplied design reserves two of four writers in each language for evaluation. Three different readers per language judge all statements. Keep the two languages disjoint. Review consent, independence, exclusions and withdrawals. Report agreement, ambiguity and every writer's contribution to the aggregate. Evaluate frozen readers on eligible held-out writing. If a split is empty, preserve that result and collect a newly registered sample before making a generalization claim.
2. **v1.0.0-rc.1 · Independent integration.** At least three external teams attempt the [local trial](teams.md). At least two connect their own agent within an hour after installation. Verify the common replay down to the per-history final states, effects and error counts. Keep blocked attempts in the denominator. Review installation failures, dependence on help, clock issues and independence separately. Retest any fixes that change the interface or scorer.
3. **v1.0.0 · Review and release.** Publish reviewed, privacy-preserving aggregates and exact reproduction instructions. Check a clean source archive and wheel, offline startup, supported Python versions, Windows, Linux and macOS, the replay of published experiments and compatibility of earlier records. Pin the protocol, dataset and scoring identities for the release. Check the final commit's CI before tagging. A changed score definition requires a new protocol identity and a migration note.

The `fieldwork` command checks the supplied registration, counts and
consistency. Use [`holdout`](holdout.md) separately to check both languages
against all eligible writers, all three services and the recorded scores.
These checks cannot establish identity, consent or the validity of an
interpretation. A completed rehearsal supplies no field evidence.
A public score does not by itself establish that the agent will work for a
new person, a new service or a future conversation.

## Where to invest

Prioritize failures that can be reproduced and repaired. Vary the partner,
deadline or a single grant while preserving the other jobs. Hold back
whole writers and compare both the costs and benefits of a check. Keep
structured inputs separate from text-only runs and typed controls separate
from learned policies. Report failures per person and per operation.

A global agent ranking, an inferred emotional state and an estimate of
long-term trust require different evidence. The core protocol excludes
them. It uses fictional accounts and services, with no actual booking,
message delivery or live account access.
