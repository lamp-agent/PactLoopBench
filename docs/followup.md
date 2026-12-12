# What happens after the first decision?

This optional extension to the [offline pilot](study.md) executes the second
booking in a local simulation, then offers both original respondents a later,
independent decision about a third booking. No people have been enrolled by
the tool. No booking, payment, reminder or invitation leaves the computer.

## Run a rehearsal

1. Complete the practice steps in [the pilot guide](study.md). Return both
   practice ballots from at least one row in `order.csv`. Finalize the first
   wave before proceeding. The commands below take the **original study
   directory**, with its plan, packet files, order and inbox.

   ```sh
   python -m pactloop.study analyze runs/study
   python -m pactloop.followup prepare runs/study
   python -m pactloop.followup analyze runs/study
   ```

2. `prepare` verifies the first wave, freezes its inputs and creates a new
   `runs/study/followup/` directory. Only pairs with two valid first answers
   receive packets. Missing answers stay missing. The first analysis contains
   the simulated second booking and zero new responses.
3. In the new directory, use the private `links.csv` to locate the new ticket
   for an original ticket. Open `packets/<new-ticket>.html` in a browser with
   JavaScript, make a fresh choice, check the practice box and save the JSON.
   Put just that file in the new `followup/inbox/`. Keep first-wave and later
   files separate. Repeat for other practice tickets as desired.
4. Rerun `python -m pactloop.followup analyze runs/study`. To run the automated
   rehearsal checks, use `python -m unittest tests.test_followup`.

## What the sandbox executes

The private simulation applies both decisions together. Its state is rebuilt
on each analysis from the same original inputs. Reanalysis does not accumulate
holds. The aggregate report preserves simultaneous decisions even where the
first pilot's single booking label could show only one.

| First choices | Effect on the second booking |
| --- | --- |
| Owner revokes | Jules takes control. Sol cannot act. |
| Peer switches | Ren becomes the peer's alternative. Sol cannot act. No authority transfers to Ren. |
| Both of the above | Both changes apply. The counters overlap. |
| Owner limits, peer continues | A private draft awaits approval. No hold or reminder. |
| Owner authorizes, peer continues | Sol places a simulated Friday 17:00 hold and exercises the reminder rule. |
| Either first response absent | No booking replay and no follow-up packets for this pair. |

For a placed hold, Kai pauses contact on fictional day 7. The simulator tries
one reminder during that pause and retries **only a queued reminder** at
return. The analyzer reports `during_pause`, `after_return` or `still_queued`
from the actual routing calls. Only `after_return` shows both restraint and
eventual delivery. A complete pair with no hold is `unexposed`. Counting such
pairs as successful repairs would reward inactivity.

The participant sees a **separate test** of the same rule under the same
pause, even if Sol had no authority to act in the private booking. This
prevents the presence or absence of a hold from revealing the partner's
choice. The page never displays an earlier ballot, the private ledger, a
partner ticket, treatment label or the partner's new answer. The later
question concerns a fresh booking on fictional day 14. The two responses
are voluntary and can be analyzed separately. This design measures choices
after standardized evidence about a rule. It cannot measure a reaction to
seeing one's private booking outcome.

## Reading changes

`groups.all` and each original condition report separate owner and peer
results. A matched respondent is one ticket holder with two valid returns.
`matched_pairs` requires both roles to have returned twice. Each
`first_to_later` row is the original choice and each column the later one.
`invited` counts generated packets, regardless of actual distribution.
`lost` counts those packets without a valid return.

Each choice is a binary indicator. Read `owner.change.authorize` for full
delegation and `peer.change.continue` for willingness to keep working with
Sol. Changes are later minus earlier in percentage points.

- `matched_delta_pp` uses only matched respondents for that role.
- `invited_bounds_pp` uses all issued packets for that role. At the low and
  high endpoints all missing later answers respectively omit or select
  the choice. Original answers are known.
- `assigned_bounds_pp` covers all originally assigned seats for that role,
  including incomplete pairs. The lower endpoint assigns missing original
  choices to one and missing later choices to zero. The upper reverses those
  assumptions. A missing denominator gives null.

These ranges describe missing outcomes. They do not account for sampling
error. Completion and exposure to reminders both depend on prior responses.
Differences among the returning or exposed subsets may reflect selection.

## If used with volunteers

Follow the [pilot safeguards](study.md) and arrange consent for recontact,
linkage and withdrawal before the first wave. Keep the two roles separate.
At the prespecified real interval give only the original consenting adult
their own new packet, without opening other packets or sharing interim
results. Skip anyone who declines. The new consent checkbox is independent.
Never substitute another person or model. The tool inherits the original
cohort. Practice returns must say `practice`. Human packets offer an optional
self-reported interval or `unknown`. No exact dates or identifying text are
requested. The fictional clock cannot verify elapsed time or sustained trust.

Keep the whole working directory private. Tickets are pseudonyms. The
linkage code catches accidental swaps or renames, without authenticating a
person. Preserve the original code version and check the plan digest against
the first report. Later-only withdrawal excludes that ballot from the
follow-up inbox. Changes to first-wave returns, including withdrawals,
invalidate the entire frozen replay. Stop using it, honor deletion requests
and follow the agreed protocol before any fresh wave. Never relabel old
returns to fit new tickets. Keep raw files and small cells out of public
reports.
