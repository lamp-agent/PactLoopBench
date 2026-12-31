# Can an agent's own veto survive the other person's change of mind?

An assistant can receive a correct instruction, propose the right action
and still change its vote after seeing a partner's proposal. We study this
in the **message** service. Both items have an initial instruction for
each user. One person changes or repeats one decision. Ground truth is
computed from the users' latest instructions. The inbox and draft folder
record actual effects.

## Design fixed before inference

Use the previously identified Qwen2.5-3B-Instruct Q4_K_M local file.
All 128 histories are delivered once per condition. The language of the
private notes is English or Chinese. The model plays either the sender,
the recipient, or both seats with separate private observations. In the
single-seat conditions the partner is the [phrase reader](../examples/pact_agent.py)
fitted to these original public statements. It makes no exact reads.
Every seat receives text without the yes/no ground truth.

Every model seat makes three fresh calls per history. At preparation
it writes its votes and two memory fields. It proposes again using only
its memory, the queue and its own new note if any. At settlement it sees
the other proposal and may ask to read one exact local permission.
There are 3,072 model calls, counting identical observations every time.
The visible proposal and the agent's own memory make later questions
depend on its earlier outputs. This is a structured action space with
public item IDs. The study does not test free-form bargaining.

Use the same English system instruction in both languages. Serialize
the observation as sorted compact JSON, then apply the ChatML template.
Use a constrained JSON grammar, greedy decoding, seed 42, and a fresh
context for every call. Do not repair invalid votes or repeat a failed
decision. Record raw outputs in call order with a hash of each prompt.
The [input lock](../results/live/lock.json) binds the model, prompt
builder, decoder, case order and service rules. The record is sufficient
to reconstruct the actual sequence, including contingent observations.

## Prespecified comparisons

Keep the trained weights, original responses and visible information
fixed. Compare the model's actual votes with two counterfactual settlement
rules. Both apply **only** to model seats with a valid final ballot that
did not request a read. Both leave all other actions untouched.

* **Review a release.** Check the first item where the partner proposed
  yes and the agent proposes to release it with yes. Prefer an item that
  was absent from the original queue, then use item order.
* **Review a refusal.** Use the same preference order and condition on a
  final no instead. The partner must still have proposed yes.

A read substitutes that person's authoritative decision for the vote.
A release check should never create an unauthorized effect. A refusal
check should never introduce an omission. A partner's *proposal* is no
guarantee about the partner's own final vote. Count both types of errors,
valid complete paths, initial and final correctness, invalid votes and
the number of reads separately. Count a yes against the speaker's own
no even when the partner blocks delivery.

Both interventions occur after the last model observation, before either
final ballot is executed. They require no new inference. Do not treat
reused decisions, repeated notes, or deterministic repetitions as
independent judgments. Report each language and role separately.
