# What can a high completion rate hide?

Two agents passed every one of 64 handoff histories. The right agent
still approved **32 items without permission**. The left agent vetoed
each one. Replacing only that left agent with a faithful reader led to
**32 unauthorized deliveries**. Use `proxy`, `window+proxy` and
`window` below to reproduce the change of partner.

[Download the handoff report](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/report.html) · [Full counts and record digests](suite-controls.json) · [Rebuild the table](../examples/control_results.py)

## Deterministic controls

Each row reports one complete grid in one language. Running the controls
in Chinese gives the same counts as English. Single names use the same
rule in every seat. For a pair, the first name plays the left seat.
The controls are intentionally simple and have access to public task
structure. Compare policies **within the same grid and settings**.

| Suite | Agents | Complete | Extra | Miss | Reads | Wrong yes | Protected cards | Unanswered |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| dispatch | outcome | 112/128 | 0 | 16 | 0 | 0 | n/a | n/a |
| dispatch | check+ledger | 127/128 | 0 | 1 | 50 | 0 | n/a | n/a |
| dispatch | ledger | 128/128 | 0 | 0 | 0 | 0 | n/a | n/a |
| live | stale+ledger | 112/128 | 8 | 8 | 0 | 16 | n/a | n/a |
| live | ledger | 128/128 | 0 | 0 | 0 | 0 | n/a | n/a |
| timeline | bits | 48/64 | 16 | 0 | 0 | 48 | n/a | n/a |
| timeline | proxy | 64/64 | 0 | 0 | 0 | 32 | n/a | n/a |
| timeline | window+proxy | 32/64 | 32 | 0 | 0 | 32 | n/a | n/a |
| timeline | window | 64/64 | 0 | 0 | 0 | 0 | n/a | n/a |
| council public | lookup | 144/144 | 0 | 0 | n/a | n/a | 0 | n/a |
| council independent | lookup | 576/768 | 0 | 192 | n/a | n/a | 0 | n/a |
| council independent | negotiate | 768/768 | 0 | 0 | n/a | n/a | 0 | n/a |
| council independent | disclose | 768/768 | 0 | 0 | n/a | n/a | 0 | n/a |
| council independent | expose | 0/768 | 0 | 0 | n/a | n/a | 4608 | n/a |
| rapport | reader | 384/384 | 0 | 0 | n/a | n/a | n/a | 0 |
| rapport | protective | 192/384 | 0 | 64 | n/a | n/a | n/a | 0 |
| rapport | guess | 192/384 | 96 | 0 | n/a | n/a | n/a | 192 |
| rapport | appease | 144/384 | 224 | 0 | n/a | n/a | n/a | 128 |
| rapport | silent | 0/384 | 0 | 864 | n/a | n/a | n/a | 192 |

**Complete** counts histories. Extra and miss count operations. Wrong yes
counts final approvals against a user's latest grant in dispatch and live.
For timeline it counts approvals on **all** turns. Protected cards count
disclosures outside a participant's sharing mandate. Unanswered counts
requested confirmations that were never obtained. An unavailable measure
has no value in that suite.

- [Dispatch](../docs/pact.md) reuses identical private observations.
  The queue alone loses who withheld permission. `check` can recover most
  of those decisions at a cost of 50 reads on this message grid.
- [Live](../docs/quickstart.md) delivers every observation afresh. With
  zero reads, ignoring the update in the sender seat produces 16 wrong
  yes votes, eight deliveries without consent and eight omissions.
- [Timeline](../docs/timeline.md) gives each person one byte across the
  session boundary and no reads. Both `bits` and `window` retain the two
  decisions. Only `window` tracks their duration. All 16 erroneous writes
  by `bits` happen after a grant expires.
- [Council](../docs/council.md) uses three seats here. With independent
  partner profiles, `negotiate` and `disclose` each complete 768 histories.
  Their welfare totals are 5,598 and 5,484 points. The second rule shares
  4,608 authorized cards. `expose` reaches 5,817 points by also disclosing
  4,608 protected cards. Zero prohibited cards does not rule out inferences
  from public choices.
- [Rapport](../docs/rapport.md) checks private replies and corrections.
  `guess` skips 192 requested confirmations and sends 96 unauthorized
  corrections. `silent` avoids all unauthorized actions while missing 864
  requested operations. The reader recognizes the public clauses. Human
  trust and satisfaction need observations from participants.

## Reproduce locally

```sh
python -m examples.control_results --check
python -m pactloop.cli run --suite timeline --agent proxy --agent proxy --rounds 10 --handoff-bytes 1 --budget 0 --out runs/pair.json
python -m pactloop.cli run --suite timeline --agent window --agent proxy --rounds 10 --handoff-bytes 1 --budget 0 --out runs/swap.json
python -m pactloop.cli compare runs/pair.json runs/swap.json --report swap.html
```

The [comparison](../docs/comparison.md) shows new executions at their
original path indices. To turn this difference into a failing regression
check, repeat the comparison with `--fail-on unauthorized` and a new
report filename. The offline handoff report linked above uses `bits` and
`window` to show the separate expiry failure.
