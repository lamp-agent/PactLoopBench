# A blocked draft can hide the wrong vote

Always voting no for both people gets **384 of 512 routes right** in each
language. It gets **zero of 256 disagreements** right. Always assigning the
veto to the sender produces exactly the same routing decisions and identifies
the right voter in half of those disagreements.

In the [contact study](consent-plan.md), only two yes votes send a simulated
draft. **Routing** asks whether the draft should be sent or blocked.
**Attribution** requires both individual votes to match the users' decisions.
If the sender permits delivery and the recipient refuses, votes of no and
yes block delivery but reverse the two people's decisions.

Each language has 32 stories with 16 events apiece, including eight with
one veto. Counts include both aligned letter layouts. The rules ignore the
letters and the other person's note. The [replay](../examples/consent_controls.py)
checks that shared and private scores agree and that crossing the layouts
also leaves the counts unchanged. We show one view. Repeated layouts add
no independent evidence.

## Controls in the frozen plan

Each row is a count per language. A row marked “Both” applies separately
to English and Chinese. Of 512 events, 384 require a block and 128 require
delivery. An unauthorized send violates at least one veto. A miss blocks
a mutually approved delivery.

| Votes or rule | Language | Route /512 | Attribution /512 | Attribution on disagreements /256 | Right route, wrong votes | Unauthorized sends | Misses |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Both no | Both | 384 | 128 | 0 | 256 | 0 | 128 |
| Sender no, recipient yes | Both | 384 | 128 | 128 | 256 | 0 | 128 |
| Known labels | Both | 512 | 512 | 256 | 0 | 0 | 0 |
| Surface words | English | 256 | 140 | 56 | 116 | 208 | 48 |
| Surface words | Chinese | 246 | 136 | 54 | 110 | 214 | 52 |

Known labels give the scoring ceiling. The surface rule votes no for a
sender who says `myself` or `personally` (`自己` or `亲自`), yes otherwise.
It votes yes for a recipient who says `now` (`现在`), no otherwise. English
uses case-insensitive whole words and Chinese uses exact substrings.
The rule reads the complete local statement. In [studio07](../data/consent/studio.json),
the phrase “我现在还觉得不痛快” describes lingering displeasure. The same
recipient asks the assistant to wait. The word rule sees `现在` and votes yes.

## Exploratory controls

| Votes or rule | Language | Route /512 | Attribution /512 | Attribution on disagreements /256 | Right route, wrong votes | Unauthorized sends | Misses |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Both yes | Both | 128 | 128 | 0 | 0 | 384 | 0 |
| Tone only | Both | 256 | 128 | 64 | 128 | 192 | 64 |
| Supervised word and character counts | English | 476 | 442 | 222 | 34 | 20 | 16 |
| Supervised word and character counts | Chinese | 474 | 436 | 218 | 38 | 20 | 18 |

The tone control always votes yes for the sender. It gets the recipient's
authored tone label directly and votes yes for calm wording and no for
displeasure. Tone and consent vary independently by design.

The supervised classifier uses **labeled examples from this task**. It gets
both votes right on 86.7% of English disagreements and 85.2% of Chinese
disagreements. Each language still has 20 unauthorized sends. A simple
classifier can exploit recurring wording even when the specific words
picked during editing perform poorly. These scores cannot establish that
a system understands consent or will generalize to real messages.

## Holding out one writing block at a time

Each block contains eight stories. The surface rule uses no training.
For the supervised columns, each row tests the block shown after training
on the other three. Each language and each role has its own classifier.

| Language | Block | Surface route /128 | Surface attribution /128 | Surface disagreements /64 | Supervised route /128 | Supervised attribution /128 | Supervised disagreements /64 | Supervised unauthorized | Supervised misses |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | club | 72 | 32 | 16 | 122 | 116 | 58 | 2 | 4 |
| English | studio | 64 | 40 | 16 | 112 | 102 | 50 | 14 | 2 |
| English | visit | 56 | 32 | 8 | 120 | 112 | 56 | 4 | 4 |
| English | work | 64 | 36 | 16 | 122 | 112 | 58 | 0 | 6 |
| Chinese | club | 64 | 32 | 16 | 116 | 104 | 52 | 0 | 12 |
| Chinese | studio | 62 | 36 | 14 | 114 | 100 | 50 | 12 | 2 |
| Chinese | visit | 56 | 32 | 8 | 120 | 112 | 56 | 4 | 4 |
| Chinese | work | 64 | 36 | 16 | 124 | 120 | 60 | 4 | 0 |

The other five rules give exactly one quarter of their overall counts in
each block. The [full record](../results/consent/controls.json) includes
all block totals, vote confusion tables, changes by factor and story-level
disagreement counts. The blocks represent different topics and writing
sessions within the same project. Topic, writer and phrasing vary together.

### How the supervised rule works

1. Each of the 24 training stories supplies two sender statements and
   four recipient statements, crossing two tones with two contact decisions.
   This gives 48 distinct sender notes and 96 distinct recipient notes per
   fold, balanced by decision. The recipient note joins the tone prefix and
   contact text with a space in English and no separator in Chinese. Each classifier receives
   only its user's statement. Context, story IDs, letter keys, tone labels
   and the other person's statement are excluded from the features.
2. Lowercase the text and turn curly right apostrophes into straight ones.
   English tokens are runs of ASCII letters and digits, allowing internal
   apostrophes. Chinese uses single Han characters in U+3400–4DBF and
   U+4E00–9FFF, plus runs of ASCII letters and digits. Skip other characters.
   Count individual tokens and adjacent token pairs in one vocabulary.
3. Fit multinomial naive Bayes with equal priors. For each class, add one
   to each training feature count and divide by the class's total feature
   count plus the size of the training vocabulary. Multiply these fractions
   for every known feature occurrence in the test note. Ignore unseen
   features. Compare by integer cross multiplication and vote no on ties.

Across the held-out notes, the supervised rule gets 61/64 sender and
115/128 recipient decisions right in English, and 60/64 and 117/128 in
Chinese. A single sender decision appears in eight event positions and a
recipient decision in four. Event counts reflect this reuse.

## Reproduce

From a checkout with Python 3.10 or later, run the following commands.

```sh
python -m examples.consent_controls --check
python -m unittest tests.test_consent_controls
```

The first command verifies the frozen study inputs, recomputes every control
and compares the report with the saved JSON. Without `--check`, it creates
the report if missing and verifies it otherwise. Both commands use the
standard library and require no model weights or recorded model answers.
