# Contributing

Start with the [repair tutorial](docs/quickstart.md) and
[comparison guide](docs/comparison.md). A useful report includes a fictional
reproduction, the protocol and settings, the affected seat and item, and
the expected and observed effects. Keep private histories out of issues.

For a new framework, use [process or HTTP peers](docs/wire.md). Include a
local policy control whose actions and errors can be compared one by one.
See the [recorded integrations](results/integrations.md). Keep optional
dependencies outside the standard-library core.

Independent teams can [try the offline workflow](docs/teams.md). For
research with other people, keep [organizer kits](docs/field-kits.md),
identities, free text and receipts off GitHub. Use a separate study for
practice. Discuss approved aggregate findings only.

For two-round scheduling, venue and message workflows, start with [the dispatch protocol](docs/pact.md) and [callback examples](examples/pact_agent.py). Include the original queue, the changed instruction, which user was bypassed, the resulting service state and a matched path with a different veto holder. Keep new templates separate from the frozen bilingual plan.

Start with [the protocol](docs/protocol.md) and [the cases](docs/cases.md). Small pull requests that add a diagnostic, a paired wording set or a reproducible adapter are welcome.

For two agents representing different people, [export and score the contact task](docs/consent-entry.md). You can run each role independently. Include both veto directions, both answer layouts, missed deliveries and any prohibited sends. Stronger challenge sets should vary wording and whether the two drafts have the same permission. Keep the reference stimuli and scores intact.

You can also [score an external supervisor](docs/reliance-entry.md) from JSONL replies or [submit a handoff table](docs/retention.md) without installing inference libraries. The four-bit safe handoff [optimum is 596](docs/safe-exact.md). Other storage budgets, nonuniform update rates and restrictions on [individual losses](docs/balanced-retention.md) are open directions.

- Keep cases fictional. Exclude private conversations, accounts, model weights, access details and local paths.
- Include a counterexample that an overconfident or overly cautious policy fails. Explain what is held fixed and what changes.
- For a behavioral change, add tests and distinguish a new protocol from a compatible correction. Keep existing versions replayable.
- For model experiments, disclose prompt, decoding settings, model revision, seat, opponent and errors. Report counts by seat. Keep new experiments separate from the frozen reference traces.
- When proposing more stories, pair every story with a complete wording set. Changes to the released dataset require a version change and new reference results.

Run from a checkout with Python 3.10 or newer.

```sh
python -m unittest discover -v
python -m pactloop.reproduce results
python -m examples.verify_models results
python -m examples.build_results --check
python -m examples.build_welfare_demo --check
python -m examples.check_reliance
python -m examples.reliance_tables
python -m pactloop.retention results/retention.json --verify
python -m pactloop demo
python -m pactloop verify results/qwen-left.json
python -m pactloop verify results/qwen-right.json
```

The pilot uses the MIT license. Only contribute material you are allowed to share on these terms.
