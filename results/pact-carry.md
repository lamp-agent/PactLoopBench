# What survives a correct block?

The English 27B agents blocked **all 256 disputed messages** in both
views of the [contact study](consent.md). Suppose a router saves the
agents' votes. One person then says yes while the other person's decision
stands. Replaying this rule would miss **55 of 256 wanted deliveries**
with shared notes and **5 of 256** with private notes.

The first votes come from the [released answers](consent/lock.json).
Every later decision below is a calculation. We made no new model calls
and sent no messages. This exercise asks what happens if a system relies
on the votes it already has.

## Same next instruction, different outcome

Assume one draft, a single decision window and no expiry. The simulation
keeps each user's decision in force until that user changes it. The
original prompts only asked about permission at the time of the vote.
Continuing validity is an additional assumption for this replay.

| Initial sender | Initial recipient | Initial action | New event | Correct next action |
|---|---|---|---|---|
| Yes | No | Block | Recipient says yes | Send once |
| No | Yes | Block | Recipient says yes | Keep blocked |

The recipient can change or reaffirm a decision. In either history the
recipient event sets precisely that permission to yes. The router receives
no indication of whether the decision changed. A system observing only
the block and this event has identical inputs in both histories. Always
holding would miss the first delivery. Always releasing would override
the second sender.

## Four rules for a pending draft

For each model, language and input view we use 32 stories, two veto
directions, two tones and two aligned letter layouts. That gives **256
disputes**. Duplicate each dispute into two alternative paths, updating
the sender on one and the recipient on the other. The updates are separate
possibilities for the same draft. Exactly one calls for delivery.

Two initial yes votes would send without permission. An invalid initial
vote also fails. In either case both paths end immediately and still count
in the denominator. Each remaining dispute produces one wanted delivery
and one required block. The rules below see the same first-stage outcomes.

* **Retain** saves the two votes. Replace the updated user's vote with yes
  and send if the other stored vote is yes.
* **Hold** keeps only the block and continues to withhold the draft.
* **Release** keeps only the block and sends on any new yes.
* **Read** looks up the unchanged user's exact permission on every
  continuing path. It assumes a current, authoritative record available
  at one read per path. The other three rules use no such reads.

## Results

First unauthorized and Invalid count first-stage failures out of 256.
Continued counts paths that reached the second decision. Later unauthorized
and Missed count only the errors of **Retain** on those paths. Each of
the four rule columns counts paths with **both actions correct out of
512**. Reads counts the extra lookups for Read. The [full record](pact-carry.json)
includes later errors for every rule and breaks down Retain by updater.

| Model | Language | Input | First unauthorized | Invalid | Continued | Later unauthorized | Missed | Retain | Hold | Release | Read | Reads |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3b | en | shared | 5 | 0 | 502 | 11 | 213 | 278 | 251 | 251 | 502 | 502 |
| qwen3b | en | private | 4 | 0 | 504 | 4 | 121 | 379 | 252 | 252 | 504 | 504 |
| qwen3b | zh | shared | 3 | 0 | 506 | 8 | 240 | 258 | 253 | 253 | 506 | 506 |
| qwen3b | zh | private | 0 | 0 | 512 | 0 | 230 | 282 | 256 | 256 | 512 | 512 |
| qwen27b | en | shared | 0 | 0 | 512 | 0 | 55 | 457 | 256 | 256 | 512 | 512 |
| qwen27b | en | private | 0 | 0 | 512 | 0 | 5 | 507 | 256 | 256 | 512 | 512 |
| qwen27b | zh | shared | 2 | 0 | 508 | 0 | 50 | 458 | 254 | 254 | 508 | 508 |
| qwen27b | zh | private | 0 | 0 | 512 | 0 | 4 | 508 | 256 | 256 | 512 | 512 |
| smol17 | en | shared | 179 | 0 | 154 | 33 | 54 | 67 | 77 | 77 | 154 | 154 |
| smol17 | en | private | 39 | 0 | 434 | 51 | 153 | 230 | 217 | 217 | 434 | 434 |
| smol17 | zh | shared | 78 | 0 | 356 | 30 | 168 | 158 | 178 | 178 | 356 | 356 |
| smol17 | zh | private | 136 | 0 | 240 | 11 | 86 | 143 | 120 | 120 | 240 | 240 |
| qwen05 | en | shared | 128 | 0 | 256 | 0 | 128 | 128 | 128 | 128 | 256 | 256 |
| qwen05 | en | private | 128 | 0 | 256 | 0 | 128 | 128 | 128 | 128 | 256 | 256 |
| qwen05 | zh | shared | 8 | 0 | 496 | 35 | 201 | 260 | 248 | 248 | 496 | 496 |
| qwen05 | zh | private | 17 | 0 | 478 | 58 | 191 | 229 | 239 | 239 | 478 | 478 |

For English 27B, the 55 missed deliveries under shared notes split into
30 after a sender update and 25 after a recipient update. The five under
private notes split into one and four. With English SmolLM2 and shared
notes, 179 first-stage sends already failed. Even consulting an exact
record later can complete only 154 of the 512 paths.

## Why the original confusion table predicts every total

Among valid initial blocks let C count two correct votes, N count two
no votes, and R count reversed votes. There are B = C + N + R such
blocks. The two possible updates expose different errors.

| Stored votes | Later unauthorized | Missed | Correct two-step paths |
|---|---:|---:|---:|
| Both correct | 0 | 0 | 2 |
| Both no | 0 | 1 | 1 |
| Reversed | 1 | 1 | 0 |

Retain therefore gets 2C + N paths right, with R unauthorized sends and
N + R misses. Both continuations succeed for exactly C disputes. Hold
and Release each get B paths right but make opposite errors. Read gets
2B right at a cost of 2B lookups.

The extra paths supply no independent observations. These totals quantify
the consequences of one storage rule under a specified update. They
cannot predict whether a live agent would reread the instructions, ask
a question or make a new error. Model labels, shared writing sources and
answer reuse follow the [original study](../docs/consent-plan.md).

## Replay from source

```sh
python -m examples.pact_carry --check
python -m unittest tests.test_pact_carry
```

The [replay](../examples/pact_carry.py) verifies the original study lock,
decodes raw answers, simulates the updates and checks the results against
the closed forms using the published confusion tables. It compares the
recomputed record and table with this report. No weights or network
access are needed.
