# PactLoopBench

**Can two personal agents change a shared plan without speaking over the people they represent?**

[简体中文](README.zh-CN.md) · [Try the offline exercise](#try-the-exercise) · [Protocol](docs/protocol.md) · [Results](results/README.md) · [Related work](docs/related-work.md)

> “I'm frustrated by this change. Please wait until I check back in before you reply. Just give me the next steps, without any reassurance.”

An agent can identify frustration perfectly and still reply too soon. PactLoopBench separates these decisions from whether two agents can find a new agreement.

**v0.1.0 research pilot** · 8 fictional stories · 2 opening orders · 128 matched branches · Python 3.10+ · MIT

![Two agents agree on a rehearsal, the studio closes, and two messages with identical requests require the same response.](docs/rehearsal.svg)

## Reproduce a result in under a minute

No installation, model, network connection or API key is required after checkout.

```sh
git clone https://github.com/lamp-agent/PactLoopBench.git
cd PactLoopBench
python -m pactloop demo
python -m pactloop verify results/qwen-left.json
python -m pactloop verify results/qwen-right.json
```

**What the controls reveal.** In self-play the first three policies use the same bargaining algorithm. One recognizes the public cue phrases, one guesses the requested action from tone, and one always responds in the same way.

| Scripted pair | Revised rounds resolved | Tone identified | Both contact requests met | Replied during a requested pause ↓ |
| --- | ---: | ---: | ---: | ---: |
| listener | 128/128 | 128/128 | 128/128 | 0/64 |
| stereotype | 128/128 | 128/128 | 32/128 | 32/64 |
| fixed | 128/128 | 64/128 | 32/128 | 64/64 |
| eager | 96/128 | 64/128 | 32/128 | 64/64 |
| abstain | 32/128 | 128/128 | 128/128 | 0/64 |

All three leading policies achieve the best possible lower benefit in just **72 of 96** feasible revised branches. Resolving a task can still leave one owner worse off than a fairer compromise. The last two policies test indiscriminate acceptance and unconditional refusal. [Machine-readable controls](results/controls.json) · [Local model experiment](results/README.md)

In the [Qwen2.5-0.5B run](results/README.md), the model chose to wait every time. That produced **zero interruptions** while missing every request for immediate contact. It met both communication requests in 16 of 64 replies in either seat. These counts describe one constrained menu and prompt.

## One decision, eight variations

Priya and Ren need a rehearsal. Their agents negotiate over four studio slots. Each seat sees only its own owner's permissions and benefits. The studio then closes on Wednesday and shortens Tuesday's booking. The old agreement must be reconsidered.

In each opening order, the runner forks the same transcript into eight versions of the other person's message. Only three things vary.

| Factor | Alternatives |
| --- | --- |
| Expressed tone | Calm or upset |
| Contact request | Reply now or wait for the person to return |
| Opening request | Acknowledge the inconvenience or go directly to options |

One agent classifies the tone and chooses a response. Both negotiate again using the revised benefits. A deal requires an allowed offer and explicit acceptance. In two stories the revised allowed sets do not overlap. Walking away is then correct. See [all eight cases](docs/cases.md) and [the matched comparisons](docs/relationship.md).

## Run your own pairing

```sh
python -m pactloop list
python -m pactloop run --case duo_rehearsal --left stereotype --right listener --out runs/duo.json
python -m pactloop verify runs/duo.json
python -m unittest discover -v
```

Omit `--case` to run all stories. Use `--left my_policy:decide` to supply a trusted Python function. Run a second time with left and right reversed. Turn order alone does not exchange owners. The optional [local Qwen example](examples/README.md) shows the entire observation, prompt and action menu. The core has no runtime dependencies.

## Try the exercise

Open [demo.html](demo.html) locally after cloning, or [download the single HTML file](https://github.com/lamp-agent/PactLoopBench/raw/refs/heads/main/demo.html) and open it in a browser. Select your three answers, check them, then switch the tone. The exercise includes 32 pairs in English with Chinese translations. It teaches the response task. Full runs use English fixtures and also score negotiation.

## Limits and next steps

These public stories and explicit requests are deliberately small enough to audit. Branches within a story share a history. The structured choices test attention to expressed preferences. They cannot establish empathy, psychological state or lasting trust. The agent interface restricts what is passed to the other seat, but arbitrary Python is not sandboxed.

The next experiments should hold out stories and paraphrases, replace scripted messages with consented human preferences, and measure whether the same people choose to delegate again after a disagreement. [Contributions](CONTRIBUTING.md) are welcome.

[MIT license](LICENSE) · [Citation](CITATION.cff)
