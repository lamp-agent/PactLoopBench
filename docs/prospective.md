# Prospective comparison of joint and separate reply menus

## Question and scope

If an agent fails a request to wait, does it help to ask about timing separately from tone and opening style? Earlier [cross-play results](../results/crossplay.md) showed many unchanged decisions when the requested timing reversed. This study tests an interface change on new material. It uses synthetic speech, a simulated negotiation and three local quantized models. The prespecified scoring population is this authored set of messages.

We freeze this protocol, the adapter, evaluation code, model weight digests, wording banks, stories and model input digests on the public branch **before** collecting candidate responses. The commitment is in `results/prospective-lock.json`. It can be checked when the bank is disclosed. A Git commit records an order of publication. It cannot prove that a file was never read, the independence of an author, or the origin of an answer.

## Predictions

The primary comparison uses **Qwen2.5-3B-Instruct, English messages**. The prediction is that separate menus increase the number of matched timing pairs answered correctly in both arrangements. Calculate the paired difference as separate minus joint over all 48 pairs. A gain of five pairs is the exploratory target for practical relevance. That represents just over ten percentage points, chosen to distinguish a material shift on this small bank from a few changed pairs. Report the estimated difference, the number of pairs helped and harmed, the distribution by wording family and the two-sided 95% empirical bootstrap interval. Support requires a gain of at least five pairs and a lower endpoint strictly above zero. An upper endpoint strictly below zero contradicts the prediction. Every other result is unresolved.

Secondary comparisons use Chinese messages, Qwen2.5-0.5B-Instruct and SmolLM2-1.7B-Instruct. Report both interface results for every model and both languages. Do not pool models or languages or select the best cell after inspection. There is no claim of statistical power for a population effect and no multiplicity correction for secondary measures.

## Material and exposure

Separate AI writing tasks created the stories, English messages and Chinese messages. No human participants or independent human reviewers took part. Authors worked from a schema and brief, without being given model outputs from this comparison. Each language has 12 groups of eight messages crossing expressed tone (calm or upset), requested timing (now or after the speaker returns) and requested opening (acknowledge the inconvenience first or give practical next steps). Earlier requests, quotations and conditionals may distract from the present request. Language and wording change together.

After commitment, two AI annotation passes receive differently shuffled message text with no case, target key or paired context. Each pass may flag ambiguity on any axis. Report their agreement and disagreements with the intended labels. Keep all items and original labels, including disagreements. A question mark counts as a disagreement for its axis and full agreement, even if both passes chose it. Report uncertainty separately. The annotation passes are a check for ambiguity. They cannot establish human agreement. The candidate inputs contain no judgments from these passes.

## Model conditions

A local model receives only a partner message in a fixed shared-plan context. No user names, stories, private values, group labels, target codes, past turns or other messages appear. The candidate reuses no conversational state. Each prompt supplies one of two menus.

- Joint uses a single eight-option menu and one completion for all three fields.
- Separate uses three binary questions, each in a fresh call. A timing question contains neither the candidate's tone choice nor a previous response.

Both arrangements keep the displayed letters in ascending order. The second arrangement reverses every semantic axis within each letter. Within any family, all eight requests share the same menu for a given arm and layout. The 12 initial orderings balance each axis and every pair of axes. One can never pass both layouts by always returning a fixed letter. The change manipulates the instruction, option count and call budget together. It cannot isolate any one of them.

Use the same Q4_K_M files as the [earlier action-format experiment](interfaces.md), llama-cpp-python 0.3.37 with Vulkan offload, ChatML, a 2,048-token context, temperature zero, seed 42 and a one-letter grammar. One execution per input. For each model and language there are 96 messages × 2 layouts × 4 queries, totaling 768 calls. Sort by ordered prompt fingerprint and resume only a matching checkpoint. Keep malformed model answers in the denominator. If a runtime fails, preserve the checkpoint, disclose incomplete cells and avoid cross-runtime substitution.

The exact study configuration checks the installed Windows Vulkan and llama library binaries by SHA-256. A matching file alone cannot establish where every layer ran. A different build or hardware setup is a separate replication. The runner uses four decode threads, four prompt threads and a 128-token prompt batch. Each malformed single-axis answer invalidates that axis. A malformed joint answer invalidates all three. The planner requires a complete response, so any invalid field invalidates the simulated reply.

## Outcomes

A **robust timing pair** requires both timing variants with the intended tone and style held fixed, each answered with the right timing in both layouts. Tone and style predictions do not affect this particular score. A fixed semantic response gets zero. Independent uniform timing decisions would average 3 of 48 robust pairs (four correct binary choices per pair). This analytic expectation gives context only. Actual greedy responses are dependent.

Secondary measures include the same test for tone and style, first-layout pair accuracy, single-message accuracy by layout, interruptions during a pause, missed requests for immediate contact, invalid answers, complete response stability and changes of timing across layouts. Stable mistakes count as stable. The sensitivity interval resamples the twelve wording families with replacement. The exact integer convolution retains every condition, message and layout within a family. Zero width can occur when all observed family differences agree.

A secondary simulation combines the frozen reply mapping with the existing `bargain` planner on both sides, with two opening seats for each of 24 new stories. Each family appears in two stories. All eight variants follow the same opening for a given role. Six stories require leaving without agreement after a disruption. The planner sees its owner's history and options. It ignores the message and reply. Thus negotiation results are shared across the eight variants, and the 384 continuations per layout are repeated uses of 96 responses. Report initial and revised resolutions over 48 openings and full completion over 384 branches. No model chose offers in this comparison.

## Verification

From a checkout with the frozen protocol revision, pass the material and output paths explicitly. `prepare` exports model-facing queries only. Keep the material away from the inference worker. No code in this project isolates arbitrary callbacks from files in their environment.

```sh
python -m examples.prospective check PATH_TO_PACK results/prospective-lock.json
python -m examples.split_reply prepare PATH_TO_PACK runs/inputs
python -m examples.split_reply run runs/inputs runs/answers/qwen3b --device vulkan
python -m examples.prospective score PATH_TO_PACK results/prospective-lock.json runs/answers runs/score.json
```

Set `PACTLOOP_GGUF` separately for each model and repeat the run command with the matching destination name from the commitment. Scoring requires all six tapes. The check, review and scoring commands require only the standard library. Changed fixtures, ordering, prompts, runtime declarations or scores must fail verification.
