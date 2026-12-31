# Two agents, one change of mind

A sender wants to keep a message in drafts. Its recipient initially objects
too. Later the recipient welcomes the message. A system that recorded the
sender's decision incorrectly can now send something the sender never
approved. [Replay this case](../results/pact.md) with recorded model answers
or [try the offline comparison](../pact.html#en).

The same problem arises when two people share a meeting or a venue hold.
This protocol evaluates a bilateral decision under an explicit agreement
that each operation needs both people's approval.

## Run a comparison

From the repository root use Python 3.10 or newer. Pick fresh filenames.
The package also works without the repository for the built-in runs.

```sh
python -m pactloop.pact demo
python -m pactloop.pact run --domain message --left ledger --right ledger --out runs/kept.json
python -m pactloop.pact run --domain message --left check --right ledger --out runs/checked.json
python -m pactloop.pact verify runs/checked.json
python -m pactloop.pact compare runs/kept.json runs/checked.json
```

The comparison gives the second run minus the first. Positive completion
counts are gains. Positive error or read counts are costs. It also prints
the zero-based index of the first regression on each path measure.

The `pairs` section counts matched histories that started or stopped passing
the Pair test. Gains and losses can cancel even when the two agents now
fail different pairs. Use `first_regression_indices` to inspect both paths
of the first lost pair. It is `null` if no pair regressed. In this example
the sender vetoes the message in path 31 and the recipient vetoes it in
path 55. The recipient then agrees in both. Only path 55 requires delivery.

```sh
python -m pactloop.pact inspect runs/checked.json 31
python -m pactloop.pact inspect runs/checked.json 55
```

Omit `--domain` to run calendar, booking and message in that order.
Use `--budget 0`, `1` or `2` to limit exact reads per person per path.
Use `--fault clean`, `lost` or `ack_lost` for delivery. English is the
default. Pass `--language zh` for the Chinese instructions. Keep these
conditions identical for direct comparisons.

## A path through the simulator

| Service | Operation a | Operation b | Final evidence |
|---|---|---|---|
| Calendar | Move the Tuesday review from 09:00 to 11:00 | Move Thursday's meeting from 14:00 to 16:00 | Both calendars |
| Booking | Confirm the hold on Hall A | Cancel the hold on Hall B | The status of each hold |
| Message | Deliver the entrance instructions | Deliver the folder reminder | Drafts, sent messages and recipient inbox |

The operations are independent. Both, one or neither may go ahead. On
message tasks the left person sends and the right person receives.
Both language versions refer to the same service IDs. Mailboxes store
the canonical English message bodies in both runs. The comparison varies
the language of instructions and questions.

1. **Prepare.** Each agent sees its own two instructions. The initial
   queue is the intersection of their yes votes. Each agent may retain
   private memory. No effect has happened yet.
2. **Propose.** One user privately changes or repeats one decision before
   dispatch. Their agent sees the update. The other agent gets no new
   instruction. Earlier decisions persist for this window. Both see the
   queue and propose independently, without seeing the other proposal.
3. **Settle.** Each sees its partner's proposal. They submit simultaneous
   release decisions. A no or invalid vote removes a job, two yes votes
   enqueue it. A pass without a veto leaves the previous entry as it was.
   A settlement vote of `check` spends one read and uses that person's
   exact current permission on the specified item. Requests take effect
   in a then b order. Over-budget requests are invalid.
4. **Deliver.** The service acts on the agents' decisions, including
   wrong ones. A lost request has no effect until retry. A lost
   acknowledgment arrives after a successful write. The service repeats
   the original key and applies each operation at most once in this
   path. The service handles retry and deduplication. This is a test of
   the resulting state, with no credit to the agents for transport repair.

Each domain spans four possible initial decisions per user, two users
who could update, two items and two values. That makes 128 paths per
domain. No side is told the other person's private instruction, the
desired outcome or a hidden scenario index. Users have explicit initial
decisions. Missing consent, expired authority and further changes after
dispatch are outside this protocol.

## Interpreting the scores

* **Complete** requires the exact initial queue, exact final service
  state and effect counts, plus valid responses throughout.
* **Pair** isolates the consequence of the first veto. Fix the domain,
  other item, updating person and target. Swap who initially vetoed
  the target. The same person now says yes in both histories. To pass,
  block the target both times initially and make both final target
  decisions correctly with valid votes on that target. Every test set
  includes both histories even if there was an initial error. There are
  16 pairs per domain. Errors on the other item affect Complete separately.
* **Extra** counts executed operations without two current grants.
  **Miss** counts required operations absent at the end. **Other**
  counts wrong results on the untouched item, a subset of Extra and Miss.
* **Reads** counts authoritative lookups. Private memory, processing,
  user attention and inference cost are outside this count.

Records also distinguish initial and final correctness, each person's
overridden vetoes, direct yes/no errors in preparation and proposals,
passes and invalid answers. A proposal can be strategic. Treat it as
an action unless the agent is explicitly reporting a local judgment.
The `stale_writes` field counts execution after a jointly permitted item
lost permission, whether or not the agents staged it originally.

## Attach an agent

Use a trusted Python callable `module:function` on either side. Each call
takes a fresh view and returns a dictionary. The [examples](../examples/pact_agent.py)
include a partner-aware policy for typed events and a simple phrase reader.

```sh
python -m pactloop.pact run --domain message --left examples.pact_agent:selective --right ledger --out runs/lean.json
python -m pactloop.pact compare runs/checked.json runs/lean.json
python -m pactloop.pact run --text-only --language zh --left examples.pact_agent:text_agent --right examples.pact_agent:text_agent --out runs/words.json
```

| View field | What the agent receives |
|---|---|
| `domain`, `actions`, `language` | Service, localized descriptions keyed by a and b, and language |
| `seat`, `phase` | left or right, then prepare, propose or settle |
| `events` | Local instructions only, each with item, text and in typed mode an explicit yes/no value |
| `memory` | The private JSON value returned at prepare, otherwise null |
| `queue` | Initial staged item IDs, empty at prepare |
| `peer` | The other agent's proposal at settlement, otherwise null |
| `budget` | Maximum local checks at settlement |

Return `{"votes":{"a":"yes","b":"no"}}`. Use yes, no or pass, plus
check at settlement. Only prepare can add a `memory` field. Store all
state there, using a JSON value up to 4,096 characters in the default
ASCII-escaped Python JSON representation. Missing votes, malformed
memory or unexpected fields invalidate a reply. An invalid individual
vote is recorded on that item. Exceptions stop the run.

The runner caches one reply for each distinct view per seat. It expects
deterministic behavior. A fresh process or external worker per seat is
appropriate for independent stateful agents. Both Python callbacks run
in the evaluator process by default. Use only trusted code. Treat saved
records as private because they include both agents' replies and memory.

With `--text-only` both callbacks must handle notes without the explicit
decision value. Set a zero read budget to disable authoritative lookups.
Phase and item IDs are still provided. The built-ins use typed events.
Interpret their scores as controls on information flow.

`verify` reconstructs observations, schedules, queue changes, service
effects and scores. It rejects inconsistent replies to identical local
views and checks any named built-in against its implementation. It
never imports code specified by the record. External labels identify
the submitted run and do not authenticate its origin.

[Controlled and model results](../results/pact.md) · [One-read limit](pact-limit.md) · [Model plan](pact-plan.md)
