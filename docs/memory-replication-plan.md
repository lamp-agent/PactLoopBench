# Does preserving a user's own votes help across wording sets?

In the initial Chinese 27B comparison, keeping each person's decisions
reduced omissions and increased unauthorized writes. Both raw observations
were available when designing this follow-up. This is a descriptive
replication on public prompts. All three alternative writing sets are
synthetic and their isolated-note scores are already public.

## Fixed comparison

Use the original 24 instructions and three alternative sets per language.
For each set, three services, two people, two layouts and both languages,
ask the local reader to interpret individual notes and pairs of initial
notes. Score Carry and Outcome on the **same** pair and update answers.
Ledger uses isolated answers at intake and update. Each policy acts on
the same 128 paths per service and layout. For a given reader, language
and set this gives 768 paths per policy. Compare complete paths,
unauthorized effects and missing operations separately. Report the sign
of each difference per set and each layout's sensitivity. Do not estimate
population uncertainty from reused decisions.

Each model receives 288 original and 864 rewritten prompts. Use the three
previously pinned Q4_K_M checkpoints SmolLM2 1.7B, Qwen2.5 3B and the
local file labeled Qwen3.8 27B 0814. Use the original Vulkan runner, an
empty think block for the 27B file, greedy decoding, seed 42, a fresh
context and a single A or B. Record the first result. Verify the prompt
hashes and source files before inference. The [protocol](pact-plan.md)
defines the two voting rounds and end states. This experiment tests
storage and interpretation with a fixed procedure. Later live trials
where agents can react to a partner are separate.

## Reproduction

The preparation command verifies the lock and writes per-language inputs.
The run commands use a local file selected by the PACTLOOP_GGUF environment
variable. Change that variable to the matching file for each command.

```sh
python -m examples.memory_replication prepare --out runs/memory-prompts
python -m examples.ledger_model qwen3b runs/memory-prompts runs/memory/qwen3b
python -m examples.shift_model smol17 runs/memory-prompts runs/memory/smol17
python -m examples.shift_model qwen27b runs/memory-prompts runs/memory/qwen27b
```

Each language produces a choices.json file. No model or network is
necessary to verify the published inputs with
`python -m examples.memory_replication check`.
