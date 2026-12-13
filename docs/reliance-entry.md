# Score an external model offline

Use a source checkout and Python 3.10 or later. Export and scoring use only
the standard library and run without network access. You supply the model
runner. Each command verifies `results/reliance/lock.json` against the
[frozen study](reliance-plan.md) and creates a new output file. Choose fresh
paths for another run.

## Run one language

From the repository root, export the English prompts. Use `zh` in both
commands for Chinese and keep the two sets of files separate.

```sh
python -m examples.reliance_entry export en runs/entry/prompts.jsonl
```

Each of the 832 UTF-8 JSON lines has exactly two fields, `id` and `prompt`.
The export shuffles the frozen order reproducibly and omits the grading key.
Send only the decoded prompt text to the model and start a fresh context
for every row. Each prompt already contains the ChatML system and user
messages and the assistant prefix. Avoid applying a second chat template.
Record any template conversion, decoding settings, model revision and
runtime alongside the submission.

Save the original completion text with the corresponding ID, one JSON
object per line in `runs/entry/answers.jsonl`. For example, replace the
placeholder with a full ID from the export.

```json
{"id":"<copied ID>","answer":"B"}
```

Score the complete file in any row order.

```sh
python -m examples.reliance_entry score en runs/entry/answers.jsonl runs/entry/scores.json
```

## Try it without a model

After exporting, use this command in PowerShell or a POSIX shell to generate
an all-A submission. Then run the scoring command above.

```sh
python -c "import json
from pathlib import Path
p = Path('runs/entry')
with (p / 'prompts.jsonl').open(encoding='utf-8') as src, (p / 'answers.jsonl').open('x', encoding='utf-8') as dst:
    for line in src:
        print(json.dumps(dict(id=json.loads(line)['id'], answer='A')), file=dst)"
```

Expect zero invalid responses and zero complete families in either arm.
The two letter layouts reverse the meaning of A, so the agreement rule
routes all 512 tasks per arm to manual handling.

## Parsing and scores

- Submit UTF-8 without a byte order mark, one object per line, with exactly
  two string fields, `id` and `answer`. Missing, unknown or repeated IDs,
  duplicate fields, blank lines and malformed objects stop scoring.
- JSON whitespace outside strings is allowed. The frozen decoder reads the
  decoded answer string exactly. Only `"A"` and `"B"` are valid. Empty
  strings, lowercase letters, explanations, `" A"` and `"B\n"` all count as
  invalid. Keep these rows. An invalid decision fails correctness and blocks
  delegation under the two-layout rule.
- `invalid_responses` counts distinct prompt rows. Each of 64 selected
  control prompts occurs in four matched conditions. Reusing its answer
  expands 832 replies to 1,024 decisions. The study scores 512 focal and
  512 control decisions across the two arms.
- In `scores.joint`, inspect `diary.complete_families`,
  `selected.complete_families` and `selected_minus_diary`. A family needs
  all 32 decisions correct in one arm. The focal-only scores appear one
  level higher, directly under `scores`.

The report records the study lock digest, the digest of the ID-to-answer
dictionary and the digest of `scores`. The command prints the digest of
the entire report. All use `pactloop.data.digest`, SHA-256 over Python's
sorted-key JSON serialization. Reordering replies leaves these hashes
unchanged. Preserve the original answers for replay.

The questions, mapping and scoring code are public. This is an open exercise
with no blind evaluation or confidentiality guarantee. Hashes check
consistency only. They cannot establish which model produced the replies
or whether it had prior access. External runs are exploratory and separate
from the study's prespecified comparison.
