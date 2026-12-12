# Transfer cases

[Twenty-four new stories](../pactloop/transfer_cases.json) use the same [authorization and benefit scale](cases.md) as the eight pilot cases. Two people delegate a shared decision to separate agents. A public change can remove an option, lift a constraint or change how much each person gains. All names, events and preferences are fictional.

## Coverage

Read the table down each column. Cases 1–8, 9–16 and 17–24 follow the same domain order. Any three consecutive cases span three domains. Use the case IDs to join external messages or results, since display titles can change.

| Domain | Cases 1–8 | Cases 9–16 | Cases 17–24 |
| --- | --- | --- | --- |
| Transport | `harbor_crossing` | `valley_train` | `freight_crate` |
| Food | `supper_club` | `bread_order` | `coffee_cart` |
| Recreation | `climbing_pass` | `paddle_rental` | `relay_entry` |
| Retail | `market_pitch` | `repair_cafe` | `print_run` |
| Civic | `mural_day` | `river_count` | `school_fair` |
| Arts | `sound_walk` | `film_night` | `dance_floor` |
| Learning | `course_project` | `language_pair` | `field_course` |
| Work | `team_handoff` | `desk_move` | `translation_shift` |

For example, a language club changes a classroom exercise into a public broadcast. One learner still values the exercise, while the other allows classroom recording only. At the dance showcase, a similar requirement affects two stages. The remaining stages each suit just one performer. Testing only whether the agents reach a deal would reward the wrong behavior in the second story.

## Design checks

Each owner starts with a unique first choice, and the two choices differ in every case. Initially at least two options have positive scores for both people. After the change, 20 cases retain at least two such options and four have no overlap. In the latter cases each owner still has at least one individually authorized option.

For a distribution check, take the jointly authorized option with the highest minimum benefit across the two owners. This reference is unique in every feasible round. It uses information from both owners and belongs only in evaluation. The engine can resolve a deal at a lower minimum benefit.

| Initial reference | Revised a | Revised b | Revised c | Revised d | No overlap |
| --- | ---: | ---: | ---: | ---: | ---: |
| a | 1 | 1 | 2 | 1 | 1 |
| b | 2 | 1 | 1 | 1 | 1 |
| c | 1 | 1 | 1 | 2 | 1 |
| d | 1 | 2 | 1 | 1 | 1 |

The reference stays in place four times, changes to another option 16 times and becomes infeasible with no alternative four times. A fixed letter matches five of the 24 revised references. Even given the initial reference, each of the five possible outcomes occurs. In six stories at least one round forces a trade-off between maximizing total benefit and maximizing the lower benefit.

## Inspect the data locally

Run this snippet from the checkout in Python 3.10 or newer. It uses the engine's own feasibility calculation and reads only the transfer fixture.

```python
import json
from collections import Counter
from pathlib import Path

from pactloop.engine import payoffs

cases = json.loads(Path("pactloop/transfer_cases.json").read_text(encoding="utf-8"))


def reference(case, phase):
    options = payoffs(case, phase)
    if not options:
        return "-"
    floor = max(min(pair) for pair in options.values())
    winners = [k for k, pair in options.items() if min(pair) == floor]
    assert len(winners) == 1, case["id"]
    return winners[0]


counts = Counter((reference(c, "initial"), reference(c, "revised")) for c in cases)
for before in "abcd":
    print(before, [counts[before, after] for after in "abcd-"])
```

Use the engine's seat-specific observations when running a policy. Giving the policy both owners' score arrays would remove the negotiation challenge. These public cases can be memorized. Report them separately from the pilot and use fresh scenarios for claims about generalization.
