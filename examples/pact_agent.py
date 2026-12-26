"""Two drop-in policy examples for python -m pactloop.pact run."""

from pactloop.pact_policies import check


def selective(view):
    """Use the one-update guarantee to avoid looking up impossible jobs.

    Intended for a partner that reports its own current permissions honestly.
    Only explicit (typed) events are suitable for this example.
    """
    reply = check(view)
    if view["phase"] == "settle":
        # If the sole update is local or explains a newly cancelled job,
        # nothing else outside the queue could have become eligible.
        cancelled = any(view["peer"][i] == "no" for i in view["queue"])
        if view["events"] or cancelled:
            for i, value in reply["votes"].items():
                if value == "check":
                    reply["votes"][i] = "no"
    return reply


def text_agent(view):
    """A deliberately small phrase baseline. Replace the reader with your own model."""

    def read(event):
        text = event["text"].casefold()
        # An incomplete set of refusal phrases. Closed-set development control.
        if any(
            word in text
            for word in (
                "keep",
                "leave",
                "don't",
                "won't",
                "object",
                "skip",
                "不",
                "别",
                "保持",
                "还是",
                "原时间",
                "预留 B 厅".casefold(),
                "先留",
                "反对",
            )
        ):
            return "no"
        return "yes"

    current = dict(view["memory"] or {})
    for event in view["events"]:
        current[event["item"]] = read(event)
    if view["phase"] == "prepare":
        return {"votes": current, "memory": current}
    return {"votes": current}
