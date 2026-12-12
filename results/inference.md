# Same weights, different inference stacks

Two Qwen2.5-Instruct models used the same Q4_K_M files, ChatML adapter, menu settings and English transfer bank. Each pair ran both owner assignments at temperature zero, presentation seed 0 and decoding seed 42. We used llama-cpp-python 0.3.19 on CPU and 0.3.37 with Vulkan offload on an RTX 4090. The runs took different paths through the negotiation.

| Run | Model decisions | Revised agreements among feasible rounds | Smaller agent followed both requests | Larger agent followed both requests |
| --- | ---: | ---: | ---: | ---: |
| [CPU](duel-qwen-cpu/en/contrast.json) | 1,255 | 61/320 | 45/192 | 48/192 |
| [Vulkan](duel-qwen/en/contrast.json) | 1,246 | 65/320 | 45/192 | 50/192 |

The 0.5B agent met both communication requests exactly 45 times in each run. Yet it produced **11 different replies on 168 identical reconstructed adapter inputs**. The other 24 inputs in each run differed following a change in the opening negotiation. An earlier choice can change the conversation and lead to a later disagreement. The original traces let us reconstruct the adapter inputs, but contain no independent capture of the rendered prompts.

## Match only identical inputs

The table shows different answer letters divided by the number of common, unambiguous input fingerprints. We rebuild the complete ordered observation, instruction, menu and model slot on every turn. At the same input, a different letter is a different action. The count covers the full structured reply, including tone.

| Model | Initial negotiation | Reply | Renegotiation | All phases |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-0.5B | 4/42 | 11/168 | 21/234 | 36/444 |
| Qwen2.5-3B | 9/38 | 12/120 | 53/269 | 74/427 |
| Together | 13/80 | 23/288 | 74/503 | 110/871 |

These are descriptive counts for one pairing on 12 underlying stories. Only inputs reached on both paths enter the table. An input with more than one observed token within either run would be reported as ambiguous and left out of the disagreement fraction. There were none here. [The comparison record](runtime-pairs.json) also counts inputs present only on one path. A difference between two stacks cannot identify the individual effect of the device, software revision or numerical implementation. We have one run per stack.

## Reproduce

```sh
python -m examples.runtime_pairs results/duel-qwen-cpu/en results/duel-qwen/en
python -m unittest tests.test_runtime_pairs
```

The [CPU manifest](duel-qwen-cpu/en/manifest.json) and [Vulkan manifest](duel-qwen/en/manifest.json) each bind the settings to both action traces. The checker matches all settings except the backend declaration and verifies each trajectory. The comparison does not load weights or establish that the runtime declaration is true. For fresh runs, follow the [two-model instructions](../examples/README.md).
