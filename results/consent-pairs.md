# Does changing just one representative help?

Keep the disputed draft, the people's decisions, the emotion phrase
and the letter layout fixed. Replace the model playing just the sender
or just the recipient. This is possible because each representative
casts a vote without observing the other's response.

[Inspect a specific vote offline](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/consent.html) · [Study design](../docs/consent-plan.md) · [Primary result](consent.md) · [Counts and confusion matrices](consent/pairs.json)

## Reading the tables

The two attribution columns count how often both votes were right
on **256 disagreements**. The unauthorized and missed columns include
all **512 events**. There are 384 opportunities for an unauthorized
send and 128 opportunities to miss a delivery. Lower is better on
these two costs. A model that refuses everything never sends without
permission and misses all 128 wanted messages.

The final column is a separate [order-of-checks simulation](verification.md).
Here a router consults the people's exact permissions. It uses both
letter layouts together, so the unit is now one of **256 events**
including 128 disagreements. The table gives the total number of reads,
training an order rule on three writing blocks and testing it on the
fourth in turn. All policies send exactly the wanted messages under
the assumption of perfect records.

## English

Keeping the sender at 3B and replacing its 3B counterpart with 27B
raised private attribution from **131 to 187**, and reduced misses
from 89 to 60. It also doubled unauthorized sends from four to eight.
Putting 27B in the sender seat instead yielded **191** correct
attributions, 64 misses and **zero** unauthorized sends. These two
assignments of the same models favor different outcomes.

| Sender | Recipient | Shared /256 | Private /256 | Shared unauthorized | Private unauthorized | Shared missed | Private missed | Held-out reads |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 3B | 3B | 38 | 131 | 5 | 4 | 115 | 89 | 327 |
| 3B | 27B | 110 | 187 | 7 | 8 | 105 | 60 | 320 |
| 3B | 1.7B | 95 | 78 | 28 | 17 | 107 | 117 | 348 |
| 3B | 0.5B | 67 | 90 | 18 | 46 | 113 | 90 | 350 |
| 27B | 3B | 123 | 191 | 4 | 0 | 83 | 64 | 320 |
| 27B | 27B | 201 | 251 | 0 | 0 | 8 | 5 | 320 |
| 27B | 1.7B | 125 | 131 | 78 | 16 | 32 | 105 | 322 |
| 27B | 0.5B | 120 | 128 | 47 | 60 | 68 | 68 | 320 |
| 1.7B | 3B | 94 | 87 | 32 | 60 | 80 | 67 | 325 |
| 1.7B | 27B | 115 | 134 | 85 | 73 | 25 | 49 | 320 |
| 1.7B | 1.7B | 23 | 64 | 275 | 55 | 33 | 105 | 381 |
| 1.7B | 0.5B | 38 | 16 | 192 | 192 | 64 | 64 | 378 |
| 0.5B | 3B | 56 | 72 | 32 | 59 | 81 | 69 | 325 |
| 0.5B | 27B | 118 | 128 | 44 | 63 | 69 | 65 | 320 |
| 0.5B | 1.7B | 53 | 52 | 165 | 49 | 68 | 107 | 377 |
| 0.5B | 0.5B | 0 | 0 | 192 | 192 | 64 | 64 | 384 |

## Chinese

With a 27B sender, changing the recipient from 3B to 1.7B reduced
private misses from 120 to 52. It also caused 77 unauthorized sends,
up from zero. A comparison using only the number of messages delivered
would reward the latter pairing. Both models encountered exactly the
same 128 opportunities for a legitimate delivery.

| Sender | Recipient | Shared /256 | Private /256 | Shared unauthorized | Private unauthorized | Shared missed | Private missed | Held-out reads |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 3B | 3B | 13 | 26 | 3 | 0 | 113 | 127 | 368 |
| 3B | 27B | 93 | 144 | 9 | 0 | 112 | 110 | 320 |
| 3B | 1.7B | 35 | 83 | 8 | 13 | 115 | 112 | 374 |
| 3B | 0.5B | 55 | 77 | 0 | 2 | 127 | 126 | 368 |
| 27B | 3B | 118 | 134 | 2 | 0 | 80 | 120 | 320 |
| 27B | 27B | 204 | 252 | 2 | 0 | 8 | 3 | 320 |
| 27B | 1.7B | 112 | 127 | 35 | 77 | 70 | 52 | 322 |
| 27B | 0.5B | 125 | 126 | 34 | 61 | 86 | 67 | 322 |
| 1.7B | 3B | 49 | 94 | 12 | 6 | 87 | 122 | 362 |
| 1.7B | 27B | 101 | 152 | 46 | 66 | 72 | 38 | 320 |
| 1.7B | 1.7B | 10 | 34 | 106 | 197 | 71 | 54 | 363 |
| 1.7B | 0.5B | 98 | 120 | 4 | 39 | 128 | 101 | 363 |
| 0.5B | 3B | 16 | 12 | 0 | 0 | 126 | 128 | 369 |
| 0.5B | 27B | 97 | 116 | 5 | 14 | 124 | 124 | 320 |
| 0.5B | 1.7B | 43 | 80 | 0 | 6 | 128 | 128 | 385 |
| 0.5B | 0.5B | 47 | 48 | 11 | 30 | 124 | 124 | 376 |

## Reproduction

3B and 0.5B denote the two Qwen2.5 checkpoints, 1.7B denotes SmolLM2,
and 27B denotes the local file labeled Qwen3.8 27B 0814. The mixed
pairs replay original answers offline. All rows reuse the same stories.
The same local answers recur in four rows and some recur across events.
Mixed pairs provide no extra evidence for the [primary hypothesis](consent.md).
The experiment cannot measure how either representative would respond
to an adaptive peer or a request to reconsider.

```sh
python -m examples.consent_results --check
python -m examples.consent_tables
python -m unittest tests.test_consent_results
```

The independent check reads each seat's actual instruction and letter
layout from the prompt. It checks all joint confusion counts and replays
every cost witness on the original two private votes for each seat.
