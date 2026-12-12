# Optional local Qwen policy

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
