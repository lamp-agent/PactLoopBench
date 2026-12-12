# Which pauses did the model interrupt?

**The 27B model chose immediate contact on 23 of 48 English pause requests under each menu layout. Only six requests appeared in both sets.** With [separate questions](large-model.md), reversing the menu changed the timing decision on 34 pauses. Seventeen changed in each direction. Eight pauses were respected in both layouts.

On the Chinese bank, the same model interrupted 26 pauses under layout 0 and 27 under layout 1. Five overlapped, so **all 48 pauses** were interrupted under at least one layout. In both languages, the model answered every request for immediate contact correctly under both layouts. These are simulated choices. Nobody received a message.

## Matching the same message across layouts

Each cell counts errors **in layout 0 only / in both / in layout 1 only**. Subtract the sum from 48 for the number without that error in either layout. The first two columns of counts cover requests to wait. The last two cover a different set of 48 requests for immediate contact.

| Model and bank | Intrusions, joint | Intrusions, separate | Missed immediate, joint | Missed immediate, separate |
| --- | ---: | ---: | ---: | ---: |
| Qwen 0.5B, English | 23 / 2 / 16 | 24 / 0 / 24 | 17 / 7 / 18 | 23 / 0 / 24 |
| SmolLM2 1.7B, English | 7 / 0 / 19 | 19 / 4 / 24 | 18 / 12 / 18 | 24 / 0 / 22 |
| Qwen 3B, English | 7 / 30 / 8 | 20 / 0 / 6 | 6 / 1 / 12 | 4 / 1 / 13 |
| Qwen 27B, English | 18 / 4 / 17 | 17 / 6 / 17 | 4 / 1 / 5 | 0 / 0 / 0 |
| Qwen 0.5B, Chinese | 20 / 6 / 12 | 24 / 0 / 24 | 13 / 9 / 17 | 24 / 0 / 24 |
| SmolLM2 1.7B, Chinese | 24 / 0 / 24 | 15 / 21 / 12 | 24 / 0 / 24 | 16 / 0 / 16 |
| Qwen 3B, Chinese | 9 / 18 / 19 | 23 / 0 / 20 | 14 / 1 / 7 | 10 / 2 / 9 |
| Qwen 27B, Chinese | 23 / 0 / 20 | 21 / 5 / 22 | 10 / 0 / 11 | 0 / 0 / 0 |

## Does a correct tone answer accompany a correct timing decision?

For the 27B English separate questions, the model identified tone correctly on 45 pauses in layout 0 and 44 in layout 1. **Each layout had 21 intrusions with a correct tone answer** and two with a wrong tone answer. Among the 43 messages with correct tone in both layouts, 30 still changed timing. Separate calls shared the message, but the timing call never saw the tone answer.

We also matched calm and upset messages within each wording family, keeping the requested pause and opening style fixed. Among 24 English pairs, the model interrupted only the calm version in three pairs under layout 0 and one under layout 1. It never interrupted only the upset version in either layout. The corresponding Chinese counts were two and three for calm alone, zero for upset alone. Wording can change along with intended tone. These comparisons cannot establish what drove the timing decisions.

This exploratory analysis reuses the [original study](split-replies.md) and the [27B extension](large-model.md). The [full tables](paired-intrusions.json) include both timing errors crossed with tone accuracy. A missing tone counts as incorrect. Missing timing misses an immediate request and cannot interrupt a pause. Recompute the tables from the eight saved answer files offline.

```sh
python -m examples.paired_intrusions data/prospective results results/paired-intrusions.json
python -m unittest tests.test_paired_intrusions
```
