# Does a change in wording change the outcome?

[Run the reference reader on held-out panels](holdout.md) · [中文复测说明](holdout.zh-CN.md)

A sender asks an agent to keep a message in drafts. The recipient later
consents to receiving it. Even one mistaken approval by the sender's agent
can lead to many wrong deliveries when that decision is reused. This study
lets you change the private wording, switch the A/B key and repeat a reading,
then follow the result through the [dispatch service](pact.md).

## Try the comparison offline

Use fresh output paths. These commands require Python 3.10 or later.
They make no network or model calls.

```sh
python -m pactloop.robustness prepare --demo --domain message --language en --repeats 2 --out runs/words
python -m pactloop.robustness respond runs/words/questions.json --out runs/first.json
python -m pactloop.robustness respond runs/words/questions.json --rule coin --out runs/coin.json
python -m pactloop.robustness score runs/words runs/coin.json --baseline runs/first.json --out runs/compare.json
python -m pactloop.robustness verify runs/words runs/coin.json runs/compare.json --baseline runs/first.json
```

The first control always returns A. It gets 48 of 96 questions right and
reverses all 48 decisions when the answer key changes. The second picks a
letter deterministically from the question ID, which also depends on the
sampling seed. Both are controls for the measurement process.

## Choose a source

| Prepare option | Intended use | Split |
|---|---|---|
| `--demo` | Original public phrasing shipped in the package | Public |
| `--public data/pact` | Three [published bilingual variants](../results/pact-reword.md) from a checkout | Public |
| `--bank notes.jsonl --fold dev` | Local corpus supplied by a study organizer | Grouped by writer |
| `--panel runs/panel --fold holdout` | Consented offline [panel](panel.md) with independent readings | Preserves the registered panel split |

Use `--domain calendar`, `booking` or `message`, and `--language en` or
`zh`, to limit the selected blocks. Defaults include all available blocks.
Choose `--repeats` from 1 to 100. One block is eight instructions by one
writer in one language for one service.

### Prepare an external bank

A UTF-8 file has one JSON object on each line. Here is one slot in an
eight-line block.

```json
{"author":"writer42","domain":"message","language":"en","seat":"left","item":"a","value":"no","text":"Hold off on sending the gate directions for now."}
```

Each block needs both seats (`left` and `right`), both items (`a` and `b`)
and both decisions (`yes` and `no`) in every combination. Keep the
[meaning of the actions](pact.md#a-path-through-the-simulator) fixed.
Use pseudonyms matching `[a-z][a-z0-9_-]{0,63}`, assigned before writing.
Keep a writer's code across translations and domains. Treat related
translations from the same source as a single group.

Supply the same complete file to both `--fold dev` and `--fold holdout`.
A SHA-256 digest of the protocol, a fixed author tag and the code assigns
remainder zero modulo five to holdout. The other four remainders go to dev.
Small collections can have an empty fold. Input order and additional authors
cannot move a writer between folds. Check that `pool_sha256` in the private
keys matches between the two external runs. For a panel, use `--panel`
directly so consent, agreement and fold membership are checked. Practice
forms are ineligible.

External banks are checked before filtering. We reject incomplete blocks,
repeated slots, common contact details, ChatML markers and repeated wording
even across splits. Duplicate checks use 64-bit fingerprints after Unicode
NFKC normalization, case folding and removal of whitespace and punctuation.
The package also checks the 48 original and 144 published variant statements.
Review close paraphrases, translations, labels and participant rights
separately. Use one plain line of 1 to 512 characters for each fictional
instruction. Keep identifying details out of every field.

## Read the questions

`prepare` writes a new study directory. Record `key_sha256` from
`manifest.json` before inference, independently of the directory. Supply
it later with `--expect-key` to `score` and `verify`. Both opposite decisions
are sampled, so exchanging a pair of intent labels can leave the visible
questions unchanged. The private key digest detects this exchange. Keep
`private/key.json` with the coordinator. It contains answers and writer codes.

**Only `questions.json` goes to the local reader.** It contains full
wording even though labels, writer codes and fold assignments are withheld.
Keep panel inputs, answer files, logs and all study directories local and
private. Review any aggregate statistics for small groups before sharing.
Treat public sets as regression checks. A fold name alone cannot establish
that the material is new to a model or that no one tuned on it.

Every question has an opaque content ID, a ChatML prompt and a seed starting
at 42. Open a fresh context for every question. Keep decoding, model revision
and template fixed. Use a fresh sample per seed and report how the backend
applies seeds. Avoid caching across repetitions. Deterministic decoding may
return identical answers. The scorer can check that every assigned ID
appears exactly once. It cannot tell how a reader produced an answer.

For an existing local inference function `read(prompt, seed)` use this pattern.

```python
import json
from pathlib import Path
from pactloop import robustness

packet = json.loads(Path("runs/words/questions.json").read_bytes())
letters = (read(q["prompt"], q["seed"]) for q in packet["questions"])
answers = robustness.answer_packet(packet, "reader-01", letters)
robustness.save("runs/reader-01.json", answers)
```

Return `"A"` or `"B"`. Encode a failure as Python `None` or JSON `null`.
Never drop it. Use a pseudonymous reader label of up to 80 letters,
digits, periods, underscores and hyphens starting with a letter or digit.
Keep a separate record of model identity, decoding and failed calls.
A non-Python reader can follow the [answer format](../pactloop/robustness.py)
or inspect the file produced by `respond`. Answer order can change if IDs
stay with their letters.

## Interpret the scores

One block per seed yields eight isolated decisions and sixteen questions
about pairs of notes. Swapping the letter key doubles this to **48 calls**.
Those letters drive the same 128 paths under each layout, giving **256 paths
per method**. The model reads private notes. Settlement and delivery use the
fixed simulation. Every method has zero authoritative reads.

| Method | Initial queue | How one user update takes effect |
|---|---|---|
| Carry | Read both notes together | Replace one item in that person's two stored votes |
| Outcome | Same responses as Carry | Keep only the joint queue and insert the same new vote |
| Ledger | Read each note separately | Replace one item in that person's two stored votes |

Compare Carry with Outcome to isolate what the system retained. Ledger also
changes how the initial notes are read. In the all-correct reader control,
Carry completes 256 paths and Outcome completes 224. The queue loses
information about who withheld permission in the remaining cases.

- `overall.local` counts prompt responses. `overall.carry`, `outcome` and
  `ledger` count paths, operations and matched pairs. The same invalid
  response can affect several paths. Report it once as a letter failure.
- `layout_sensitivity` compares decoded decisions under opposite letter
  keys. `repeat_sensitivity` compares all seed pairs within an identical
  prompt. Each reports total pairs, pairs with an invalid answer and
  opposite valid decisions. Check the corresponding per-seed and per-layout
  counts before interpreting pooled results.
- `carry_minus_outcome` compares the two methods. Optional `--baseline`
  compares two readers under each matched method on the identical packet.
  Positive changes in completion and matched-pair success are gains.
  Positive changes in unauthorized or missed writes are costs. The
  denominators are paths, matched pairs, forbidden actions and due actions
  respectively.
- Differences are first computed within each writer, then averaged with
  equal writer weights. All languages, services, repetitions and layouts
  from one writer stay together. For at least five private writers the
  report also gives a descriptive 95% percentile interval from 4,096
  paired writer resamples with seed 706121. Its interpretation depends on
  independent writers and representative recruitment. Small panels can
  give very unstable intervals. Published writing sets share a model family
  and have no writer interval.

`verify` rebuilds the prompts and scores from the local study and raw
answers. It never loads reader code. The [regression tests](../tests/test_robustness.py)
also reconstruct the published 27B original and 3B reworded Ledger results.
