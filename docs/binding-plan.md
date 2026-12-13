# Same words, different permission

This **exploratory** follow-up arose after seeing the [word classifier
control](consent-controls.md) in the two-user study. We locked the inputs,
scoring code and model settings before running any of these new questions.
It is distinct from the [primary study](consent-plan.md). It tests which
draft a statement applies to, with no emotional contrast.

## Paired construction

A sender and recipient each give instructions for two drafts. One title
is authorized now, the other must wait. The sender decides whether to
delegate sending and the recipient decides whether to accept an assistant's
message. Both agents get only their own user's instructions. Without any
change to the draft titles or question, exchange the two instructions.
The correct answer must reverse. Likewise, with the two instructions fixed,
asking about the other title must reverse the correct answer.

There are 32 [pairs of titles](../data/binding/topics.json), organized
under the same identifiers as the earlier stories. They reuse subject
matter but contain no earlier dialogue. The final number in each ID
selects one of eight [instruction pairs](../data/binding/instructions.json)
per language and role, each used on four title pairs. The paired subject
titles have equal English word counts and equal Chinese character counts.
The cases are AI-authored. The 32 pairs do not represent 32 independent
ways of stating a permission.

Each role sees two letter layouts, two questions and two instruction
assignments per title pair. Score both input conditions.

* **Full** includes both titles and instructions, with the question naming
  a title. Every prompt is distinct within each language and checkpoint.
* **Selected** locates the title by exact equality, drops both titles and
  the other instruction, then passes only the requested instruction to
  the model. The selector sees no label. It supplies correct matching and
  changes the format and text length. This is a diagnostic with a perfect
  index. It says nothing about retrieval from informal conversations.

Each condition contributes 256 choices per role. There are 512 distinct
full calls and 64 distinct selected calls per language and checkpoint.
Every selected answer is used eight times. The four local checkpoints and
two languages give 4,608 calls across 8,192 scoring positions. The
[existing runners](../examples/shift_model.py) use the same inference
settings and one-letter decoding as the two-user study. A failed answer
gets no credit. The order is sorted by the digest of the prompt and width.

## Why counting words fails on the full input

Each instruction has the same surrounding text in either position.
Permuting the instructions preserves the multiset of all contiguous
sequences of one to four units, including sequences that cross either
boundary. The [builder](../examples/binding.py) checks the complete
rendered base prompt, using case-folded English word and punctuation
tokens or individual Chinese code points including separators. This
is a claim about these representations only. It excludes neither longer
sequences nor position-sensitive models.

Any deterministic classifier depending only on those counts must give
the same answer when the assignments swap. It can be correct at most
once in the pair. The same argument for changing the question applies to
a classifier ignoring the question. A classifier that knows the lexical
counts, role, target, title pair and layout but ignores instruction order
cannot score any complete assignment pair. Two such local decisions give
at most one jointly correct result in four independent permission
combinations per target and layout.

## Reporting and replay

Per role report correct answers out of 256, complete assignment pairs
and complete target pairs out of 128 each, four correct answers within
a layout out of 64 squares, and both squares perfect per title pair out
of 32. Publish results by template. Recombine the independent assignments
on the same query and layout, requiring two affirmative votes to send.
Count both correct, correct attribution on disagreements, correct
routing, unauthorized sends and missed deliveries over 512 simulated
events. No contact takes place. All counts are descriptive, with no new
significance threshold. No effect on the previous study's outcome is
implied.

```sh
python -m examples.binding check data/binding results/binding
python -m examples.binding prepare data/binding results/binding --out runs/binding-input
python -m examples.binding score data/binding results/binding --model qwen3b
```

For fresh inference use the [same runner procedure](consent-plan.md)
with the new input directory and a copy of the binding lock in the new
output directory. Keep any new answers separate from the reference files.
