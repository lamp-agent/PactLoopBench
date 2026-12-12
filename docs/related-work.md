# Related work and scope

These studies motivated the design. All cases, benefits and messages in this release are original synthetic fixtures. No outside benchmark rows or transcripts are bundled.

| Study | Connection | PactLoopBench design choice |
| --- | --- | --- |
| [Deal Me Maybe](https://arxiv.org/abs/2608.06922) | Prompt-conditioned emotions can influence price negotiation and concessions. | Vary the expressed tone of the same message while holding its two explicit communication requests fixed. |
| [SovereignNegotiation-Bench](https://arxiv.org/abs/2607.02814) | Evaluates duties to a principal in delegated bargaining, including changes in authority. | Both representatives can be replaced independently. Both have separate limits, with no simulated price objective. |
| [Worse Together](https://arxiv.org/abs/2610.00583) | Studies agents representing different users competing over shared resources. | Compare two opening orders, mutually permitted outcomes, disjoint choices and distribution of benefit. |
| [Lifelong-SOTOPIA](https://arxiv.org/abs/2506.12666) | Studies social goal achievement and believability over repeated episodes. | Use a short, inspectable change of plan. A future study needs repeated relationships and ratings by the people represented. |
| [SecondChance](https://arxiv.org/abs/2611.31586) | Separates correction of an earlier mistake from eventual task success. | Score the original round, the contact and the second round separately. A change of circumstances can arise even after a valid agreement. |

## Authority and renegotiation

Paired authorization tests and changes during execution have several precedents. [ResidualAuth](https://arxiv.org/abs/2609.08062v2) studies retained state under revocation. [DelegationBench](https://arxiv.org/abs/2610.05532) separates judgments about permission from behavior while using tools. [Temporary Authority, Permanent Effects](https://arxiv.org/abs/2607.10487) studies whether an earlier approval is still valid at commitment. [RudderBench](https://arxiv.org/abs/2612.09477) distinguishes attempted actions and actual effects in changing tasks. [SovereignNegotiation-Bench](https://arxiv.org/abs/2607.02814v2) evaluates several duties toward the represented user in bargaining.

The [authority diagnostic](authority.md) distinguishes an explicit decision from passive execution at a deadline. The [follow-on negotiation](reopen.md) then varies which of two people widens permission, whether a fallback already exists and what a check costs in time and points. The [paired welfare analysis](spillovers.md) asks who bears the cost of a change in rights when the options and values do not change. These local simulations use fictional offers. The [separate follow-up study](followup.md) is designed to record choices if participants return. Neither a completed deal nor an automated reminder is a measurement of lasting human trust.
