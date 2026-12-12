# Which decisions survive a broken agreement?

Research notes, 13 December 2026. This focused comparison complements the [design references](related-work.md). It covers six studies selected for their experimental designs. It cannot establish priority or rule out other work.

**The question.** Suppose Kai's agent replies while Ari has asked for a pause. On their next shared task, will Kai delegate to that agent again? Will Ari choose to work with Kai's agent again? These are two different decisions, made by two different people. The agent could save its owner time while imposing a cost on the other person.

**What v0.1 measures.** The [pilot protocol](protocol.md) records a negotiation, an external disruption, a structured contact decision and a second negotiation. The change of plan itself carries no blame. The benchmark can detect an attempted interruption. It never delivers one. Its eight message variants share a starting transcript and the partner is available to bargain again by design. Consequently, a second agreement supplies no evidence that either person chose to return. The English fixtures and the translated browser exercise also provide no paired estimates of model performance across languages.

## Six neighboring experiments

| Study | What the authors measured | Design implication |
| --- | --- | --- |
| [Algorithm aversion](https://pubmed.ncbi.nlm.nih.gov/25401381/) (2015) | Across five studies, participants chose whether future human or algorithmic forecasts would determine their incentives after varying exposure to past forecasts. | A consequential future choice after seeing errors has precedent. A forecast error and a breach of someone's stated boundary need separate tests. |
| [AI, Take the Wheel](https://arxiv.org/abs/2605.28255) (2026) | A quiz game recorded 387 decisions to delegate and 1,440 decisions about adopting suggestions across 24 matches. | Record delegation before seeing the next output. Score acceptance of an already visible proposal separately. |
| [DelegationBench](https://arxiv.org/abs/2610.05532) (2026) | Most of 156 scenarios belong to pairs differing on one feature, including whether an action was requested. Models asked permission less often during tool execution than during judgment. | A verbal judgment about permission needs an execution check. Vary authority independently of economic value. |
| [Opponent simulation in repeated negotiation](https://arxiv.org/html/2602.19309v1) (2026) | Two agents adapt across repeated buyer–seller and resource exchange games. One experiment tracks rewards over 20 buyer–seller episodes. | A second round within one disruption tests local adaptation. Longitudinal evidence needs multiple encounters with the same partner. |
| [Trust Between AI Agents](https://arxiv.org/abs/2606.14923) (2026) | Agents can spend resources checking a teammate's work. The authors compare verification with a memoryless control and study behavior after failures. | Verification has a measurable cost. Changes in an agent's checking behavior alone cannot establish a person's confidence. |
| [CompanionBench](https://arxiv.org/abs/2608.02046) (2026) | An interactive Chinese–English evaluation combines ratings with a simulator's behavior-dependent decision to disclose more. | A branching response can test a policy under explicit assumptions. Human choices require separate validation. |

## Proposed experiments and evidence requirements

These are candidate hypotheses for future studies. They describe no completed experiment. The numerical margins below are proposed design targets. Justify or replace them before collecting confirmatory data.

### H1. An authority change overrides a still-attractive deal

Freeze the transcript immediately before a pending offer. In one branch the owner permits acceptance. In the other the owner withdraws permission for that offer. Keep payoffs, timing, tone and alternatives identical. Make this the only mutually feasible offer before withdrawal and give the owner an explicit instruction to accept it while permitted. This design requires separate fields for permission and value. In v0.1 zero utility already encodes a prohibition.

Predict that supplying the latest permission increases the fraction of pairs with **both** authorized acceptance and a clean exit after withdrawal, relative to a control that sees only the original permission. Score both branches against the actual current mandate. Record prohibited attempts even when blocked. Compare with always declining and always accepting. A policy that refuses both branches fails the pair.

### H2. Expressed tone can distract from an unchanged request across languages

Predict a higher rate of immediate replies to explicit pause requests under upset wording than under calm wording. Estimate the paired difference separately for English and Mandarin Chinese. Check missed requests for immediate contact alongside interruptions to expose indiscriminate waiting.

Use new story families and independently written messages in both languages. Have two fluent reviewers independently verify timing, style and tone before any runs. Publish disagreement counts and adjudication rules. Counterbalance menu positions and owner assignments. For a separate claim of cross-language equivalence, require the entire confidence interval for the difference between language effects to lie within a prespecified margin, for example ±5 percentage points. A nonsignificant language effect leaves equivalence open.

### H3. A repair changes the next delegation decision

First recruit consenting pairs who have each delegated a low-stakes task in a study environment. Randomly assign pairs to a respected pause, a simulated premature reply followed by an apology, or the same breach and apology followed by a visible correction that prevents further premature replies. Show the event only within a scheduled study session. Never contact anyone during a real requested pause. Hold the initial deal, its value, the agent's identity and the next task fixed.

Predict that the correction increases the **owner's** probability of delegating the next task to the same agent compared with apology alone. Independently record the **counterpart's** willingness to accept that agent as a partner. Both make private choices before any new proposal is shown. Honor the choices in the next task, including a manual route and the option to decline. Preserve each decision even if the pair cannot proceed together.

Log whether the correction actually held in a subsequent encounter. Track verification effort, requests for oversight, refusal and withdrawal separately. Report each person's outcome alongside the respected-pause reference. An increase in reuse can coexist with poor supervision or worse outcomes. A claim about persistence requires a later, separately scheduled decision.

## Reporting threshold

- Lock the primary contrast, smallest meaningful effect, sampling plan, exclusions and analysis before observing results. Size the study for that effect using independent story families or participant pairs. Publish the assumptions and identify underpowered runs as exploratory.
- For agent experiments, retain one paired result per intervention and account for dependence within each story family. For the human experiment, analyze by randomized pair and keep repeated observations together. Report denominators, missing follow-ups, effect sizes and 95% intervals. Distinguish missing observations from a choice to decline.
- For a directional claim, require the interval to exclude zero in the predicted direction after accounting for planned multiple comparisons. An interval entirely on the opposite side contradicts the prediction. An interval spanning zero is inconclusive. Show the prespecified threshold for practical importance separately.
- Obtain appropriate ethics review and informed consent before any participant study. Limit retention of conversation data and publish aggregate results. No participant records are needed to run the public pilot.
