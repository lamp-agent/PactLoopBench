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
