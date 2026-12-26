# Does the dispatch result survive rewording?

The public [phrase reader](../examples/pact_agent.py) fits the initial
24 notes per language. Freeze that reader before requesting new notes.
This is an exploratory replication of the **Ledger** policy only.

Ask three separate writing sessions to independently supply English and
Chinese instructions for the same two roles, two items and three services.
Give them the action descriptions and labeled decisions. Withhold the
original statements, refusal list, model responses and scores. Check for
missing labels, ambiguity, duplicates and accidental conflicts before
inference. Keep the three sets separate throughout. No manual tuning after
the input lock.

Use the original isolated-note prompt, swapping only the user's statement.
Freeze all inputs before inference on the same local 3B and 27B weights.
Each set has 24 statements per language and two letter layouts, giving
288 model calls per checkpoint across three sets and both languages.
The phrase reader ignores letter layouts. Apply the same stored votes,
one private update and execution rules as in the main study. Each agent
reads a note once in isolation, then uses only its own two stored decisions.

Report correct isolated decisions out of 48 and complete paths out of
768 per language, set and reader. Also report unauthorized and missed
writes and matched pairs. Show both directions of changes from the initial
set. No tuning, statistical significance claim or pooling across writers.
The writing sessions share a model family. The task structure, item IDs,
prompt framing and domain vocabulary remain fixed. Results address
sensitivity to rewording within these constraints.
