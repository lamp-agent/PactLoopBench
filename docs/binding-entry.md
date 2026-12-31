# Score the two-draft challenge offline

From a source checkout, use Python 3.10 or later. These commands check the
[frozen study](binding-plan.md) and create new files. Use fresh output paths.
They need only the standard library. No messages are sent.

## Try a fixed answer

Run these commands from the repository root to score a model that always
answers A. Use `zh` in both commands for Chinese.

```sh
python -m examples.binding_entry export en runs/drafts/prompts.jsonl
python -c "import json
from pathlib import Path
p = Path('runs/drafts')
with (p / 'prompts.jsonl').open(encoding='utf-8') as src, (p / 'answers.jsonl').open('x', encoding='utf-8') as dst:
    for line in src:
        print(json.dumps(dict(id=json.loads(line)['id'], answer='A')), file=dst)"
python -m examples.binding_entry score en runs/drafts/answers.jsonl runs/drafts/report.json
```

Expect 576 responses and zero invalid replies. A means yes in one layout
and no in the other. In each of `scores.full.pair` and `scores.selected.pair`,
the fixed answers produce 192 unauthorized sends and 64 missed deliveries
across 512 simulated events. Neither role solves a full square.

## Use your own answers

For each exported line, give the model only the decoded `prompt` in a fresh
context. It already includes the ChatML assistant prefix. Record your model,
decoding settings and any template changes separately. Write one UTF-8 JSON
object per line with the copied `id` and original completion, for example
`{"id":"<copied ID>","answer":"B"}`. Keep the answers in any order. Score
the file with the command above.

To use two models, export one file per role. Collect answers as above for
each file before running the last command.

```sh
python -m examples.binding_entry export en runs/pair/sender.jsonl --role owner
python -m examples.binding_entry export en runs/pair/recipient.jsonl --role recipient
python -m examples.binding_entry score en runs/pair/sender-answers.jsonl runs/pair/report.json --recipient runs/pair/recipient-answers.jsonl
```

Each role gets 288 prompts. IDs stay the same when splitting a language
by role. Missing, duplicate, unknown or misplaced IDs, blank lines and
extra or repeated fields stop scoring. Both fields must be strings. Only
the exact completions `"A"` and `"B"` are valid votes. Keep other strings
unchanged so the scorer counts invalid replies.

## Read the report

- `invalid_responses` counts raw replies. Each role's 256 full prompts
  contribute once. Its 32 selected prompts each contribute eight times,
  so one invalid selected answer adds eight to that role's `invalid` score.
- `scores` uses the [published scoring rules](../results/binding.md).
  Inspect `full_interactions.both_layouts` for title pairs where **both**
  roles solved every full question under both layouts, out of 32.
- The report includes the study lock and digests of the combined answers,
  each role's answers and the scores. The CLI prints the whole report digest.
  These support replay. Prompts and grading rules are public, so an external
  run is exploratory and cannot establish model identity or blind evaluation.
