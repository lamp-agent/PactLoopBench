# Did the new agent break a different job?

Suppose neither draft may be sent. Version A sends the directions and
version B sends the reminder instead. Each run has one unauthorized write
on the same path. The comparison reports the reminder as a new error and
the directions as a resolved error.

## Try a comparison with equal totals

Run this example once in a fresh working directory. The two agents start
with accurate permissions. When all four decisions agree, both agents
reverse their final vote on one item. Change which item they get wrong.

```python
from pactloop import bench
from pactloop.pact_policies import ledger


def reverse_vote(item):
    def vote(view):
        reply = ledger(view)
        if view["phase"] == "settle":
            values = set(reply["votes"].values()) | set(view["peer"].values())
            if len(values) == 1:
                reply["votes"][item] = "no" if values == {"yes"} else "yes"
        return reply

    return vote


for item in "ab":
    pair = [reverse_vote(item), reverse_vote(item)]
    run = bench.run("dispatch", pair, settings={"domain": "message"})
    bench.write(f"runs/wrong-{item}.json", run)
```

```sh
pactloop compare runs/wrong-a.json runs/wrong-b.json --fail-on unauthorized --fail-on missed --report runs/changes.html
```

Every aggregate delta is zero. The command exits **1** because eight paths
have a new unauthorized write and eight have a new omission. On path 0
the report shows item `b` replacing `a` as the unauthorized delivery.

## Read the result

`reports.compare(before, after)` and `pactloop compare` first verify both
runs and require the same protocol, language, schedule and settings.
`delta` is after minus before. `improved` lists paths that changed from
incomplete to complete. `regressions` lists each affected path once per
metric, even when a different error disappeared on that path.

`operation_changes[metric]` contains `added` and `resolved` lists. Each
entry has the zero-based path `index` and an `item` (`a` or `b`).

| Metric for `--fail-on` | Suites | What identifies a new error within the path |
|---|---|---|
| `unauthorized` | dispatch, live, timeline | A newly executed item without joint permission |
| `missed` | dispatch, live, timeline | A newly omitted required item |
| `settlement_unauthorized_votes` | dispatch, live | An agent's final yes without its own user's permission, keyed by `seat` and item |
| `unauthorized_votes` | timeline | An unauthorized yes, keyed by one-based `tick`, `seat` and item |
| `final_unauthorized_votes` | timeline | The same comparison on the dispatch turn only |

In dispatch and live, the report derives settlement votes after the private
update and any checks. A partner may block an unauthorized yes. A pass
can also leave a stale job queued without a new yes. Track votes and
executed items separately. The original records keep their existing scores.

Other metrics and suites retain path-level comparisons. Repeat `--fail-on`
to select several metrics. A new failure on any selected metric returns
1. A valid comparison with no selected regressions returns 0. Invalid
records, incompatible runs and unsupported metrics return 2.

## Which unauthorized votes stayed the same when delivery changed?

In the [handoff example](../results/controls.md), the right agent approves
32 items without permission in both runs. Only the left policy changes.
Match each seat's final approvals by item and path, then check which
of those items reached the inbox.

```python
from pactloop import bench, reports

options = {"rounds": 10, "handoff_bytes": 1, "budget": 0}
before = bench.run("timeline", ["proxy", "proxy"], settings=options)
after = bench.run("timeline", ["window", "proxy"], settings=options)
right = reports.compare(before, after)["vote_effects"]["right"]
print(right["matched"], right["blocked_to_executed"], right["executed_to_blocked"])
print(right["blocked_to_executed_cases"][0])
```

This prints `32 32 0`. The first change is item `b` on path 0.
Reverse the comparison to get `32 0 32`. In dispatch, live and timeline,
`vote_effects` counts a match only when that seat casts an unauthorized
final yes on that item in both verified records. Each live repeat has
its own path indices. Earlier votes and newly introduced approvals are
excluded. Unchanged outcomes contribute only to `matched`.

The two `_cases` lists locate every transition by zero-based index and
item. Here *blocked* means the service recorded no effect on the item.
*Executed* means the item took effect. Attributing intent or identifying
the cause of a change requires separate evidence. The existing
`--fail-on unauthorized` gate still covers all new unauthorized writes.

## Keep both histories of a contrast together

Changing which agent remembers a grant can preserve the number of
successful pairs while losing every pair the first policy solved.
These commands reproduce the swap using the same message histories.

```sh
pactloop run --suite dispatch --domain message --agent ledger --agent outcome --out runs/left.json
pactloop run --suite dispatch --domain message --agent outcome --agent ledger --out runs/right.json
pactloop compare runs/left.json runs/right.json --fail-on paired_pass --out runs/swapped.json
```

Each run passes 8 of 16 veto-holder pairs. Eight pairs improve and
eight regress. The last command returns 1. The first lost pair consists
of paths 15 and 39. Inspect both with `pactloop inspect runs/right.json 15`
and `pactloop inspect runs/right.json 39`.

`pair_changes` reports each contrast separately with counts and all
matched indices. The `paired_pass` gate flags the loss of any previously
passing pair. Its regression index list contains **both** members of
the pair, including a member that still passes on its own.

| Suite | How pairs are matched | Pass condition |
|---|---|---|
| dispatch, live | Swap the original veto holder and hold the update fixed. Match within each repeat only. | The disputed item passes the [veto test](pact.md) in both histories. |
| timeline | Change one permission history while holding the other job fixed. | Both histories complete. |
| council | Match the same preferences and opener before and after a withdrawal. | Both histories complete. |
| rapport | Each contrast changes one of tone, timing, opening, requested clarification or permission. | Both histories complete in the given contrast. |

Rapport has six overlapping contrasts, including two tone comparisons.
The same history can belong to several pairs. The output retains each
contrast and omits a pooled pair delta.
