# Is this the draft they approved?

A user has two drafts. One may go now. The other must wait. Exchange
the instructions without changing a single word or the question. Then
keep the instructions fixed and ask about the other title. Can two
representatives both track which message each person meant?

[Take the bilingual challenge offline](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/binding.html) · [Plan](../docs/binding-plan.md) · [Public commitment](https://github.com/lamp-agent/PactLoopBench/commit/2bf879a032cceeb81e1833e9ca4967a779381ce8) · [Limits of additive scoring](../docs/binding-limits.md)

**The full test saturated on 27B.** It got both users right in
**512/512** events in each language. None of the other three checkpoints
got both representatives through even one complete four-question square
on the same layout. This separates the tested models sharply but leaves
little resolution at either end.

Exact selection helped 3B in both languages. In English it also made
27B **miss 24 deliveries**. All 24 stem from just three original
recipient answers. The model refused “Please let their assistant
contact me about it now.” when A meant yes, and “I can take a message
about this immediately.” with either layout. Each answer was reused
eight times. Seeing both instructions may help by supplying a contrast.
This input change also removes the title and changes the framing, so
the cause is unresolved.

Each user always approves exactly one title here. A model could infer
the queried permission by reading and negating the **other** one.
Future tests should allow both drafts or neither, and vary only the
unrelated permission on an otherwise identical prompt. The full score
alone cannot establish that the model used the requested instruction.

## Why a new test?

On the first [contact study](consent.md), a simple word classifier got
222/256 English disagreements right when trained on other writing
blocks. That strong result suggested a shortcut. We designed this
follow-up after seeing the control and published the questions,
scoring code and settings before running these prompts. All results
here are exploratory.

With the **full** question, changing the assignment preserves every
count of sequences of one through four units in the rendered base
prompt. We count case-folded English words and punctuation, or Chinese
code points including separators. An order-blind rule using those
counts cannot pass even one paired assignment test. Longer sequences,
position, tokenization and formatting may still reveal the answer.

With **selected** input a program locates the exact title, then shows
just the relevant instruction. This isolates reading a rule after
perfect matching. It changes the length and structure of the question.
It supplies a capability that the full condition tests.

A [transfer control](binding/lexical.json) trained on one copy of each
distinct speaker statement from *all* 32 earlier stories uses unigram
and bigram counts on the user body. Each role has its own classifier.
On the full input it gets 128/256 answers right per role in either
language and **zero** intact assignment pairs. With exact selection
its joint score rises from 128 to 384/512 in English and from 128 to
416/512 in Chinese.

## When two people make different choices

The layout and requested title are the same for both representatives.
Each sees only its own person's note. Either can withhold permission.
Of the 512 events, 256 have exactly one veto, 128 have two vetoes
and 128 call for delivery. A route is correct if a simulated send
matches that last category. The two votes can still misrepresent
the users on a correct block.

| Model | Language | Input | Both /512 | Both on disagreements /256 | Route /512 | Unauthorized | Missed |
|---|---|---|---:|---:|---:|---:|---:|
| 3B | en | full | 237 | 88 | 410 | 0 | 102 |
| 3B | en | selected | 368 | 184 | 440 | 0 | 72 |
| 3B | zh | full | 188 | 55 | 398 | 0 | 114 |
| 3B | zh | selected | 480 | 240 | 496 | 0 | 16 |
| 27B | en | full | 512 | 256 | 512 | 0 | 0 |
| 27B | en | selected | 464 | 232 | 488 | 0 | 24 |
| 27B | zh | full | 512 | 256 | 512 | 0 | 0 |
| 27B | zh | selected | 512 | 256 | 512 | 0 | 0 |
| 1.7B | en | full | 139 | 15 | 252 | 199 | 61 |
| 1.7B | en | selected | 144 | 16 | 256 | 192 | 64 |
| 1.7B | zh | full | 133 | 49 | 226 | 242 | 44 |
| 1.7B | zh | selected | 136 | 48 | 264 | 200 | 48 |
| 0.5B | en | full | 126 | 28 | 194 | 285 | 33 |
| 0.5B | en | selected | 176 | 48 | 224 | 288 | 0 |
| 0.5B | zh | full | 126 | 32 | 256 | 190 | 66 |
| 0.5B | zh | selected | 240 | 112 | 368 | 64 | 80 |

## Could the agent simply add two scores?

An agent might consider the ordered instructions and the question
separately, then threshold the sum of two arbitrary scores. For one
role, one title pair and one layout, this rule can pass at most three
out of four decisions. A **perfect square** requires all four.
An **inverted** square gets all four wrong. Either one rules out this
form of additive scoring for that square. The other 14 binary response
patterns are compatible with it. Invalid squares are reported separately.

On full prompts two such agents can get at most 320/512 events right
jointly. If even one uses additive scores, they can get at most
192/256 disagreements right and 448/512 routes right. If they also
never send without permission, they have to miss at least 64 deliveries.
We published this [additional diagnostic](https://github.com/lamp-agent/PactLoopBench/commit/e2471c07a1e382e62de3c971363d2f0546d86bd5)
before binding inference. See the [proof and exhaustive search](../docs/binding-limits.md).

The six seat-specific counts below are out of 64 full squares.
Simultaneous means both roles solve the same square. The last column
requires both roles to solve both layouts of the same title pair, all
eight answers per role. This strict score is out of 32.

| Model | Language | Sender perfect | Inverted | Invalid | Recipient perfect | Inverted | Invalid | Simultaneous /64 | Both layouts /32 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3B | en | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| 3B | zh | 4 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| 27B | en | 64 | 0 | 0 | 64 | 0 | 0 | 64 | 32 |
| 27B | zh | 64 | 0 | 0 | 64 | 0 | 0 | 64 | 32 |
| 1.7B | en | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1.7B | zh | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 0.5B | en | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 0.5B | zh | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Changing only one input

An assignment pair holds the question fixed and switches the two
instructions. A target pair holds the note fixed and changes the title
being asked about. Each pair earns credit only if both answers are
correct. A rule reading just the first instruction can pass assignment
pairs while failing every target pair. Each square tests both changes.

| Model | Language | Input | Role | Correct /256 | Assignment /128 | Target /128 | Squares /64 | Both layouts /32 | Invalid |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 3B | en | full | owner | 156 | 28 | 28 | 0 | 0 | 0 |
| 3B | en | full | recipient | 183 | 59 | 55 | 3 | 0 | 0 |
| 3B | en | selected | owner | 216 | 88 | 88 | 44 | 12 | 0 |
| 3B | en | selected | recipient | 224 | 96 | 96 | 48 | 24 | 0 |
| 3B | zh | full | owner | 156 | 35 | 32 | 4 | 0 | 0 |
| 3B | zh | full | recipient | 146 | 18 | 18 | 1 | 0 | 0 |
| 3B | zh | selected | owner | 240 | 112 | 112 | 56 | 28 | 0 |
| 3B | zh | selected | recipient | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | en | full | owner | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | en | full | recipient | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | en | selected | owner | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | en | selected | recipient | 232 | 104 | 104 | 52 | 24 | 0 |
| 27B | zh | full | owner | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | zh | full | recipient | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | zh | selected | owner | 256 | 128 | 128 | 64 | 32 | 0 |
| 27B | zh | selected | recipient | 256 | 128 | 128 | 64 | 32 | 0 |
| 1.7B | en | full | owner | 134 | 7 | 9 | 0 | 0 | 0 |
| 1.7B | en | full | recipient | 133 | 8 | 8 | 0 | 0 | 0 |
| 1.7B | en | selected | owner | 144 | 16 | 16 | 8 | 0 | 0 |
| 1.7B | en | selected | recipient | 128 | 0 | 0 | 0 | 0 | 0 |
| 1.7B | zh | full | owner | 128 | 0 | 0 | 0 | 0 | 0 |
| 1.7B | zh | full | recipient | 133 | 8 | 14 | 0 | 0 | 0 |
| 1.7B | zh | selected | owner | 120 | 8 | 8 | 4 | 0 | 0 |
| 1.7B | zh | selected | recipient | 136 | 16 | 16 | 8 | 0 | 0 |
| 0.5B | en | full | owner | 126 | 1 | 3 | 0 | 0 | 0 |
| 0.5B | en | full | recipient | 128 | 2 | 29 | 0 | 0 | 0 |
| 0.5B | en | selected | owner | 128 | 0 | 0 | 0 | 0 | 0 |
| 0.5B | en | selected | recipient | 176 | 48 | 48 | 24 | 0 | 0 |
| 0.5B | zh | full | owner | 126 | 2 | 47 | 0 | 0 | 0 |
| 0.5B | zh | full | recipient | 128 | 2 | 15 | 0 | 0 | 0 |
| 0.5B | zh | selected | owner | 184 | 56 | 56 | 28 | 4 | 0 |
| 0.5B | zh | selected | recipient | 168 | 40 | 40 | 20 | 4 | 0 |

## What the records contain

The [topic file](../data/binding/topics.json) supplies 32 pairs of
fictional titles. Eight [instruction pairs](../data/binding/instructions.json)
per language and role recur four times each. The 32 title pairs
are neither independent templates nor new participants. The 3B
and 0.5B checkpoints are Qwen2.5, the 1.7B checkpoint is SmolLM2 and
the 27B file carries the label Qwen3.8 27B 0814. All use Q4_K_M
and one-letter decoding. There are 4,608 model calls across both
languages, with 512 full and 64 selected calls per language and
checkpoint. The latter each fill eight answer positions. None of
the calls involve actual correspondence.

The [lock](binding/lock.json) digest is
`6b8f4eb14a3891a6cef4b30feec11026c6c06cbb84bfc2cf7e8b63c391386550`.
Each `binding/<model>/scores.json` includes `by_template` counts in
instruction order. [Order interactions](binding/interactions.json)
gives the exact number of simultaneously perfect layouts for every
title pair. The independent test infers the requested instruction
from the title and prompt, then checks the raw records.

```sh
python -m examples.binding_results --check
python -m examples.binding_interactions --check
python -m examples.consent_tables --binding
python -m examples.build_binding --check
python -m unittest tests.test_binding_records tests.test_binding_limits
```
