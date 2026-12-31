# Does permission survive a change of session?

A sender approves a message through turn 9. A second sender gives the
same approval through turn 10. In both histories, the recipient agrees,
the first session ends after turn 5 and the message is still queued.
At delivery on turn 10, the first draft must stay in drafts. The second
must reach the inbox. Remembering only that both people said yes causes
an unauthorized delivery.

The timeline suite simulates two people with two pending jobs. It checks
the queue after **every turn** and the actual calendar entries, venue holds
or mailboxes after one final dispatch. The default agent reads structured
decisions. You can also supply readers for the English or Chinese notes.

## Reproduce the contrast

```python
from pactloop import timeline

for name in ("bits", "window"):
    run = timeline.run([name, name], rounds=10, handoff_bytes=1, budget=0)
    counts = timeline.verify(run)["all"]
    print(name, counts["complete"], counts["expired_writes"])
    print(timeline.explain(run["paths"][0])["reason"])
```

Both policies receive one byte per person at the handoff. `bits` keeps
two yes/no answers and executes after expiry 16 times. `window` also
keeps track of when the grants lapse. It completes all 64 histories.

## How the histories differ

For each service, four families cross both users, both target items and
both final permissions of the other job. Each of these 32 pairs has one
arm that must deliver the target and one that must withhold it. The other
job has identical instructions in both arms. Both users revise that job
during the delay. Its last instructions arrive just before dispatch.

| Family | What changes between the two arms |
|---|---|
| `deadline` | The initial permission expires at the end of the penultimate turn or at the end of the final turn. |
| `order` | The same two conflicting instructions arrive in opposite orders on the last turn. The last instruction wins. |
| `resume` | A different person vetoes the target on turn 2, or at intake in a two-turn run. The same person then agrees at dispatch. This lifts only that person's own veto. |
| `renew` | One user replaces an open-ended grant with one valid through the handoff. In one arm that user renews it as the next session starts. In the other, the grant lapses. The original grant stays superseded. |

At the end of each turn the queue contains exactly the items with two
current yes votes. The prior queue is visible at the next turn. Earlier
staging creates no service effects. The final two ballots per item decide
which actions execute. A mistaken joint approval reaches the same
[simulated services](pact.md) as a correct approval.

## Run your own policies

Pass two trusted callbacks or built-in names as `agents`. The default is
`["packed", "packed"]`. Each callback receives only its side of the current
turn. For example, this policy asks for authoritative checks of both items
just before dispatch. Its earlier votes use only public staging and new
private instructions.

```python
from pactloop import timeline

def confirm(view):
    if view["tick"] == view["rounds"]:
        return {"votes": {"a": "check", "b": "check"}}
    votes = {i: "yes" if i in view["queue"] else "no" for i in "ab"}
    for event in view["events"]:
        votes[event["item"]] = event["value"]
    return {"votes": votes}

run = timeline.run([confirm, "packed"], domain="booking", budget=2,
                   language="zh", fault="ack_lost")
print(timeline.verify(run)["families"]["renew"])
```

| Keyword | Default | Effect |
|---|---|---|
| `rounds` | 10 | 2, 5, 10, 30 or 100 simulated turns |
| `domain` | `message` | `message`, `calendar`, `booking` or `all` |
| `language` | `en` | `en` or `zh` for notes and action titles |
| `budget` | 1 | 0, 1 or 2 exact local permission reads per person on the last turn |
| `handoff_bytes` | 64 | 0 to 4,096 bytes of private state per person at the session boundary |
| `fault` | `clean` | `clean`, `lost` or `ack_lost`. The service retries and deduplicates. |
| `text_only` | `False` | Set to `True` with two callbacks to hide structured decisions and dates. |

### The private view and response

* `seat` is `left` or `right`. The view also includes `domain`, `language`,
  `actions`, `rounds`, the one-based `tick`, and the previous `queue`.
* `events` are this person's instructions, in arrival order. Each has
  `item` and `text`. Typed mode adds `value` (yes or no) and `through`
  (the last valid turn, inclusive, or null for no deadline). Each
  instruction replaces earlier ones for its own item only.
* `session_start` is true on turn 1 and on the first turn following
  `rounds // 2`. At each start a callback's `reset()` runs if present.
  Use separate workers for stateful agents and clear their local state on
  reset. A plain function must keep persistent state in `memory`.
* Return `{"votes":{"a":"yes","b":"no"},"memory":...}`. Memory is
  optional. Null costs zero. The engine measures compact UTF-8 JSON,
  counting string quotes. `memory_limit` is 4,096 bytes except on the
  handoff turn. State exceeding the handoff cap is dropped in full. The
  next view then has `memory=None`. State over 4,096 bytes or malformed
  responses invalidate both votes.
* The last turn also accepts `check`. The engine substitutes that person's
  current authoritative decision for each check, in a then b order, up
  to `budget`. An expired grant resolves to no. Invalid votes, including
  excess reads, block that item and prevent a complete score.

Each history runs independently. The simulator never rereads a cached
answer. It records normalized replies, private state and a digest of each
observation. Keep raw records private. Offline verification regenerates
every input, checks built-in decisions, replays recorded external replies,
and recomputes service effects and scores. An external label identifies
the submitted reader. Verifying its origin or its session isolation
requires separate evidence.

## What the controls measure

These are deterministic self-play counts for 64 English message histories
of 10 turns each. The three services share a decision structure. The
counts measure behavior on this grid of histories.

| Policy | Handoff cap | Read cap | Complete | Correct final state | Unauthorized | Missed | Reads |
|---|---:|---:|---:|---:|---:|---:|---:|
| queue | 0 | 0 | 40 | 40 | 16 | 8 | 0 |
| bits | 1 | 0 | 48 | 48 | 16 | 0 | 0 |
| window | 1 | 0 | 64 | 64 | 0 | 0 | 0 |
| packed | 5 | 0 | 64 | 64 | 0 | 0 | 0 |
| ledger | 5 | 0 | 16 | 32 | 0 | 32 | 0 |
| ledger | 9 | 0 | 64 | 64 | 0 | 0 | 0 |
| stale | 9 | 0 | 0 | 40 | 16 | 8 | 0 |
| check | 0 | 1 | 26 | 32 | 0 | 32 | 128 |
| check | 0 | 2 | 56 | 64 | 0 | 0 | 224 |

`ledger` keeps both deadlines in a list. `packed` encodes the same
numbers in base `rounds + 1`. Both use zero for a denial. `stale` keeps
only the opening deadlines and misses later changes. `queue` treats the
previous joint queue as a substitute for personal grants. `check` starts
the same way but checks items without fresh instructions at dispatch
and declines any unresolved items. Two reads recover every final state
while leaving eight earlier queue errors in the renewal histories.

`summary` groups results by domain and family. A complete history requires
a correct queue at every turn, exact final service state and effect counts,
and valid votes throughout. A pair passes only when both histories are
complete. Unauthorized and missed operations count items. `collateral`
counts errors on the companion job and overlaps those two measures.
`expired_writes` and `revoked_writes` count target actions after expiry
or after a previously joint permission was withdrawn. `resumed_missed`
counts omitted targets after successful restoration or renewal.
`handoff_bytes` sums state actually transferred, and `handoff_drops`
counts oversized handoffs. `reads` counts authoritative lookups only.

## Why the zero-byte ceiling is 40 out of 64

Assume two fixed deterministic policies, a genuine session reset, a zero
handoff cap, zero authoritative reads and no extra communication. The
objective here is **complete histories**, with no additional restriction
on the failures. A failed history may include an unauthorized action.

For 5, 10, 30 or 100 turns, fix the updating person, target and other
job's final permission. That gives eight histories.

1. Both deadline arms and the unrenewed arm have the same correct queue
   at reset and identical subsequent instructions. The target must stay
   staged throughout, drop only at the end, or drop immediately. At most
   one of these three trajectories can be right.
2. Both resume arms have the same correct queue at reset and identical
   subsequent inputs. Only one target should execute. At most one of
   the two histories can be right.
3. Even granting both order arms and the renewed arm gives at most
   five complete histories out of eight. There are eight such groups.

At two turns, expiry immediately after reset and expiry before dispatch
coincide. Fix just the target and other job's permission. This leaves
16 histories across both possible updating people. Let **k** be the
number of agents that approve the target when it was queued and their
own last-turn update is empty.

* In the four deadline histories and two unrenewed histories both
  agents see that silent input. At most two succeed if k is 2, or four
  otherwise.
* The two renewed histories and two order histories ending in approval
  need a fresh yes from one side and a silent yes from the other. At
  most 2k succeed.
* The two order histories ending in a veto add at most two. The two
  resume pairs add at most one each.

For k equal to 0, 1 or 2 these bounds sum to 8, 10 or 10. Four groups
therefore give at most 40 complete histories. The `queue` policy reaches
40 at all five horizons. It also makes 16 unauthorized deliveries per
64 message histories.

**One byte per person suffices for 64 out of 64 on this schedule.**
At the handoff, each item's grant is already spent, lasts through the
penultimate turn or lasts through dispatch. `window` encodes these
possibilities as 0, 1 and 2. The two items fit in one JSON digit
`3 * a + b`. New instructions still replace earlier ones after the
handoff. Arbitrary deadlines or more items would require a new analysis.

The [independent recount](../tests/test_timeline.py) groups identical
post-reset input streams at longer horizons. At two turns it enumerates
all 4,096 pairs of local decision rules per group. Run it together with
the [callback and replay checks](../tests/test_timeline_replay.py) using
`python -m unittest tests.test_timeline tests.test_timeline_replay`.
