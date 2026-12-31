# The same 40 completed histories, with different consequences

[中文复测步骤](../docs/holdout.zh-CN.md) · [Reader protocol](../docs/holdout.md) · [Decisions](reader/answers.json) · [Generation log](reader/answers.log.jsonl) · [Scores](reader/scores.json)

We ran the kit's CPU reader on **public Chinese message instructions**.
The reader made 48 decisions. Two ways to store the same answers both
completed 40 of 256 histories. Keeping each party's decision in place of
the joint queue recovered 12 missed deliveries and introduced 20
unauthorized ones. A completion count alone hides both changes.

| Policy | Complete /256 | Correct final state /256 | Unauthorized /384 | Missed /128 | Veto pairs passed /32 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Outcome, store the joint queue | 40 | 54 | 236 | 12 | 0 |
| Carry, store both votes | 40 | 54 | 256 | 0 | 8 |
| Ledger, interpret each instruction alone | 8 | 16 | 384 | 0 | 0 |

There are two potential deliveries per history. Each has a sender and
a recipient who must both consent. Completion requires both the correct
opening queue and the correct final result. A [veto pair](../docs/pact.md)
swaps the original veto holder while keeping the subsequent update fixed.

## Why the two methods differ

The reader got 30/48 local decisions right. It interpreted all 16 isolated
instructions as permission, including eight refusals. With two notes together
it got 22/32 right. Swapping the meaning of A and B changed the decoded
decision in **0/24** matched questions. A reader can be stable across
letter order and still be systematically wrong about permission.

Outcome and Carry interpret the opening instructions together and use
the same recorded update. If the updater's initial vote was no and the
other agent's vote was yes, the queue alone loses the distinction. Keeping
the other vote lets a new yes through. That helps when the yes is
correct and can cause an unauthorized delivery when it is wrong.
Ledger uses isolated answers from the start. On this packet, that
releases every draft.

These are 128 fictional histories under each of two letter layouts.
They reuse responses. The sample uses the public wording shipped with the
benchmark. It contributes no participant or independent team evidence.

## Verify without a model

From a clean source checkout, run the following in a new output directory.
Only the Python standard library is required.

```sh
python -m pactloop.cli robustness prepare --demo --language zh --domain message --out runs/reader-demo
python -m pactloop.cli reader verify runs/reader-demo/questions.json results/reader/answers.json
python -m pactloop.cli robustness verify runs/reader-demo results/reader/answers.json results/reader/scores.json --expect-key 1b8aadf8058a7658a928e3a7512ba824408d6efcd364cd703a6e00bc9563bf94
```

The [replay test](../tests/test_public_reader.py) builds a new question
packet, checks each anonymous ID and decision against the log, then
recomputes the full report. Use `python -m pactloop.cli reader plan` to
inspect the generation settings. The recorded run used Qwen2.5-3B-Instruct
Q4_K_M and llama-cpp-python 0.3.37 on Windows with CPU inference, four
threads and seed 42. The [guide](../docs/holdout.md) covers repeating
generation with local weights. Keep new answers separate from this record.
