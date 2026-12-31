# Coordinating the offline permissions study

[简体中文](coordinator.zh-CN.md)

**Keep this kit with the coordinator.** Each participant receives one HTML
file and a study notice. They need a browser only. This guide uses
`study-en`. For the Chinese study use `study-zh` and separate people,
files and registration records. Keep the two reports at `study-en/report.json`
and `study-zh/report.json`.

| Per language | Who takes part | What each person does |
|---|---|---|
| Writing | 4 writers | Write 24 fictional instructions in their own words |
| Blind reading | 3 other people | Judge all 96 statements independently |

The tool reserves two whole writers for development and two for holdout
before any writing. A person takes one role in one language only. Both
studies together need 14 different people. The blank forms document a plan.
They contain no participant evidence.

## 1. Complete the notice before inviting anyone

Replace every bracketed field below. Give people the details before they
decide. Keep the contact list and the code-to-person record separate from
the study files. Record who accepted which notice, the issue date and the
private return channel. Never add names or contact details to a form.

> [Organizer and private contact] is studying how people understand
> permission to reschedule events, change reservations and deliver drafts.
> You are invited as [role, task size and time estimate]. Participation is
> voluntary. Work alone with fictional details and without AI or translation
> tools. Assigned readers see the writers’ words. [Named study staff] review
> the returns and may run local evaluations. Only reviewed aggregate counts
> may be published. Return the final file via [private channel] by [date,
> time and zone]. To stop, close the form. To withdraw after returning it,
> send your code to [contact] before aggregation on [date, time and zone].
> [Explain what can still be withdrawn after aggregation.] Files stay in
> [private location, who can access it]. [Responsible person] will delete
> [contact records, forms, responses, exports and backups] on [schedule].
> Please [describe how to agree or decline]. Check the two boxes in the
> form only if you agree and both statements are true.

Schedule scoring after the withdrawal window closes. Tell participants
how to dispose of the HTML, local drafts and downloads. A checked box
records a declaration. The coordinator must also confirm each person
and their independent role.

## 2. Check the package and record the assignment

Unpack the kit into a private local folder. Open PowerShell in the folder
that contains the wheel, `docs`, `registration.json`, `study-en`, `study-zh`
and `trial`. The coordinator needs Python 3.10 or later. Install the bundled
package offline once.

```powershell
python -m venv .panel-env
$py = ".\.panel-env\Scripts\python.exe"
& $py -m pip install --no-index --no-deps --find-links . pactloopbench
& $py -m pactloop.cli identity --check identity.json
& $py -m pactloop.cli fieldwork .
& $py -m pactloop.panel status study-en
```

In a new PowerShell window return to the kit and repeat the second line.
On macOS or Linux, create the environment with `python3 -m venv .panel-env`,
activate it with `. .panel-env/bin/activate`, then replace `& $py` with
`python` in the install and study commands.

Copy the root `registration.json` to a separate private location before
inviting anyone. Keep its own `sha256` as the reference for the kit. This
file binds the two language registrations and the independent team trial.
For newly built kits, check that `distribution` reads `verified` before
sharing copies. Keep all three numbered archives in `packets/` and the
original wheel in place. In older kits with `unsealed` attachments,
check these files against the original ZIP separately.
The next check is for one language only.

Expect `field en | authors 0/4 | holdout 2 | readers 0/3 | stage authors`.
Keep the second line, the registration digest, in a separate dated record
with the package version. Before each handoff, run `status` again and
compare this line to the saved copy. For automatic comparison append
`--expect-registration` and that language's saved digest to the `status`
command. Stop if the digests differ.
The registration stays fixed while the counts change. Keep the original
package and forms intact. Never rerun `init` on a supplied study.

`status` checks the current forms and any returns received so far. It
neither issues new assignments nor scores participants.

| Stage | Coordinator's next step |
|---|---|
| `authors` | Collect the missing writer files. |
| `review` | Privately inspect the wording before issuing the reader forms. |
| `readers` | Collect the remaining independent readings. |
| `score` | Confirm withdrawals and consent before producing a report. |
| `verify` | Recompute the saved report. |

**Rehearsals** use their own kit. If START says PRACTICE, use the existing
`study-en` and `study-zh` folders and skip the next command.
To rehearse one language separately, create a new folder as below.
Replace `study-en` with `practice-en` in the panel commands and keep its
report there. This extra folder is outside the combined fieldwork check.
Never put rehearsal files,
automated answers or substitutes for missing participants into the field study.

```powershell
& $py -m pactloop.panel init --practice --language en --authors 4 --readers 3 --holdout 2 --out practice-en
```

## 3. Collect the writing and check it privately

1. Give each writer a different HTML file from `study-en/authors/forms`.
   Each sentence should name the action and express the assigned choice.
   Avoid personal details, reused text and real conversations.
2. The participant opens the saved form locally. To pause, use *Save a
   draft or open earlier answers*. Open that draft in the same blank HTML
   to resume. After the final question choose *Review*, check both
   declarations if true and choose *Save JSON*. The participant returns
   only the final file privately. Saving never sends it automatically.
3. Put the four final files in `study-en/authors/returns`. Create this
   folder if the archive skipped it. Each JSON filename must have the
   same code as the assigned HTML. Keep drafts, extra copies and files
   with download suffixes outside this directory. Confirm the correct
   final file with the writer if several copies exist.
4. Run `status` during collection. At `stage review`, inspect all 96
   sentences privately for names, contact details and identifiable events.
   Automated filters are incomplete. For a flagged duplicate or contact
   detail, ask the writer to load their own final JSON in the original
   form and revise the indicated item. Keep a private revision log.
   Do not suggest an answer, reveal another person's text or edit replies.

## 4. Issue the blinded reading forms once

```powershell
& $py -m pactloop.panel blind study-en
& $py -m pactloop.panel status study-en
```

At `stage readers`, freeze the writer submissions. Give each new reader
one different file from `study-en/readers/forms`. Readers see the speaker's
role, proposed action and original sentence. The writer's identity, intended
choice and other judgments stay hidden. Readers choose *Agree*, *Do not
agree* or *Unclear* for the speaker. The button order can change. Encourage
breaks and private drafts. Use the same review and save steps as above.

Collect one final JSON per reader in `study-en/readers/returns`.
At `stage score`, confirm 4/4 and 3/3 returns and close the withdrawal
window as announced. A missing or mismatched return stops the study.
Ask the assigned person for their own correct file. Never fill a gap.

**Withdrawal before aggregation.** Stop the affected study. Withhold the
results. If reading forms circulated, ask recipients to remove their copies,
including drafts. Honor the announced deletion arrangements for all related
files. To restart, use a newly registered kit in a new folder with new codes
and independent participants. Never swap a new study into the original
registered folder or reuse distributed forms or answers.

## 5. Seal, verify and report

```powershell
& $py -m pactloop.panel score study-en --out study-en/report.json
& $py -m pactloop.panel verify study-en study-en/report.json
```

Leave this report in place. If it already exists, run the second command
only. On the first run, check that both commands succeed and print the
same report digest. Store it separately from the registration digest.
After scoring, `stage verify` points to the next check. Run `verify` to
rebuild the scores and check the saved lock. On a mismatch stop publication,
preserve the original records privately and investigate with the same package.

* Expect two groups of 48 statements and 144 judgments each. For each
  group report the language, writers, readers, judgments, correct readings,
  Unclear responses and reader agreement. Keep disputed items in this count.
  Report a missing κ as undefined. The service paths under `simulation`
  reuse judgments. They count simulated consequences, never additional people.
* The [held-out evaluation](holdout.md) admits a writer only when all three
  readers matched every intended choice. Report `eligible_authors` per group.
  Zero eligible writers means no model score for that group. Keep holdout
  sealed until the model settings are fixed. Use `--panel` with the study
  directory. The selected model sample and response choices differ from
  the human exercise, so their score difference cannot rank people and models.
* Review small groups for disclosure risk. Release only approved aggregate
  figures. Keep the kit, coded forms, responses, private review, study files,
  logs and exported prompts off public repositories and hosted services.
  Follow the recorded retention and deletion plan.

## 6. Check the whole kit

Keep the [independent team receipts](teams.md) in `trial/returns`.
The language studies and team trial have separate assignments. Run the
first command whenever you want to check progress. The second additionally
checks whether all numerical thresholds have been reached.

```powershell
& $py -m pactloop.cli fieldwork .
& $py -m pactloop.cli fieldwork . --require-counts
```

To check the original kit, add `--expect-registration` followed by the
**root** digest saved in step 2. The default exit code 0 means the files
received so far passed validation. Code 2 means a file or invocation is
invalid. With `--require-counts`, code 1 means the files are valid but the
required counts are still short. Check the exit code with `$LASTEXITCODE`
immediately after running the command in PowerShell.

Review `holdout_available` separately for each language. A complete set
of valid returns can still have no model-eligible holdout writer. Even
when `field_counts_met` is true, check consent, independence and
eligibility against your private records before reporting.
