# Run LangGraph and the OpenAI Agents SDK together

The sender stores permissions in a graph. The recipient reconstructs its
own permissions from a conversation. Both run locally in separate
processes and make three decisions per history. This exercise checks
session handling, role changes and the resulting service state. Each
instruction includes an explicit yes or no. Both policies are
deterministic and need no API keys, model weights or network after setup.

## Check both directions

From the source checkout, use a fresh virtual environment. With Python
3.12 run these commands.

```sh
python -m pip install langgraph==1.3.6 openai-agents==0.30.0
python -m examples.framework_check --out runs/framework-records
```

For Python 3.10 use `langgraph==1.2.25` with the same Agents SDK.
The dependencies are optional. You can inspect the [worker](../examples/framework_peer.py)
and [independent vote check](../examples/framework_check.py) before running them.

The check runs the three [dispatch services](pact.md) with each framework
on each side in English and Chinese. Expect four lines with **384 complete
paths and 48 correct pairs** each. The two languages exercise the same
typed permissions. The count measures integration coverage. Language
understanding requires a separate text-only policy.

For each run, the check replays all decisions and compares every
individual vote with the policy's intended behavior. Consider a sender
who agrees to send a draft while the recipient refuses it. A mistaken
no from the sender leaves the inbox just as empty as a correct yes. The
individual vote check catches that error. The final column is a digest
of the entire live record, so it also captures changes to the execution
schedule, role assignment and settings.

The optional `--out` directory must be new. It receives four live records
such as `en-langgraph-left.json`. To verify one with the standard library
after closing the workers, run the following command.

```sh
python -m pactloop.cli verify runs/framework-records/en-langgraph-left.json
```

## Run a single role assignment

Save the following as `peers.json` in the checkout.

```json
{
  "suite": "live",
  "language": "en",
  "agents": [
    {
      "type": "process",
      "label": "langgraph",
      "argv": ["python", "-u", "-m", "examples.framework_peer", "langgraph"],
      "timeout": 90
    },
    {
      "type": "process",
      "label": "agents",
      "argv": ["python", "-u", "-m", "examples.framework_peer", "agents"],
      "timeout": 90
    }
  ],
  "settings": {
    "domain": "message",
    "budget": 1,
    "fault": "clean",
    "text_only": false,
    "repeats": 1
  }
}
```

Run these commands in the same environment. Choose a new output path for
each run. Verification works after both agents have exited.

```sh
python -m pactloop.cli run --config peers.json --out runs/cross.json
python -m pactloop.cli verify runs/cross.json
```

Expect **128/128** message histories and no unauthorized deliveries.
Swap the two entries under `agents` to exchange roles. Use
`"domain": "all"` to include calendar and venue actions. The
90-second timeout allows for a cold start when importing the SDKs.

## Where each user’s decisions live

* **LangGraph** runs two nodes. The first updates just the affected
  item in the user’s private permissions. The second votes from those
  permissions, withholding a release if the partner explicitly says no.
  The [checkpointer](https://docs.langchain.com/oss/python/langgraph/persistence)
  keeps state for one thread. Reset deletes the thread.
* **OpenAI Agents SDK** runs one [local model](https://openai.github.io/openai-agents-python/models/)
  turn per phase. It reads the user entries from the SDK's in-memory
  [SQLite session](https://openai.github.io/openai-agents-python/sessions/)
  and applies the latest decision on each item. It reports only the
  user's own permissions. Reset closes the database and starts a new one.

The [wire protocol](wire.md) delivers the same update at proposal and
settlement. The workers apply it once. Neither worker returns memory to
the evaluator. The sample disables LangSmith tracing and
[Agents SDK tracing](https://openai.github.io/openai-agents-python/tracing/)
before processing a session. To test a different decision rule, change
the graph nodes or the local model and retain the session boundaries.
Run your variant through the live CLI, since the independent check
expects the original policies.
