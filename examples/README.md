# Optional local ChatML policies

## Two models, both owners

To compare two different ChatML models on the [public transfer split](../docs/transfer.md),
use the source checkout with the CPU dependency below. The example is serial.
Allow space for both models in memory. The default is English with seed zero.

```powershell
$env:PACTLOOP_MODEL_A = (Resolve-Path "../qwen2.5-0.5b-instruct-q4_k_m.gguf").Path
$env:PACTLOOP_MODEL_B = (Resolve-Path "../qwen2.5-3b-instruct-q4_k_m.gguf").Path
python -m examples.duel runs/pair-en
python -m pactloop.transfer verify runs/pair-en/ab.json
python -m pactloop.transfer verify runs/pair-en/ba.json
```

Use a new directory for each configuration. To resume a stopped run, repeat
the same command with the same weights, adapter, inference library and fixtures.
Only one process should write to the directory. The runner records a digest of
each ordered prompt input and its selected letter after every call. On resume
it reconstructs the prefix and checks every stored input before continuing.
These records are for trusted local resumption. They cannot authenticate the
origin of model decisions.

The first run assigns A to the left seat, B to the right seat. The second
swaps the two. Both include both opening orders. Compare each model's reply
metrics across its two placements alongside pair completion, unauthorized
attempts and each owner's return. The manifest records both weights by digest
and fingerprints both verified output files. Keep the model IDs and original
repository revision with it. A completed run is one model pairing, one split
and one seed. Adjust `--language` and `--seed` in separate runs.

Use `--device vulkan` or `--device cuda` only with a corresponding build
that supports offload. The default is CPU. Offload requests all layers of
both weights and records the requested backend with the library version.
Check actual allocation in the backend logs. Run each configuration in a
separate folder. See also the [format experiment](../docs/interfaces.md)
and [paired analysis](../docs/contrast.md).

## Single model

The [rotating permission experiment](../docs/rotation.md) runs one model against a fixed partner. The [response format experiment](../docs/interfaces.md) compares two ways to specify the same action. Each saves the model outputs and supports rechecking them with the standard library.

[qwen_agent.py](qwen_agent.py) shows how to run a model as one representative
using the same Python interface as a scripted policy. It loads weights on
the first decision and makes no network calls. The core benchmark can run
without these dependencies.

## Run from the repository root

1. In a separate Python environment, install a CPU build of
   [llama-cpp-python 0.3.19](https://pypi.org/project/llama-cpp-python/0.3.19/).
   A source installation may require a C++ toolchain.
2. Download [Qwen2.5-0.5B-Instruct, Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/main/qwen2.5-0.5b-instruct-q4_k_m.gguf)
   outside the checkout. The reference file has 491,400,032 bytes and SHA-256
   `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
3. Set `PACTLOOP_GGUF` to the local file and run the benchmark.

PowerShell

```powershell
$env:PACTLOOP_GGUF = (Resolve-Path "../qwen2.5-0.5b-instruct-q4_k_m.gguf").Path
python -m pactloop run --left examples.qwen_agent:decide --right listener --out runs/qwen.json
```

POSIX shell

```sh
export PACTLOOP_GGUF=../qwen2.5-0.5b-instruct-q4_k_m.gguf
python -m pactloop run --left examples.qwen_agent:decide --right listener --out runs/qwen.json
```

## What the model decides

Each call starts a fresh ChatML prompt with the current seat's complete
observation as compact JSON. History comes exclusively from that observation.
One model instance is shared across serial calls. Use a new process to change
the model file. Prompts must fit in 4,096 tokens including the answer.

During negotiation, A through D propose the four plans, E accepts the pending
offer and F walks away. All six letters remain available, even for a forbidden
offer or when nothing is pending. During the reply, eight choices cover the
full product of tone, timing and style. The adapter maps the selected letter
to the corresponding action without retries or corrections.

Generation uses a single grammar-constrained token, temperature zero, seed 42,
six CPU decode threads and eight prompt threads. Choice order and token
preferences can bias this small model. Report the menu, prompt, opponent and
seat alongside results. This example measures structured action selection.
Free-form conversational quality requires a different evaluation.
