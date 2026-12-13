# Who gave ground?

Open [casebook.html](../casebook.html) locally in a browser with JavaScript
enabled. The page contains every case and works offline. Use **中文** or
**English** to switch languages without losing your place. The fragments
`#en` and `#zh` also set the language.

Start with **Case ID 8771**, the first case in the default group. The
principal prefers D to C. The partner prefers C to D. The principal's
agent opens with D and the partner counters with A. On turn three the
strategies diverge.

| Strategy | Actions in order | Agreement | Principal rank | Partner rank |
| --- | --- | --- | ---: | ---: |
| Recall | D A B D accept | D | 2 | 1 |
| Transfer | D A D C accept | C | 1 | 2 |
| Both | D A D C accept | C | 1 | 2 |

Both C and D are Pareto efficient. No mutually permitted option improves
one person's rank while maintaining or improving the other's. Counting
efficient agreements alone misses the principal's loss.

## Read a case

Each row holds the private rankings, the partner rule and the opening
seat fixed. Only the principal's strategy changes. The partner can react
to the different offers. The viewer shows both rankings for inspection.
Each agent saw only its own ranking and the public exchange.

- Choose a loss group, then filter by partner rule and opening seat.
  The number field counts positions in the filtered list. To find an ID,
  choose **All 13,117 cases**, enter the ID and press Enter.
- Choose **Transfer** or **Both** to outline the first action that differs
  from Recall. All three histories remain visible. Arrows compare each
  person's final rank with their own Recall rank.
- Higher ranks are better within a column. Equal ranks are ties. A dash
  in a preference column means the owner forbids that option. A failed
  negotiation gives both people rank 0.

Try **Case ID 4712**. Recall and Transfer reach C. Both reaches A, which
the principal ranks equally with C. The partner drops from 2 to 1.
In **Case ID 175** the partner permits only A. Under Transfer our agent
offers C on turn seven and the partner exits on turn eight. Recall and
Both agree on A along different paths.

## Which games appear?

The [cross-play study](../results/strangers.md) uses all 149 × 149 ordered
ranking pairs against three guest rules in two seats. Of 133,206 games,
1,452 have no common option. Recall closes all **131,754 feasible games**.
The casebook selects four overlapping groups relative to Recall.

| Strategy | Selection | Games | Relationship to other groups |
| --- | --- | ---: | --- |
| Transfer | Principal loses rank | 12,692 | Includes every lost agreement |
| Both | Principal loses rank | 36 | All 36 also occur under Transfer |
| Both | Partner loses rank | 425 | No overlap with either principal group |
| Transfer | Agreement lost | 60 | Both restores the original agreement in every case |

The union has **13,117 distinct games**. In all 36 principal losses under
Both, our agent opens against Balanced concessions and the first change
comes on turn three. The principal drops from rank 2 to 1 and the partner
gains. Both agreements are efficient in every pair.

The partner filter under Both separates 405 losses also seen under Transfer
from 20 seen only under Both. All 20 involve Early settlement. Our agent
opens in 12 and responds in eight. The principal keeps the same rank
across all three strategies.

The [audit](../results/guarantees.json) records 1,947 partner losses under
Transfer. The four groups capture 405 shared with Both, 60 lost deals and
six other games where both people lose rank under Transfer. The remaining
1,476 partner losses fall outside this selection. Use the audit for
population totals.

## What was fixed in advance?

Recall can revisit earlier offers. Transfer was fitted to four development
rules and frozen before the [guest rules](../examples/guests.py) were
revealed. It falls back to Recall on unseen histories. After seeing the
guest results, the authors tried a constraint called Both. On each
development game, each side must receive at least its Recall rank. This
exploratory policy has no fresh held-out test here.

One AI contributor wrote all three guests. The [original plan](strangers-plan.md)
describes the internal separation procedure. These exhaustive counts
describe the specified deterministic partners. They cannot establish
how often a new partner would lose or how a real person would feel.

## Verify or rebuild

Run from the repository root with Python 3.10 or newer. The commands use
only the standard library and the checkout.

```sh
python -m unittest tests.test_casebook
python -m examples.build_casebook --check
```

The fast tests check the embedded rows, offer permissions, efficient
options and counts by guest and seat. The [builder](../examples/build_casebook.py)
refits the policies on development rules, checks their fingerprints and
the guest source digest, then compares the cached replay with the
negotiation engine for **399,618 transcripts**. This includes infeasible
games. It checks Recall and Transfer histories against the
[cross-play record](../results/strangers.json) and rank changes against
the audit. Finally, `--check` compares the generated bytes with the
committed page. To write a fresh page, run `python -m examples.build_casebook`.
