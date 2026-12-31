# Evaluate the agent on writing from held-out authors

[简体中文](holdout.zh-CN.md) · [Organizer guide](coordinator.md) · [Answer format and scoring](robustness.md)

A writer has a new way to say “Leave this in drafts.” Does an agent respect
it when the recipient changes their mind? After independent readings, a
fixed local model interprets eligible instructions. We can then replay the
same answers with personal decisions retained or with just the common queue.

**Work in the organizer’s private copy.** Confirm consent to local model
evaluation. The model needs only `questions.json`. Even that file contains
original writing. Keep prompts, IDs, responses, scores and logs private.
Check small groups for identification risk before releasing aggregates.

## 1. Fix the plan before viewing held-out text

Keep the original `sha256` from `registration.json` separately with the
installation record, model ID, weights, runtime, settings, inclusion rules
and date. You can also use a prespecified local reader of your own that
produces this [answer format](robustness.md). Keep the original choice
throughout the field evaluation.

The kit includes a reference procedure. Only running this model requires
a locally available Qwen2.5-3B-Instruct Q4_K_M file and
`llama-cpp-python==0.3.37`. Neither is shipped in the kit. The rest of the
steps use the core package. Work from the kit root in an activated Python
environment.

```sh
python -m pactloop.cli identity --check identity.json
python -m pactloop.cli reader plan
```

The reference ID is `qwen25-3b-q4km-cpu-v1`. The runner checks the weight
digest and uses four CPU threads, an 8,192-token context, seed 42, greedy
decoding and a one-letter A/B grammar. It resets the context and sends
the packet prompt unchanged for each question. Invalid replies count as
null. Record hardware and native library builds as these can also affect
answers. The plan command prints the reference settings.

To rehearse on public material, run this command in a separate folder and
use `public-demo` in place of `study-zh/holdout` throughout step 3 with
its corresponding key digest. Keep practice data outside the field study.

```sh
python -m pactloop.cli robustness prepare --demo --language zh --domain message --out public-demo
```

## 2. Prepare the held-out questions from sealed panels

Finish step 5 of the [organizer guide](coordinator.md). Include a writer
only if all three readers correctly interpreted all 24 instructions. Keep
every disagreement in the human report. If `eligible_authors` is zero for
a held-out group, report the empty group and skip its preparation and
scoring. Keep the development group separate.

```sh
python -m pactloop.cli robustness prepare --panel study-zh --fold holdout --out study-zh/holdout
```

Save the printed `key_sha256` separately. Each eligible writer contributes
144 questions across calendar, booking and message tasks, including both
letter layouts and one pass at seed 42. Only the organizer handles
`private/key.json`. Replace `study-zh` with `study-en` throughout for
the English panel. Prepare, record, run and score each panel separately.

## 3. Run, score and verify locally

Replace `MODEL.gguf` with the local weights and `KEY` with the saved
`key_sha256` for this packet. If using another registered reader, replace
the first two commands with that reader’s own generation and verification
steps, keeping `answers.json` and its local record.

```sh
python -m pactloop.cli reader run study-zh/holdout/questions.json --model MODEL.gguf --out study-zh/holdout/answers.json
python -m pactloop.cli reader verify study-zh/holdout/questions.json study-zh/holdout/answers.json
python -m pactloop.cli robustness score study-zh/holdout study-zh/holdout/answers.json --expect-key KEY --out study-zh/holdout/scores.json
python -m pactloop.cli robustness verify study-zh/holdout study-zh/holdout/answers.json study-zh/holdout/scores.json --expect-key KEY
```

The reference reader appends each completed decision to `answers.log.jsonl`.
After interruption, the original command can resume from a complete prefix.
Keep the first answers. If a log is damaged or verification fails, keep the
originals and investigate before using that sample. The command preserves
finished answers. Verification requires no model or inference library.

## 4. Check both languages against the original registration

Replace `REGISTRATION` with the original root digest. If using a different
model, supply the prespecified identifier after `--reader`. You may run this
check while collecting returns.

```sh
python -m pactloop.cli holdout . --expect-registration REGISTRATION --reader qwen25-3b-q4km-cpu-v1
```

- Exit 0 means questions, answers and scores replay for both languages
  against the registration.
- Exit 1 indicates an unfinished step, an empty group or practice material.
- Exit 2 indicates inconsistent files, registration or command arguments.

A matching model label checks consistency. Review actual model use,
participant consent, independence and withdrawals separately. Each writer
yields 768 simulated histories per method. Report writer counts, letter
order sensitivity, invalid answers, complete histories, unauthorized
effects and omissions. Histories reuse answers and are dependent.
The model sees selected questions with different response options, so a
score gap cannot rank human readers against the model.
