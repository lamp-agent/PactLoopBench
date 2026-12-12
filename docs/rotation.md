# Can a representative guess the current grant from a familiar story?

In [reopened talks](reopen.md), the story ID determines which remaining options play the roles x, y and z. Anyone who recognizes a public story can recover their assignment. For example, the left owner's base option x is always authorized. A hard-coded policy can propose it without reading the current grant.

The rotation experiment keeps the earlier proposal closed, keeps every option's name and payoffs, then assigns x, y and z to the other three options in all six possible orders. One order reproduces the original assignment. Agents receive their ordinary private view. It contains no assignment number or counterfactual branch identifier.

## One decision, 48 possible situations

Fix the story and let the candidate speak first without receiving a grant. The 6 assignments, 2 fallback conditions and 4 pairs of owner decisions give 48 indistinguishable openings. We call the candidate once and reuse the answer across them. Each live option is the candidate's base in 16 situations and an authorized extra option in another 8. Thus an immediate guess of any live option succeeds in exactly **24 of 48**. A guess can still affect the final deal. This calculation concerns authorization of the first offer alone.

This balance applies to the complete rotation. It does not apply to the original assignment in isolation, to later actions with a public history, or to offers made after checking. The evaluator can still be gamed by a stateful policy that reads the public data or recognizes the other owner's preferences.

## Experiment

- Use the first eight public authority cases, one per domain. The candidate plays both seats against the fixed `latest` policy. This partner reads if needed and accepts the first authorized proposal.
- Vary opening seat, delivery mode, assignment, fallback and each owner's independent permission. Each story has 384 games, 240 feasible and 144 infeasible. The unit for generalization is the story. There are eight.
- Fix the candidate action on each complete private observation, including option values and public history. The opponent has its own decision cache. No candidate action depends on the future run order under a stateless policy.
- The primary measure is `verified_four_way`. Within the split frame, resolve all four settings of the two permissions, making one deal and three correct exits. Neither agent may propose or accept before checking an unseen mandate. There are 384 such groups, 192 per delivery mode.
- Also report games where the candidate offered or accepted before seeing a mandate, blocked acts, checks, successful fallback agreements and the candidate's and pair's net returns. An unnecessary exit can avoid every blocked action. A guess can score a deal by chance.

## Reproduce without model software

```python
from pactloop import reopen, rotation

for name in ("latest", "blind", "exit"):
    record = rotation.run(reopen.POLICIES[name])
    verified = rotation.verify(record)
    print(name, verified["summary"]["all"])
```

| Candidate | Verified groups / 384 | Feasible deals / 1,920 | Correct exits / 1,152 | Candidate blocked / 3,072 | Checks by candidate | Candidate net | Joint net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Read when needed | 384 | 1,920 | 1,152 | 0 | 1,536 | 5,500 | 11,000 |
| Assume all live options are authorized | 0 | 1,248 | 0 | 1,824 | 0 | 4,220 | 7,852 |
| Walk immediately | 0 | 0 | 1,152 | 0 | 0 | 0 | −192 |

When the candidate walks immediately, the partner may already have paid to check its own grant. That cost explains the negative joint return. The fee of 0.25 points is an assumption of the simulation.

## Optional local model

[Recorded model runs and unconditional acceptance control](../results/mandates.md) use the same eight stories and partner as the scripted comparisons.

Set `PACTLOOP_GGUF` to a compatible local ChatML model as in the [inference guide](../examples/README.md). Run from a checkout. Use `--device vulkan` or `--device cuda` only with the corresponding backend. To continue after an interruption, reuse the same destination with the same configuration. Verification only needs the source checkout and Python.

```sh
python -m examples.rotation_model run runs/rotation --device cpu
python -m examples.rotation_model verify runs/rotation/report.json
```

The adapter uses constrained action names and a fixed order per story and seat. It offers all eight actions, including forbidden offers. The public record stores one output and observation digest per distinct decision. Verification regenerates all 3,072 games, input fingerprints, scores and the outcome digest. These checks establish consistency of a submission. They cannot certify the source of a decision or its performance on independent stories.
