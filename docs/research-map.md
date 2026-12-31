# Which decisions survive a broken agreement?

Research notes, 13 December 2026. This focused comparison complements the [design references](related-work.md). It cannot establish priority or rule out other work.

The [current release criteria](roadmap.md) and [recorded runs](../results/README.md) cover subsequent work on live handoffs, communication and independent studies.

**The question.** Suppose Kai's agent replies while Ari has asked for a pause. On their next shared task, will Kai delegate to that agent again? Will Ari choose to work with Kai's agent again? These are two different decisions, made by two different people. The agent could save its owner time while imposing a cost on the other person.

## What would justify a stronger claim?

Three relevant comparisons concern different sources of conflict. [SovereignPA-Bench](https://arxiv.org/abs/2607.05363) puts the user's current intent in tension with a platform's incentives. [MuPPET](https://arxiv.org/abs/2606.23217) tests whether disclosure is appropriate for a group. [Multi-User Large Language Model Agents](https://arxiv.org/abs/2604.08567) studies asymmetric information and authority. Our [paired votes](../results/consent.md) isolate two independently changing decisions. They leave group privacy, service execution and user judgment untested.

The most useful result to date is that apparent progress can reverse when we examine **who chose what**. [Unconditional acceptance](../results/mandates.md) reproduced every outcome of one local model in the rotation test. [Changing its partner](../results/crossplay.md) more than doubled successful English renegotiations while barely changing its request compliance. These are reproducible diagnostic findings. There is no shared scale for ranking this benchmark against studies with other tasks and populations.

For perspective, [SovereignNegotiation-Bench v2](https://arxiv.org/abs/2607.02814v2) reports 252 underlying situations and 17 open-weight models in delegated bargaining. PactLoopBench has 80 public stories across four banks of 8, 24, 24 and 24. Three weights participated in the [prospective comparison](../results/split-replies.md) and one in a separate [27B extension](../results/large-model.md). A larger number of branches does not make up for few independent stories.

There are now several sharp results in finite settings. The [four-option study](incentives.md) proves a minimum count of profiles vulnerable to one profitable omission. [Two local agents](protocols.md) can reproduce the fixed symmetric optimum in seven public actions. Their transcripts disclose additional information about preferences. With [repeated negotiations](repeated-privacy.md) a fixed peer type can be identified in four sessions under Quieter. [Delaying a request until after a handoff](retention.md) gives an exact four-bit accuracy ceiling of 82.8125%. [The exact safe optimum](safe-exact.md) is 596 grants with no false grants, and [a balanced policy](balanced-retention.md) divides them equally between users. Minimum achievable disclosure and unrestricted six-action implementation are open. No result here establishes a best general-purpose agent, a human preference for a repair or a state-of-the-art benchmark ranking.

| Existing evidence | What is still missing here |
| --- | --- |
| [Choose Your Agent](https://arxiv.org/abs/2602.12089) involved 243 participants bargaining in groups of three. They preferred the advisor mode and achieved the highest mean individual gains with delegation. | Measure whether the affected counterpart chooses further contact independently of the owner's preference and benefit. Both choices may be consequential even if the agreement is efficient. |
| [PAUSE](https://arxiv.org/abs/2607.27354) studies user configurations, permissions and dependencies across simulated services. | Test a delegation after a real state transition inside a service simulator, including cases where checking the record itself fails. Here the evidence filter always returns the right rows. |
| [SocialMemBench](https://arxiv.org/abs/2605.17789) has 1,031 questions in synthetic social groups of four to thirty members. | Test how one person's exception overrides group norms in a negotiation. Require the assistant to preserve exceptions across a handoff and measure who bears each mistake. |
| [AgentSocialBench](https://aclanthology.org/2026.emnlp-main.1789.pdf) includes 250 dyadic and 102 multi-party cases. | Test relationships in groups of more than two with multiple types of ties, including conflicts about what an offer may disclose. |
| [GateMem](https://arxiv.org/html/2606.18829v1) has 91 long multi-party episodes with 2,218 checkpoints. [MUMBench](https://arxiv.org/html/2609.12320v1) has 672 chronological interactions across 93 users. | The [scope test](../results/ledger.md) supplies exact addresses. Test inference of scope from dialogue and persistence after deletion or storage pressure. |
| [ResidualAuth v2](https://arxiv.org/html/2609.08062v2) reports 1,024 pairs in its online state-maintenance audit. | Separate explicit authorization and contact timing when a delegated assistant has a limited memory budget. |
| In [Anthropic's Project Deal](https://www.anthropic.com/features/project-deal), agents representing 69 employees negotiated 186 deals in a market with real exchanges. | Test whether the two people separately choose to delegate again after seeing the deal and any communication errors. |
| [MemPABench](https://arxiv.org/html/2610.30485v1) gives each of four simulated users 99 sessions including five preference changes over four simulated months. | Check whether agents apply a permission only to the correct person, relationship and time period as preferences change across sessions. |
| [RESCUE-BENCH](https://aclanthology.org/2026.findings-aacl.76.pdf) uses 191 couple and family interview samples with 7,079 annotated turns. | Compare compliance with explicit timing requests against the person's own judgment of a helpful or intrusive intervention. |

| Unresolved question | Next comparison | What could change the interpretation? |
| --- | --- | --- |
| Can agents generalize beyond the known wording? | Replicate the [frozen test](prospective.md) with people writing and reviewing new messages, more independent families and a separate external evaluator. | A public shortcut performs as well as the tested systems or the result disappears on new families. |
| Are joint failures caused by either policy or the task interface? | Cross stronger weights with different partners. Test the same model with direct actions and a planner. Include blind, overcautious and information-using controls. | The ranking reverses across prompts or partners, or the primary score stays at the floor. |
| Do the outcomes reflect what users care about? | Compare owner and counterpart decisions after a repair, record attrition and follow up after time has actually elapsed. | Simulated compliance improves while either person's willingness to continue falls. |

An external reproduction should include the frozen model outputs, exact runtime and instructions, and its own independent story-level analysis. Replaying supplied decisions only checks scoring.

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

## Experiments and evidence requirements

The hypotheses below motivated the experiments. Numerical margins are proposed design targets. Justify or replace them before collecting confirmatory data.

The [new partner comparison](../results/strangers.md) and [competing instructions](../results/scope-shift.md) now cover one kind of partner shift and one kind of wording shift. See [five related studies](cross-play-research.md) for other designs and limits.

For H3 the [paired supervisor study](../results/reliance.md) measures a model's compliance with an owner's rule after a breach. The [trial game](trial.md) allows the supervisor to buy evidence. A [handoff](retention.md) limits which evidence survives. These experiments can detect an assistant that never delegates and never makes a live error. They leave open whether a person would choose to return. See [related studies on trust and repair](repair-research.md).

The [dispatch pilot](../results/pact.md) carries the original decisions into a second round. It measures how mistaken attributions affect later deliveries when only one person updates an instruction. The local service handles retries, and the model policies repeat their proposals at settlement. Testing adaptation to another agent's objections is still open.

| Hypothesis | What can be reproduced in v0.3.0.dev1 | Evidence still needed |
| --- | --- | --- |
| H1 | [Matched actions and controls](../results/mandates.md) and [reopened negotiation](reopen.md) | Fresh instructions and independently validated cases. Identical cached observations make paired success impossible for a deterministic policy. On-demand reading reuses the current response. Neither contrast estimates a retrieval treatment effect. |
| H2 | [Matched responder analysis](contrast.md) across six message families with swapped owners | Independent fluent review, stronger agents, fresh wording families and prespecified margins for comparisons across languages |
| H3 | [Randomization](study.md) and an [offline follow-up](followup.md) with rehearsed choices | Actual consenting pairs, consequential choices, elapsed time and adequate follow-up |

### H1. An authority change overrides a still-attractive deal

The [contact study](../results/consent.md) separates the two people's choices after a premature send. There are 32 additional stories from four AI writing sessions. The [draft assignment task](../results/binding.md) uses 32 pairs of titles and eight instruction templates per role. Neither study observes actual return decisions or independent human reactions.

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
