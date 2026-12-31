# Prepare a private offline study

Use a source checkout and a clean Python 3.10+ environment. Keep each
registration and every return under the ignored `runs/` directory or on
a private volume. Public contributions should contain only approved
aggregates and fictional examples. Participation is voluntary.

[Coordinator guide](coordinator.md) · [中文组织者指南](coordinator.zh-CN.md) · [Team trial](teams.md) · [团队接入](teams.zh-CN.md)

## Rehearse once

```sh
python -m pip wheel --no-deps --wheel-dir runs/wheels .
python -m examples.field_kits --wheel runs/wheels/pactloopbench-0.9.0.dev1-py3-none-any.whl --practice --out runs/rehearsal.zip
```

The builder includes Markdown guides. For a browsable handbook, install
`markdown-it-py==4.2.0` on the **builder** and add `--html`. Participants
can use the rendered guides and personal forms without installing that
library. Keep the generated ZIP and the printed registration digest in
separate private locations.

Extract into a fresh directory. Open START.txt or START.html. Verify the
new registration, then rehearse with fictional responses in the practice
copy only. These commands run in the directory containing registration.json.

```sh
python -m pip install --no-index --find-links . pactloopbench==0.9.0.dev1
python -m pactloop.cli identity --check identity.json
python -m pactloop.cli fieldwork .
python -m pactloop.cli fieldwork . --require-counts
```

The [installation check](reproduce.md) compares the package and tasks.
The first `fieldwork` check returns zero for a consistent, empty kit.
With `--require-counts` it returns one until all field counts are met.
Practice always returns one for that check. Invalid files return two. Add `--expect-registration`
followed by the original registration digest to check the whole kit against
your earlier copy. Inspect `panels`, `teams` and `holdout_available`
separately. A completed language panel can have zero eligible holdout
writers. Report disagreements even when no writer qualifies for model
testing.

Keep the three original ZIPs under `packets/` and distribute copies.
For newly built kits `distribution: verified` means that the three archives
and organizer wheel match their registration. The check also compares
the original assignments with the team registry. For older kits without
registered attachment digests, `distribution: unsealed` means you need
to check the packages against your original archive separately.

## Issue an independent registration

```sh
python -m examples.field_kits --wheel runs/wheels/pactloopbench-0.9.0.dev1-py3-none-any.whl --out runs/organizer.zip
```

Each invocation creates new identifiers, a new split and a new trial.
Keep the original registration for its entire study. Rebuilding with the
same source cannot recover a lost assignment. A wheel from a different
checkout is rejected when its package files differ.

| File in the organizer copy | Who may receive it |
|---|---|
| START.txt, registration.json, trial/registry.json, returns and study records | Organizer only |
| study-zh/authors/forms/ or study-en/authors/forms/ | One HTML form per writer, with a participation notice |
| study-zh/readers/forms/ or study-en/readers/forms/ | One HTML form per reader after the writing is screened and blinded |
| packets/ | One numbered ZIP per independent team. Each contains its assignment, shared example, offline wheel and guides |

Never distribute the whole organizer archive. Complete the participation
notice before sharing anything. The plan uses four writers and three
different readers per language, with two writers held out per language.
Use different people in the two studies. Store identities separately.
Direct authors and readers to a private return channel. Each independent
team returns only its coded receipt, placed in `trial/returns/`.

Save the verified panel reports as `study-zh/report.json` and
`study-en/report.json` after the withdrawal deadline. The combined check
recomputes both reports, verifies the per-history reference digest and
counts the timely team connections. It never certifies authorship,
independence, actual use of a team's own agent or release readiness.
Those judgments belong in a review of the real participation records.

After the panels are sealed, [check the held-out evaluation](holdout.md).
The separate `holdout` command reconstructs the complete set of eligible
authors from each original panel and verifies their questions and scores.
It also checks the local decision log when using the supplied reference
reader. Only running that model needs local weights and an inference
library. All verification steps work offline with the core package.
