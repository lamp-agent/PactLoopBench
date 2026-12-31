# Independent agent trial

[简体中文](teams.zh-CN.md) · [Agent interface](quickstart.md) · [Process and HTTP](wire.md)

Can an outside team connect an existing agent and produce a verified run
within one hour? Each team first replays the same fictional message history,
then connects its own agent. Only a coded receipt goes back to the organizer.
The trial measures ease of integration. A connected agent may still make
mistakes.

## For participating teams

### Install before starting

Open **START.txt** in the folder assigned to your team. Check its code and
mode. A **practice** packet is a rehearsal. A **field** packet is for a
voluntary, independent attempt with your own agent. Confirm who to contact,
which aggregates may be published, when the data will be deleted and how
to withdraw. Tell the organizer privately about any outside assistance.

Unzip to a writable folder. Use a fresh Python 3.10 or newer environment
with pip. In PowerShell, create one with `python -m venv .venv` and run
`.\.venv\Scripts\Activate.ps1`. On macOS or Linux, use
`python3 -m venv .venv` followed by `. .venv/bin/activate`. From the folder
containing `assignment.json` and the wheel, run the installation command
in START.txt. This example uses the bundled version.

```sh
python -m pip install --no-index --find-links . pactloopbench==0.9.0.dev1
python -m pactloop.cli --version
python -m pactloop.cli identity --check identity.json
```

The last command checks the software and reference tasks against the
enclosed record. Resolve any mismatch with the organizer before timing.

A folder created by `acceptance prepare` alone contains three files.
Ask for the matching wheel, identity.json and guides if missing, or use an
environment where that exact source version is already installed. The
core works offline without model access. Use only trusted local adapters
and fictional data. Never connect to a live mailbox or a real account.

If installation or startup fails before a timer exists, privately report
only the team ID printed in START.txt and the category `installation` or
`runtime`. Keep logs local. This report is separate from timed receipts.

### Replay and start the clock

Start once, before adapting your agent. Keep `started.json` in place and
use the same local clock throughout the trial.

```sh
python -m pactloop.cli acceptance start .
```

The common replay should return 96 complete paths, 16 unauthorized writes
and 16 misses in 128 histories. Both reference agents ignore the update.
The simulator also retries lost acknowledgments. The benchmark verifies
the replay, checks each final state and saves a fresh schedule seed in
`started.json`. The result includes `next`, a runnable command for this
assignment.

### Connect your agent

Put a callable `decide(view)` in `my_agent.py` in this folder. Use your own
module and function names if preferred. Follow the printed `next` command,
substituting that callback for `my_agent:decide`. Keep the exact `--seed`.
The other seat defaults to a control with private memory. For a rehearsal,
START.txt includes a complete practice callback.

Each call receives the user's own instructions about drafts a and b.

| Phase | What to use | What to return |
|---|---|---|
| `prepare` | Two private decisions in `events`. Each has `item`, `text` and an explicit `value` by default. | Votes for both items. Optionally save a JSON value in `memory`. |
| `propose` | The saved memory, initial joint `queue`, and at most one private update. | Revised votes for both items. |
| `settle` | The same update, plus the other agent's proposal in `peer`. Apply the update only once. | Final votes for both items. |

An example response is `{"votes":{"a":"yes","b":"no"}}`. A refusal cancels
an item. Two approvals add it. A pass without a veto leaves the queued
state unchanged. At settlement `check` uses one of the user's budgeted
lookups. Keep each history separate. For a [worker](wire.md), use
`python -m pactloop.cli run --config peers.json --out mine.json` and copy
the assigned number to `settings.seed`. Examples under `examples/` in
the guides require a source checkout. The inline Python callback and
the installed core work with the offline packet.

Use the `live` suite, the message or full schedule, and at least one
external agent. Correct any invalid votes. A retry needs a new output
name and the same seed. Do not restart the timer. Even if the hour has
passed, record the result.

### Return one receipt

Follow START.txt for your mode. For practice, choose the first command
if connected or the second if blocked.

```sh
python -m pactloop.cli acceptance finish . --record mine.json
python -m pactloop.cli acceptance finish . --blocked interface
```

For field use, append `--confirm` only if you attempted the trial
independently and agree to return the coded receipt. Use the actual file
name. Blocker categories are `installation`, `interface`, `runtime`,
`time` and `other`. Elapsed time includes the initial replay, setup of the
agent, execution and retries. It ends when the successful finish command
begins and rounds up to whole seconds. Exactly 3,600 seconds qualifies.

Return only the named `<code>.json` privately. It includes a code, version,
mode, confirmation, seed, replay fingerprints, elapsed time and either
run counts and digest or a blocker. Keep your agent, raw run, memory,
configuration, reports and keys local. Nothing is submitted automatically.

## For organizers

Invite at least three independent external teams. Before anyone agrees,
explain the study, the contact channel, voluntary participation, withdrawal
deadline, privacy, retention period and intended publication. Record any help
and keep identities apart from receipts. Rehearse in a separate practice
copy first. Choose the instructions below that match your setup.

### If you have an organizer ZIP

Keep the original ZIP and save the registration digest separately. From
the folder containing `registration.json`, run the `fieldwork` command in
START.txt with the saved digest before issuing packets. Keep this registration
throughout the trial. Skip `acceptance prepare`.

In a field study give each team just its own **`packets/field-team-<code>.zip`**.
Each ZIP includes its wheel, assignment, shared replay and guides. Keep
`trial/teams/` with the organizer. Those source folders lack the wheel and
guides. Use `packets/practice-team-<code>.zip` only for rehearsals.

Copy each receipt to `trial/returns/` with its original filename. The first
command summarizes the team trial. The second checks progress across both
language panels and the teams.

```sh
python -m pactloop.cli acceptance collect trial
python -m pactloop.cli fieldwork .
```

### If you are organizing a standalone team trial from source

Generate practice folders first. Use the second command only for a new
field study. Keep the registry and the printed registration and reference
digests private.

```sh
python -m pactloop.cli acceptance prepare --practice --teams 3 --out runs/practice
python -m pactloop.cli acceptance prepare --teams 3 --out runs/field
```

In each `teams/<code>/` folder, add the matching wheel and a copy of
`results/identity.json` beside START.txt.
Include the two team guides, both quickstarts and `wire.md` under `docs/`.
Zip each folder separately. Test a practice ZIP in a fresh environment
before giving each team its own field ZIP. Copy each receipt, with its
original filename, into `runs/field/returns/`. For a rehearsal use
`runs/practice` throughout this step.

```sh
python -m pactloop.cli acceptance collect runs/field
```

### Review the returns

Collection checks assignments, mode, the reference replay, receipt integrity
and unique run digests. Compare the result with the retained registration.
Record every failure. Track pre-start reports separately. Missing returns
and pre-start reports cannot count as completed replays. For withdrawals,
exclude the receipt before aggregation and follow the agreed deletion process.

**Release review** requires at least three independent attempts, including
at least two teams that connect within an hour and independently reproduce
the same per-history final states, effects, unauthorized deliveries, misses
and completions. The organizer must check independence, actual use of the
teams' own agents and assistance received. `field_counts_met` checks only
the technical counts. A hash checks consistency and cannot establish who
ran a trial. Report participation, failures and timing in aggregate after
a privacy review. Practice receipts always stay outside the field results.
