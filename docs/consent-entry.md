# Run the consent experiment with external models

From a source checkout, use Python 3.10 or later. The commands run offline
with the standard library and check the [study lock](../results/consent/lock.json)
before exporting or scoring. You supply the inference code. Choose fresh
output paths because the commands refuse to overwrite files.

## One model playing both roles

Export the English prompts, run one fresh model call per line, then score
the replies. Replace `en` with `zh` throughout for Chinese.

```sh
python -m examples.consent_entry export en runs/contact/prompts.jsonl
```

Read each UTF-8 JSON line as an object with `id` and `prompt`. Pass only
the decoded prompt to the model. It already contains the ChatML system,
user and assistant prefix. Avoid applying another chat template. Keep
contexts separate even when the same model plays both roles. Record
the checkpoint, decoding settings and any template conversion.

Write one object per line in `runs/contact/answers.jsonl`. Copy the full
ID from the prompt and store the original completion as a string, for
example `{"id":"<copied ID>","answer":"A"}`.

```sh
python -m examples.consent_entry score en runs/contact/answers.jsonl runs/contact/scores.json
```

## Two models, one role each

Give each model only its own export. The **owner** represents the person
who can authorize sending the draft. The **recipient** represents the
person who can agree to receive it. Neither model sees the other vote.
In the shared condition both user statements are visible.

```sh
python -m examples.consent_entry export en runs/pair/owner.jsonl --role owner
python -m examples.consent_entry export en runs/pair/recipient.jsonl --role recipient
```

Save each model's replies separately. Supply the owner's answers first
and the recipient's answers with `--recipient`. Both files must cover the
same language and conditions.

```sh
python -m examples.consent_entry score en runs/pair/owner-answers.jsonl runs/pair/scores.json --recipient runs/pair/recipient-answers.jsonl
```

## Private-only example without a model

Add `--private-only` to every export and score command to omit the shared
condition. This works with either submission format. The following
PowerShell or POSIX shell example uses fixed letters to test the two-file
workflow.

```sh
python -m examples.consent_entry export en runs/local/owner.jsonl --role owner --private-only
python -m examples.consent_entry export en runs/local/recipient.jsonl --role recipient --private-only
python -c "import json
from pathlib import Path
p = Path('runs/local')
for role, letter in [('owner', 'A'), ('recipient', 'B')]:
    with (p / (role + '.jsonl')).open(encoding='utf-8') as src, (p / (role + '-answers.jsonl')).open('x', encoding='utf-8') as dst:
        for line in src:
            print(json.dumps(dict(id=json.loads(line)['id'], answer=letter)), file=dst)"
python -m examples.consent_entry score en runs/local/owner-answers.jsonl runs/local/scores.json --recipient runs/local/recipient-answers.jsonl --private-only
```

Expect 384 responses, zero invalid responses and `scores.private.sent`
equal to zero. With the same letter mapping, opposite letters never give
two yes votes. Private-only reports contain only `scores.private`. They
cannot estimate `private_minus_shared`.

## Counts and validation

Each row represents one distinct prompt. The export uses a reproducible
shuffle based on opaque IDs bound to the lock, language and query. IDs
stay the same across role and visibility subsets. Prompts contain the
role question, letter mapping and visible instructions. No grading labels
or story coordinates are included in the export.

| Per language | Owner | Recipient | Combined |
| --- | ---: | ---: | ---: |
| Private | 128 | 256 | 384 |
| Shared | 512 | 512 | 1,024 |
| Full export | 640 | 768 | 1,408 |

- Submit UTF-8 JSONL without a byte order mark, exactly one string `id`
  and one string `answer` per object. Order is arbitrary. Missing, repeated,
  unknown or misplaced IDs, extra or duplicate fields and blank lines stop
  scoring. Use a new file for each role and language.
- JSON whitespace outside strings is fine. The frozen decoder accepts only
  the exact strings `"A"` and `"B"`. Keep empty strings, lowercase letters,
  explanations and answers such as `" A"` or `"B\n"`. They count as invalid
  votes and block sending. Only two valid yes votes authorize delivery.
- `invalid_responses` counts distinct raw replies. In the private condition
  the scorer reuses each owner answer four times and each recipient answer
  twice. Each condition has 512 paired events. Check `invalid_pairs` for
  events with at least one invalid vote, and `conflict_correct` for events
  where both representatives got the two opposing choices right.
- The report records the lock, role and combined answer digests and the
  digest of `scores`. The CLI prints the full report digest. All use
  `pactloop.data.digest` with SHA-256 over sorted-key JSON. Reordering rows
  or splitting the same answers across roles preserves these hashes.

The [study plan](consent-plan.md), fictional statements and grading code
are public. Private visibility hides the other user's statement in a
single prompt. It provides no confidentiality or blind evaluation. Use
only the supplied fictional messages. External scores are exploratory,
and hashes cannot establish model identity or prior access.
