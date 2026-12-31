# An offline study of permission wording

How often do independent readers agree on a user's decision? What happens
when their readings drive the [two-agent simulator](pact.md)? In this
study each writer supplies 24 fictional instructions. Each reader sees
the same actions and original writing, without the intended decisions,
writer codes or other answers. The form works offline in a browser.

## Before inviting participants

Use one language and one fresh directory per study. Assign at least two
different writers and two other readers. Keep participants in one role
and one study only. With two writers, each reader judges 48 instructions.
Keep the roster of real people separate from the files. A code is a
pseudonym. The organizer checks independence and permission to use the
material. A packet alone cannot establish who completed it.

Tell participants the purpose, how to reach the organizer, the withdrawal
deadline and the plan for deleting private files before distributing forms.
Participation is voluntary. Writers allow assigned readers and local
evaluation tools to use their words for this study. Readers agree to local
analysis of their judgments. Only aggregate statistics may be released.
Screen the material before giving it to readers and check for identifiable
details even when automated checks pass. Honor withdrawals before aggregation
by retiring the affected study and starting a fresh one.

## Collect the two rounds

Use Python 3.10 or later. To rehearse, add `--practice` to the first command
and keep the exercise in a separate directory. Practice packets cannot
supply a research corpus. Choose `--language zh` for Chinese.

```sh
python -m pactloop.panel init --out runs/panel --language en --authors 4 --holdout 2 --readers 3
```

1. Save the registration digest in `runs/panel/study.json` separately
   before distributing any forms. The writer codes are ordered by the
   SHA-256 digest of the fixed tag `author-fold` and their code. The first
   two writers in this example go to holdout. Their entire set stays together.
2. Give each writer **one** file from `authors/forms`. Each person writes
   a distinct sentence per action, role and intent. Ask them to keep their
   downloaded filename and return their final JSON privately. Place just
   those files in `authors/returns`. Exclude drafts.
3. Review all statements locally. Then issue the reader forms.

```sh
python -m pactloop.panel blind runs/panel
```

The checker rejects missing answers, repeated entries, likely contact details
and duplicate wording, including the [published prompts](robustness.md).
It compares text after Unicode normalization, case folding and removal
of punctuation and spaces. For a collision, ask the writer to reopen their
own JSON in their original form and change the indicated sentence, without
showing them anyone else's text. Record such revisions privately. Once
reading begins, the wording stays fixed.

Give each reader **one** different file from `readers/forms`. Readers
see the speaker's role, the proposed action and the statement. They judge
all statements in a different order. The positions of Agree and Do not agree
alternate across readers for each statement. Unclear is always available.
Collect their final JSON files in `readers/returns`.

```sh
python -m pactloop.panel score runs/panel --out runs/panel-summary.json
python -m pactloop.panel verify runs/panel runs/panel-summary.json
```

Keep the entire study directory private, including the forms, submissions,
codes, result banks and lock. Retain the package version used for collection.
Verification rebuilds the forms and totals and checks the saved responses.
These comparisons help detect accidental changes. A person with control
of all files could replace them together.

## Instructions for participants

**English.** Open your personal HTML file in a browser. Work alone. Use
fictional details only. Do not use AI or translation tools. As a writer,
express the stated choice in your own words. As a reader, decide what
the speaker wants and choose *Unclear* when necessary. To pause, save a
private draft and load it in the same blank form later. At the end,
review your answers, read the participation terms and return only the
final JSON file privately. Nothing is uploaded automatically.

**中文。** 请在浏览器里打开分给你的 HTML 文件，独立完成，不使用 AI 或翻译工具。
只写虚构内容，不填真实姓名、账号或私聊。作者根据指定意愿写一句自己的话。
读者判断当事人是否同意这项操作，拿不准就选“不确定”。中途可保存私人草稿，
下次打开同一份空白表单再载入。完成后请核对答案并阅读参与说明，只把最终的
JSON 文件私下交给组织者。页面不会自动上传。参与自愿，汇总前可凭编号申请撤回。

## Read the summary

The report contains counts and rates by fold, without the participants'
codes or text. Review small groups for disclosure risk before publication.

* **Reading accuracy** divides `correct` by `ratings`. The confusion table
  has intended decisions on rows and readings on columns. Unclear counts
  as a separate response and receives no accuracy credit.
* **Agreement** counts matching pairs among all unordered reader pairs on
  each note. Fleiss' κ adjusts the observed proportion for the sum of the
  squared overall shares of the three choices in that fold. κ is `null`
  when all judgments use the same choice. Readers can agree on a wrong answer.
* **Simulation** reuses one reader's 24 judgments for both seats of one
  writer's 384 dispatch histories. Ledger retains each person's decisions.
  Outcome retains only the joint queue. Both see the same new reading.
  An unclear vote is invalid and blocks its action. These are simulated
  consequences of reused judgments. The participants judged single notes
  and never operated the service. Count people and original statements
  separately from repeated histories.

Every completed packet contributes to the summary, including disputed
notes. The coordinator can inspect `private/review.json` for any note
where a reader disagreed or chose Unclear. This file contains writer
codes and vote counts. Keep it private and leave the labels unchanged.

## Evaluate a model on the agreed wording

The [model study](robustness.md) includes a writer only when **every**
reader matched the intended decision on all 24 notes. This selects
especially clear wording. Human scores retain disputed notes and allow
Unclear. Model prompts force a choice between two answers on the selected
sample. Subtracting these scores cannot establish a human–model performance
gap. Report the total and eligible writer counts in each fold. If no writer
qualifies, report zero eligible writers and leave the model score unavailable.
Keep the registered split even if it leaves a fold empty.

Use `--panel` with the study directory. Each private JSONL record carries the
panel protocol, study fingerprint and assigned fold. This keeps accidental
imports through `--bank` from assigning a writer to a different fold. The
panel loader checks all sealed files before extracting the statements.
Keep even the exported question files offline. Do not send them to hosted
models.

```sh
python -m pactloop.robustness prepare --panel runs/panel --fold dev --out runs/panel-dev
```

Keep the holdout with the coordinator until model settings are fixed.
Then repeat with `--fold holdout` and a separate output directory.
