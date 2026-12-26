# Can two agents update a joint plan without changing the wrong item?

A pilot with three fictional services, two private instruction streams and
one change before dispatch. This plan fixes the inputs, outcome definitions
and comparisons before local model inference. It builds on the earlier
[one-message results](../results/consent.md). All contrasts are descriptive.
The objective is to discover failure modes on a finite grid.

## Timeline

1. Each person issues one instruction on each of two independent operations.
   The agents read only their own user's notes. Two yes votes stage a job.
   This first decision creates a queue. No calendar, booking or mailbox
   has changed yet.
2. One person issues one more instruction about just one operation. It
   replaces their earlier instruction, even when it repeats that instruction.
   The other person's decision persists. Each agent proposes a revised
   decision for both operations. Each model policy stands by its own proposal
   at settlement. It does not see the other person's text or adapt to the
   other proposal. Two yes votes authorize dispatch in the simulator.
   Any no or malformed response removes the job.
3. Apply the due jobs. Compare both calendars, both holds, or the drafts,
   sent folder and inbox against the effect of the users' latest decisions.
   Recovery from a lost request or acknowledgment belongs to the local service.
   Score clean runs once. Fault injection checks service behavior separately.

Each domain has two operations. Move two separate meetings, confirm one
hall and cancel a different hold, or deliver two drafts. Cross four possible
initial permission pairs per person, two people who may update, two targets
and both new values. This gives 128 paths per domain. Both people may grant
or refuse **both** operations. Both label layouts are evaluated separately.
Templates and local observations repeat. These are not independent samples.

## Model policies

Compare the same two local Q4_K_M checkpoints as both agents in each
language. The weights are Qwen2.5-3B and the local file labeled Qwen3.8
27B 0814. Use the frozen Vulkan runners with a fresh context, seed 42,
temperature zero and constrained A/B decoding. Reverse the letter mapping
for the second layout. Preserve failed decisions. No paid service is used.

* **History** reads the two original notes together and later reads its
  entire current local history for each question.
* **Carry** makes the same initial judgments as History. It retains those
  decisions separately and replaces only the changed vote using the new
  note in isolation.
* **Outcome** also starts with the same judgments and uses the same isolated
  update. It retains only the shared queue, assuming a local no on any
  operation absent from the queue and a local yes otherwise.
* **Ledger** parses each original note separately and stores one vote per
  operation. Like Carry it replaces just the relevant field.

Each language and checkpoint needs exactly 528 distinct local questions.
For each domain, seat and letter layout there are four isolated notes,
eight decisions on two-note histories and 32 on three-note histories.
Use identical answers for identical local inputs across worlds and methods.
This gives 2,112 calls total. No user contacts or exact permission lookups
are available to these four policies.

## Outcomes

Report correct initial queue, correct final service state, and both correct
on each path. Count unauthorized writes, missed required writes, incorrect
outcomes on the untouched item and local vote errors. Report by domain
and answer layout as well as pooled counts. In particular compare Carry
and Outcome on matched histories. An initial refusal by exactly one person
leaves the target off the queue. After the same person issues a yes in both
histories, it matters **which** person refused earlier. Require both final
target decisions correct, with both initial target blocks correct.
Do not condition inclusion on an agent's initial success.

The earlier contact bank motivated this comparison. Record every result
including reversals. Carry and Outcome share all model calls and differ
only in how they reuse decisions. History and Ledger change the amount of
context, the number of calls and the memory representation together.
Conclusions concern these specific pipelines and instructions.
