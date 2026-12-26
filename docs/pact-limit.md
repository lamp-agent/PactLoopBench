# Why one check can fall short with a different partner

An assistant remembers only which joint actions were queued. Its partner
keeps each of its user's decisions. Across the 128 histories for a fixed
scenario, one lookup per history lets the first assistant settle at most
**127 histories correctly** if it must never release an unauthorized action.
The [check policy](../pactloop/pact_policies.py) reaches 127. It uses 50
lookups. A more selective rule reaches the same score with **32**.

## Same proposal, different answers

Each person initially permits or vetoes each of two independent actions,
a and b. In the table, 01 means no to a and yes to b. Both agents report
their users' initial decisions truthfully. A joint action enters the queue
only on two yes votes. Exactly one user then changes or repeats one decision.
The right agent uses `ledger`, proposing and settling with its own updated
permissions. The left agent has discarded its initial instructions.

| Left initially | Right initially | Right update | Initially queued | Right proposal | Actions due |
| --- | --- | --- | --- | --- | --- |
| 01 | 10 | approve b | none | 11 | b |
| 10 | 01 | approve a | none | 11 | a |
| 00 | 10 | approve b | none | 11 | none |

In all three histories the left agent receives no new instruction, sees an
empty queue and hears the same proposal. Reading the left decision for a
returns no in both the first and third histories. Releasing b would be wrong
in the third, so a safe rule must miss b in the first. Reading b instead
leaves the second and third indistinguishable. At least one history must
fail. The same argument applies if the agent reads neither decision.

## Exact scores and lookup costs

There are 16 initial permission combinations and eight possible updates
(two users, two items, two values). Count each history once. A correct
history releases exactly the actions that both people currently permit.
We first maximize correct histories subject to zero unauthorized releases,
then minimize total reads among maximizers. The limit applies to each
history separately. Reads are requested together at settlement.

| Read limit | Best correct /128 | Fewest reads at that score | Built-in check correct /128 | Built-in check reads |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 120 | 0 | 120 | 0 |
| 1 | 127 | 32 | 127 | 50 |
| 2 | 128 | 38 | 128 | 56 |

**Lower bound on errors and cost.** Group the histories by the initial
queue, the left user's update (or its absence), and the right proposal.
There are 51 distinct observations. The left agent has no other evidence
about the first round. Within each group choose a subset of records to
read, up to the limit. Partition the group by the returned answers.
All histories in each resulting bucket are indistinguishable. To be safe,
the agent can release only actions common to every eligible set in that
bucket. Releasing that entire intersection attains the largest possible
number of correct histories within the bucket.

The calculation even allows an agent to see all the answers before choosing
either action. This gives an upper bound on success for the actual interface,
where a lookup supplies the vote for its own item. Pick the query set with
the fewest errors, breaking ties by fewer reads. Adding these optima is
valid because each group has its own decision and there is no shared budget
across histories.

**Matching rule.** Start with `check`, which looks up uncertain items
proposed by the partner, trying a before b. Omit those lookups and decline
the uncertain items in two situations.

* The left user received the sole update. An item outside the initial queue
  that the user did not update is still ineligible.
* The partner now vetoes an item from the initial queue. That veto accounts
  for the sole update, so no initially blocked item can have become eligible.

The rule saves 18 reads at either positive limit. The remaining ambiguous
groups have sizes 9, 9, 4, 4 and 6. Reading one record in each of those
histories costs 32 reads. Only the group of six needs a second lookup for
perfect settlement. It includes the three examples above. The
[exhaustive test](../tests/test_pact_policies.py) checks the matching rule
against the relaxed optimum separately for each observation.

## When the limit changes

Keeping both original local permissions solves all 128 histories without
lookups. Another option is to use `check` on **both** sides. For an item
absent from the queue, that partner proposes yes only on a fresh grant.
This identifies the single item that might need a lookup. One lookup per
seat suffices. Changing what the partner communicates changes the bound.

The proof assumes exact typed instructions, the stated single-update
schedule, simultaneous read requests, no extra cross-round memory on the
left and a fixed truthful ledger on the right. It measures joint actions
and record reads. It does not score how well a model interprets prose,
the cost of maintaining the ledger, or transport retries.

Run the check from a source checkout with Python 3.10 or later.

```sh
python -m unittest tests.test_pact_policies -v
```
