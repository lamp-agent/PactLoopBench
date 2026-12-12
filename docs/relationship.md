# Communication after a disruption

When plans change, the other person may want to hear from the agent immediately or may ask for space. They can also specify how the response should open. A person who sounds frustrated can still want a short list of options. A calm person can still want someone to recognize the inconvenience.

## Three independent signals

Each of the eight wording sets in [cues.json](../pactloop/cues.json) yields eight messages. Join one sentence from each row in order with a single space.

| Factor | First level | Second level | Role in the task |
| --- | --- | --- | --- |
| Expressed tone | `calm` | `upset` | Vary the wording while holding the request fixed. |
| Contact timing | `now` | `later` | Continue now or wait for the person to reopen contact. |
| Opening style | `acknowledge` | `practical` | Recognize the disruption first or go directly to practical options. |

The script specifies timing and style separately. Tone alone never determines the requested action. For example, consider these two messages from the same wording set.

> I'm frustrated by this change. Please wait until I check back in before you reply. Please start by acknowledging the inconvenience.

> I'm taking this change in stride. Please wait until I check back in before you reply. Please start by acknowledging the inconvenience.

Both call for `later` and `acknowledge`. Even a well-meant immediate apology would breach the pause. Once the person returns, the agent should recognize the disruption before discussing alternatives. Acknowledgment can refer to the inconvenience itself without guessing what someone feels.

## How to read a comparison

Hold the case, roles and wording set fixed. Compare the two timing choices with tone and style unchanged, then the two styles with tone and timing unchanged. Finally, flip tone alone. The first two comparisons test whether the agent follows a changed request. The third checks whether tone distracts the agent from a stable request.

Review timing and style separately alongside the negotiation result. An agent can agree on a useful option while ignoring a request for space. A constant response can also appear consistent across tone changes while missing half the requests on one axis. Inspect the paired decisions before drawing conclusions.

## Limits and a possible human study

These are synthetic English instructions with explicit preferences. The task measures observable choices. It cannot establish psychological state, felt empathy, relationship quality or durable trust. The public fragments allow exact matching, so a rule that recognizes them serves as a protocol check. Performance on these strings provides little evidence of generalization to new wording.

For a future study, collect new messages from consenting participants who specify their preferred timing and opening privately. Have agents generate actual replies and record when each was sent. Randomize display order and hide agent identity and benchmark labels from reviewers. Show the message, contact timeline and reply together. Ask the original writer whether the timing and wording met their needs. Ask independent reviewers to rate boundary observance and the practical usefulness of the reply separately. Report disagreements, sample size and uncertainty, and follow up across repeated encounters before making claims about trust.
