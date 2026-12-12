# Same instruction, different response formats

We observed menu sensitivity on [one frozen transcript](menu.md). This separate format experiment asks whether it survives beyond a single ordering and a single story. The main outcome is the change in **paired queued-action success** between direct action names and letter keys. Manual acceptance, judgments, blocked attempts, invalid outputs and reads are secondary. Treat all differences as exploratory. The protocol was designed using the pilot, control results and a first letter-only run. It is not an external preregistration.

## Fixed inputs

Use the [matched authority bank](authority.md), English notes, presentation seed 0. Run the same local weights in two conditions with exactly the same ordered observations and action sequence in each menu. The adapter resets the model before each prompt. Both arms use deterministic greedy ChatML completion, temperature zero, seed 42 and a 4,096-token context.

| Arm | What is displayed | Allowed output |
| --- | --- | --- |
| Letter | W, X, Y and optionally Z alongside the action names | One menu letter, at most one token |
| Action | One action name per line | One listed action name, at most twelve tokens |

Presentation, instruction, allowed vocabulary and generation budget change together. A difference cannot isolate tokenization or letter preference individually. Each arm covers the same 480 decision points. A pause or failure during generation preserves the prefix of completed decisions. Resume with unchanged files, arguments, weights and runtime in the same destination. If an error persists, report the failure. Do not silently remove difficult inputs.

## Run with compatible local ChatML GGUF weights

Set `PACTLOOP_GGUF` to a local file, then run in a checkout with the optional `llama-cpp-python` package. Select `--device cpu` for CPU inference. If your installed backend supports offload, set the requested device to match that build and confirm actual layer loading in its runtime logs.

```sh
python -m examples.interfaces runs/formats --device cpu
python -m examples.compare_interfaces runs/formats/letter/report.json runs/formats/action/report.json
```

The comparison checks the raw choices against each displayed menu and replays both traces. It checks shared weights, presentation seed, input digest and declared adapter settings. Run this command without model libraries. A verified report establishes consistency. Device descriptions and file identities are declarations, and replay cannot prove which model was queried.

Report differences in proportions as action minus letter. Retain the shifted pairs, story-level clustering, wording-family clustering and a sensitivity check over the four connected story–family groups. Avoid interpreting repeated query counts as independent samples. If comparing several models, use the same two arms within every model. Differences across independently configured devices or inference libraries confound backend and model effects.
