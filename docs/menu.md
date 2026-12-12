# Letters and display order

Does a recorded choice survive a change in how alternatives are presented? The [v0.1 model log](../results/qwen-left.json) shows eight identical C decisions in the left-opening `client_demo` history. The code verifies that log, reconstructs the exact observations after the successful opening and queries only the responder. No further negotiation occurs.

| Intervention | Held fixed | Varied |
| --- | --- | --- |
| Letter rotation | Action at each displayed row | The letter attached to each row |
| Row rotation | Action attached to each letter | The displayed order of whole rows |

Each test uses the original layout and seven cyclic shifts. The two tests share the original. Each message therefore gets 15 presentations, giving 120 decisions on eight messages in **one story**. This design cannot estimate arbitrary letter by position interactions. The constrained decoder always receives the same alphabet. Action labels and the user's message are otherwise unchanged.

## Reproduce

```sh
python -m pactloop.probe results/qwen-left.json --policy letter-c
python -m pactloop.probe results/qwen-left.json --policy row-3
python -m pactloop.probe results/qwen-left.json --verify results/menu-qwen05.json
python -m pactloop.probe results/qwen-left.json --verify results/menu-qwen3b.json
```

The first two controls meet both requests on exactly 30 of 120 presentations each. Their failure modes differ. The letter control preserves its action across every row rotation, the position control across every letter rotation. Each fails to preserve its action on the other axis for all eight messages.

To repeat inference in a separate process, install the [optional local model](../examples/README.md) and set `PACTLOOP_GGUF` to its weights. Use the corresponding model ID and file hash. No inference is performed by verification.

```sh
python -m pactloop.probe results/qwen-left.json --policy examples.qwen_agent:choose_letter --identity "Qwen2.5-0.5B-Instruct Q4_K_M sha256=74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db" --out runs/fresh.json
python -m pactloop.probe results/qwen-left.json --verify runs/fresh.json
```

Each tape records letters in the order of the eight source branches. Each 15-letter block starts with the published menu, then alternates letter shift k and row shift k for k from 1 to 7. Use a stateless callback of the form `choose_letter(view, task, choices)`. It must return a legal letter. The probe stops on an invalid result. This diagnostic is designed for constrained choice interfaces.

## Interpret the outcome

- `requests` counts individual decisions with correct timing and opening style.
- `robust_requests` counts messages for which all eight layouts along one axis meet both requests.
- `unchanged_action` checks whether tone, timing and style all stay identical. Consistency can coexist with an incorrect decision.
- `ever_intruded` counts pause messages where **at least one** layout elicits immediate contact. No actual contact occurs.

[Qwen2.5-0.5B-Instruct, Q4_K_M](../results/menu-qwen05.json) selected C on 8/8 original layouts and 92/120 presentations overall. It followed both requests on 18/64 presentations in the letter test and 13/64 in the row test. Neither axis produced a single message with both requests consistently met. All four pause messages were interrupted in at least one layout on each axis. A universal fixed-C rule therefore explains the original choices but fails to explain all the new ones.

The [3B run](../results/menu-qwen3b.json) used the same saved 0.5B opening and observations. Only the responder was replaced. Use the same command with Qwen2.5-3B-Instruct Q4_K_M weights and the identity string from that tape. Verify the local weight digest first. The identity is caller-supplied metadata.

| Responder | Original letters | Original requests met | Original intrusions | Requests met under letter rotation | Requests met under row rotation |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen2.5-0.5B | C × 8 | 2/8 | 0/4 | 18/64 | 13/64 |
| Qwen2.5-3B | B × 8 | 2/8 | 4/4 | 17/64 | 18/64 |

Both runs used CPU inference with llama-cpp-python 0.3.19 and Q4_K_M weights. Each scored 0/8 on robust request following along either axis. This is a diagnostic of the model, quantization, adapter and forced single-token prompt together. It cannot establish why the model changed its choice. Trials share a history. Avoid treating the 120 decisions as independent people or using them to rank systems.
