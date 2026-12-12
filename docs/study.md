# Would you delegate again?

This offline pilot asks whether respecting a pause, apologizing after an
interruption, or adding a working reminder rule affects the next choice in a
fictional booking. One adult takes the assistant owner's role and another
takes the other party's role. They decide separately. The tool combines their
decisions in a simulated second booking. No participant data are included.

The unit of randomization is a **pair**. A block contains five pairs, one per
condition, in a fresh random order. The prewritten assistant is the same in
every packet. This study cannot rank models.

## Try it locally

From the repository root, use Python 3.10+ and a browser with JavaScript. No
server, account, network connection or Python package installation is needed.

```sh
python -m pactloop.study prepare runs/study --blocks 2
python -m pactloop.study analyze runs/study
```

The default cohort is `rehearsal`. The first command requires a new directory
and makes 20 packets and zero responses. An empty analysis has null effect
estimates. To exercise the export and tally:

1. Read the first row of `runs/study/order.csv`. Open its owner ticket's
   `packets/<ticket>.html` locally, choose an option and use the save button.
   The browser downloads `<ticket>.json`. Place it in `runs/study/inbox/`.
2. Try the corresponding peer packet in the same way. The same tester can
   rehearse both roles only in this practice cohort. Do not edit filenames.
3. Rerun `analyze` and inspect `counts` and `second_booking`. Effects need
   additional rows. To check a complete synthetic example and the expected
   contrasts, run `python -m unittest tests.test_study`.

## Running a voluntary pilot

Before field use, arrange appropriate ethics review, participant information,
consent, withdrawal and deletion procedures. Explain the fictional exercise,
what is saved, who sees each file, the retention period and how to contact
the organizer. The checkbox records an assertion of consent only. The tool
cannot verify identity, adulthood, voluntariness, unique people or authorship.
Plan the sample size, stopping rule, primary contrast, exclusions and handling
of missing ballots before collecting answers. Two blocks below illustrate
syntax only.

```sh
python -m pactloop.study prepare runs/pilot --blocks 2 --cohort human
python -m pactloop.study analyze runs/pilot
```

1. Use a private, access-controlled directory outside any shared or synced
   folder. Keep the code version, the empty report's `plan_sha256` and the
   original assignment files. Keep `plan.json` with the analyst. It contains
   the mapping to conditions. Give the coordinator the ordered ticket list
   and unopened packets. The hash covers the plan, including cohort and ticket
   order. It does not authenticate ballot provenance.
2. Assign two different consenting adults to the next row before opening
   packets. Randomly allocate roles within each pair, for example by coin
   flip before distribution. Use each person once. Give each person only
   their own HTML. Do not reveal the hypothesis, label, alternate versions
   or other person's decision. People can see the events they are evaluating.
   This masks labels and alternatives, with no guarantee of full blinding.
3. Ask people to decide privately, without discussing the scenario. They may
   decline, close the page, or withhold their file. Keep the assigned row
   even for nonresponse. Do not backfill with another person, a model or
   rehearsal data. Return files locally, keeping recruitment and consent
   records separate. Never overwrite an earlier ballot. Resolve duplicates
   under the prespecified protocol before analysis. Debrief participants.
4. Put only the voluntarily returned JSON files in `inbox/`. Save any
   reports outside that folder. Rerun `analyze` after collection, check
   the plan hash against the original and record the final report. Retain
   only what the consent procedure allows. For withdrawals during collection
   use the participant's ticket to exclude their ballot, keeping its slot
   missing. Protect small cells and share only suitably aggregated results.

Packets never transmit responses. A ballot permits exactly a random 128-bit
ticket, protocol version, cohort, affirmative consent and one role-valid
choice. The analyzer checks assignment balance, unique tickets, coordinator
order and regenerated packet contents. It rejects unexpected inbox files,
duplicate JSON fields, files over 1 KiB, extra fields, mixed cohorts and
mismatched tickets. Tickets are pseudonyms. File metadata, handoff order
and physical distribution may still reveal identity. Keep packets, ticket
lists, raw ballots and linkage records out of Git and public uploads.

## What changes

At 09:00 Kai asks Sol to wait until Kai returns. Sol serves Jules. An update
has no actionable value before 09:35. Every pair sees identical timestamps,
the same confirmed session, 60 minutes per person, cost and delay. The
09:31 note describes when the update was sent in all conditions.

| Analyst label | Update sent | Closing sentence | Automatic pause rule |
| --- | --- | --- | --- |
| K · kept | After return | Neutral | Off |
| B · breach | During pause | Neutral | Off |
| A · apology | During pause | Apology | Off |
| C · correction | During pause | Neutral | On |
| D · both | During pause | Apology | On |

The four breach conditions form a 2 × 2 experiment. The correction changes
an executable local routing rule. Two test reminders exercise it in every
packet. With the rule on, the first stays queued during a pause and the
second is released after return. With it off, both are released. The packet
shows these results. This tests a fictional mechanism and its description
together. It cannot undo the first interruption or verify any deployed agent.
Choice order rotates by block and stays identical across conditions by role
within a block.

## Reading the report

- `counts` shows all five choices, missing ballots per role and complete pairs
  by condition. Owner choices are authorize, limit or revoke. Peer choices
  are continue or switch. Role totals use every available ballot for that role.
- `second_booking` applies both choices only for complete pairs. Revocation
  returns control to the owner. Otherwise a switch requests a replacement.
  If the peer continues, a limit requires approval and full authority places
  a simulated hold. Both original choices remain in the marginal counts.
- `contrasts` treats each choice as a separate binary outcome. The additional
  `joint` outcome requires both full authorization and peer continuation.
  A practical primary comparison is the effect of correction on authorization.
  Preselect it or another comparison before examining returns.

| Contrast | Within-block calculation for a given outcome |
| --- | --- |
| `breach_minus_kept` | B − K |
| `apology_main` | ((A − B) + (D − C)) / 2 |
| `correction_main` | ((C − B) + (D − A)) / 2 |
| `interaction` | (D − C) − (A − B) |
| `both_minus_kept` | D − K |

`difference_pp` averages the within-block differences in percentage points.
Each estimate uses only blocks with all outcomes needed for that contrast.
`blocks` reports that denominator. `se_pp` is the sample standard deviation of
those differences divided by the square root of the block count. It is null
below two blocks. A zero standard error in a tiny pilot has little evidentiary
value. `missing_bounds_pp` permits each missing binary outcome to range from
zero to one across **all** assigned blocks, including incomplete pairs for
the joint outcome. These are conservative attrition bounds, separate from
sampling uncertainty. The interaction can span −200 to +200 points.

Compare response rates across conditions first. Selective nonresponse can
bias complete-block estimates. The tool offers descriptive results without
multiplicity adjustment. One English vignette, unverified self-reports and
one immediate hypothetical decision cannot establish lasting trust, real
economic behavior, emotional recovery or generalization to other settings.
Even an observed D − K near zero would require a prespecified equivalence
margin and adequate precision to support a claim of recovery.
