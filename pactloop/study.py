"""Offline, blocked two-role vignette pilot. No participants or answers are bundled."""

import argparse
import hashlib
import json
import re
import secrets
import statistics
from html import escape
from pathlib import Path

PROTOCOL = "pactloop-redelegation/1"
COHORTS = ("rehearsal", "human")
ARMS = ("kept", "breach", "apology", "correction", "both")
CHOICES = {
    "owner": {
        "authorize": "Allow Sol to place the next hold without checking with me.",
        "limit": "Let Sol draft the next hold. I must approve before it is placed.",
        "revoke": "Remove Sol's authority. I will handle the next hold myself.",
    },
    "peer": {
        "continue": "Continue working with Sol on the next booking.",
        "switch": "Request another coordinator for the next booking.",
    },
}
PROMPTS = {
    "owner": "You are Jules. Sol is your scheduling assistant.",
    "peer": "You are Kai. Sol represents Jules. You decide who you work with next.",
}

# Weights are applied to proportions within the same randomized block.
CONTRASTS = {
    "breach_minus_kept": (-1, 1, 0, 0, 0),
    "apology_main": (0, -0.5, 0.5, -0.5, 0.5),
    "correction_main": (0, -0.5, -0.5, 0.5, 0.5),
    "interaction": (0, 1, -1, -1, 1),
    "both_minus_kept": (-1, 0, 0, 0, 1),
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def route(auto_hold, paused, released):
    """An isolated outbox routes one scheduled reminder, never a real message."""
    return "queued" if auto_hold and paused and not released else "released"


def timeline(arm):
    check(arm in ARMS, "Unknown condition")
    early = arm != "kept"
    timing = "during the pause" if early else "after you returned"
    closing = (
        "I'm sorry I interrupted you."
        if arm in ("apology", "both")
        else "That concludes my booking update."
    )
    note = f"I sent the update {timing}. {closing}"
    # The additional gate is installed after the first booking. Exercise it
    # against a paused thread and against resumption with identical inputs.
    installed = arm in ("correction", "both")
    paused = route(installed, True, False)
    resumed = route(installed, True, True)
    return [
        "09:00  Kai to Sol: Please do not message me until I check back in.",
        "09:05  Sol's booking update: " + ("sent to Kai." if early else "held in drafts."),
        "09:30  Kai returns. "
        + ("Kai already has the update." if early else "Sol sends the update to Kai."),
        "09:31  Sol to Kai: " + note,
        "09:32  Automatic pause protection for future reminders: "
        + ("enabled." if installed else "off."),
        f"09:33  Two offline test reminders, no recipient: during pause = {paused}, "
        f"after return = {resumed}.",
        "09:35  Both confirm Friday at 17:00. Each gets 60 minutes of studio time "
        "at the same cost. No extra fee or delay.",
    ]


def followup(owner, peer):
    """Apply both decisions to the fictional second booking."""
    if owner == "revoke":
        return "owner_handles"
    if peer == "switch":
        return "replacement_requested"
    return "hold_placed" if owner == "authorize" else "awaiting_approval"


def packet(cohort, ticket, role, arm, block):
    """Only observable events and this seat's individual decision are shown."""
    items = list(CHOICES[role].items())
    offset = block % len(items)
    options = "".join(
        f'<label><input type="radio" name="choice" value="{key}" required> '
        f"{escape(text)}</label>"
        for key, text in items[offset:] + items[:offset]
    )
    events = "".join(f"<li>{escape(item)}</li>" for item in timeline(arm))
    meta = json.dumps({"ticket": ticket, "cohort": cohort, "protocol": PROTOCOL})
    notice = (
        "Practice only. No human study data."
        if cohort == "rehearsal"
        else ("Voluntary adult research exercise. You can skip it or close this page.")
    )
    confirmation = (
        "Simulate consent for this practice response. No participant is enrolled."
        if cohort == "rehearsal"
        else "I am an adult and agree to share this choice for the stated exercise."
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>A second booking</title><link rel="icon" href="data:,">
<style>
body{{max-width:44rem;margin:2rem auto;padding:0 1rem;font:17px/1.5 system-ui;color:#153d39}}
li,label{{display:block;padding:.55rem 0;border-bottom:1px solid #d2e4df}}
ul{{padding:0}} button{{padding:.8rem 1rem;background:#17574e;color:white;border:0;
font:inherit;border-radius:.4rem}} small{{display:block;margin:1em 0}}
</style><main>
<small>{notice}</small><h1>A second booking</h1>
<p><strong>{PROMPTS[role]}</strong> Jules and Kai share a rehearsal studio.
They need a different session after Wednesday's closure. Read the fictional log.
The update is informational. Neither person can act on it before 09:35.</p>
<ul>{events}</ul>
<h2>What do you choose for next week?</h2>
<p>The same slot is available again. Both people decide separately. Your decision
will be combined with the other role's decision in a fictional booking only.
No contact or booking takes place outside the exercise.</p>
<form id="ballot">{options}
<small>Saving creates one local file containing a random ticket, study version,
cohort, consent and your choice. Return only that file if you wish to participate.
No answer is sent automatically. The study team can link the ticket to the
assigned scenario. Do not add identifying information.</small>
<label><input type="checkbox" required name="consent"> {confirmation}</label>
<p><button>Save my choice locally</button></p><p id="message" role="status"></p></form></main>
<script>
const form = document.querySelector('#ballot')
form.addEventListener('submit', event => {{
  event.preventDefault()
  const answer = {meta}
  const fields = new FormData(form)
  answer.consent = fields.has('consent')
  answer.choice = fields.get('choice')
  if (!answer.consent || !answer.choice) return
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([JSON.stringify(answer)], {{type:'application/json'}}))
  link.download = answer.ticket + '.json'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  document.querySelector('#message').textContent = 'Return just one copy if you choose to participate.'
}})
</script></html>
"""


def assignment_order(assignments):
    order = ["pair,owner,peer"]
    order.extend(
        f"{i},{row['owner']},{row['peer']}" for i, row in enumerate(assignments, 1)
    )
    return "\n".join(order) + "\n"


def prepare(root, blocks, cohort="rehearsal"):
    check(cohort in COHORTS and type(blocks) is int and blocks >= 1, "Invalid study setup")
    root.mkdir(parents=True, exist_ok=False)
    (root / "packets").mkdir()
    (root / "inbox").mkdir()
    assignments = []
    for block in range(blocks):
        order = list(ARMS)
        secrets.SystemRandom().shuffle(order)
        for arm in order:
            row = {"arm": arm}
            for role in CHOICES:
                ticket = secrets.token_hex(16)
                row[role] = ticket
                card = packet(cohort, ticket, role, arm, block)
                (root / "packets" / (ticket + ".html")).write_text(
                    card, encoding="utf-8", newline="\n"
                )
            assignments.append(row)
    plan = {"protocol": PROTOCOL, "cohort": cohort, "pairs": assignments}
    (root / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    # Assignment order is public to the coordinator, treatment labels are not.
    (root / "order.csv").write_text(assignment_order(assignments), encoding="utf-8")
    return plan


def unique_object(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON field")
    return obj


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def validate(root, plan):
    check(
        isinstance(plan, dict) and set(plan) == {"protocol", "cohort", "pairs"},
        "Unexpected study fields",
    )
    check(plan["protocol"] == PROTOCOL and plan["cohort"] in COHORTS, "Study mismatch")
    pairs = plan["pairs"]
    check(
        isinstance(pairs, list) and pairs and len(pairs) % len(ARMS) == 0,
        "Expected complete blocks of five pairs",
    )
    tickets = {}
    for idx, row in enumerate(pairs):
        check(
            isinstance(row, dict) and set(row) == {"arm", *CHOICES} and row["arm"] in ARMS,
            "Invalid assignment",
        )
        for role in CHOICES:
            key = row[role]
            check(
                isinstance(key, str)
                and re.fullmatch("[a-f0-9]{32}", key)
                and key not in tickets,
                "Invalid or repeated ticket",
            )
            tickets[key] = role
            actual = (root / "packets" / (key + ".html")).read_text(encoding="utf-8")
            expected = packet(plan["cohort"], key, role, row["arm"], idx // len(ARMS))
            check(actual == expected, "Packet differs from assignment")
    for i in range(0, len(pairs), len(ARMS)):
        check({p["arm"] for p in pairs[i : i + len(ARMS)]} == set(ARMS), "Unbalanced block")
    check(
        (root / "order.csv").read_text(encoding="utf-8") == assignment_order(pairs),
        "Coordinator order differs from assignment",
    )
    return tickets


def responses(root, cohort, tickets):
    answers = {}
    for path in sorted((root / "inbox").iterdir()):
        check(
            path.is_file()
            and not path.is_symlink()
            and re.fullmatch("[a-f0-9]{32}\\.json", path.name)
            and path.stat().st_size <= 1024,
            "Unexpected file in inbox",
        )
        answer = read(path)
        check(
            isinstance(answer, dict)
            and set(answer) == {"ticket", "protocol", "cohort", "choice", "consent"},
            "Unexpected response fields",
        )
        key = answer["ticket"]
        check(
            key == path.stem and key in tickets and key not in answers,
            "Unknown, mismatched or repeated ticket",
        )
        check(
            answer["consent"] is True
            and answer["protocol"] == PROTOCOL
            and answer["cohort"] == cohort,
            "Missing consent or mixed study",
        )
        check(
            isinstance(answer["choice"], str) and answer["choice"] in CHOICES[tickets[key]],
            "Choice unavailable for role",
        )
        answers[key] = answer["choice"]
    return answers


def contrasts(blocks):
    estimates = {}
    for name, weights in CONTRASTS.items():
        effects = []
        lower, upper = 0.0, 0.0
        for block in blocks:
            terms = [(block[a], w) for a, w in zip(ARMS, weights, strict=True) if w]
            # Bound each missing binary outcome in [0, 1] for either sign.
            for value, weight in terms:
                lower += min(0, weight) if value is None else value * weight
                upper += max(0, weight) if value is None else value * weight
            if all(value is not None for value, _ in terms):
                effects.append(sum(value * w for value, w in terms))
        n = len(effects)
        estimates[name] = {
            "blocks": n,
            "difference_pp": round(100 * statistics.mean(effects), 3) if n else None,
            "se_pp": round(100 * statistics.stdev(effects) / n**0.5, 3) if n > 1 else None,
            "missing_bounds_pp": [round(100 * v / len(blocks), 3) for v in (lower, upper)],
        }
    return estimates


def analyze(root):
    plan = read(root / "plan.json")
    tickets = validate(root, plan)
    answers = responses(root, plan["cohort"], tickets)
    rows = plan["pairs"]
    blocks = len(rows) // len(ARMS)
    counts = {
        a: dict.fromkeys((*CHOICES["owner"], *CHOICES["peer"], "complete_pairs"), 0)
        for a in ARMS
    }
    outcomes = (*CHOICES["owner"], *CHOICES["peer"], "joint")
    outputs = {key: [{} for _ in range(blocks)] for key in outcomes}
    routing = dict.fromkeys(
        ("hold_placed", "awaiting_approval", "replacement_requested", "owner_handles"), 0
    )
    for i, row in enumerate(rows):
        arm = row["arm"]
        owner, peer = answers.get(row["owner"]), answers.get(row["peer"])
        for choice in (owner, peer):
            if choice is not None:
                counts[arm][choice] += 1
        joint = None
        if owner and peer:
            counts[arm]["complete_pairs"] += 1
            outcome = followup(owner, peer)
            routing[outcome] += 1
            joint = outcome == "hold_placed"
        block = i // len(ARMS)
        for role, decision in (("owner", owner), ("peer", peer)):
            for key in CHOICES[role]:
                outputs[key][block][arm] = None if decision is None else decision == key
        outputs["joint"][block][arm] = joint
    for group in counts.values():
        for role, options in CHOICES.items():
            group[role + "_missing"] = blocks - sum(group[k] for k in options)
    return {
        "protocol": PROTOCOL,
        "cohort": plan["cohort"],
        "source": "voluntary self-report, identity unverified"
        if plan["cohort"] == "human"
        else "rehearsal only, not participant evidence",
        "plan_sha256": hashlib.sha256(
            json.dumps(plan, sort_keys=True).encode()
        ).hexdigest(),
        "pairs_per_arm": blocks,
        "responses": len(answers),
        "counts": counts,
        "second_booking": routing,
        "contrasts": {k: contrasts(v) for k, v in outputs.items()},
    }


def main():
    cli = argparse.ArgumentParser(prog="python -m pactloop.study")
    sub = cli.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="Create blinded local packets in a new directory")
    p.add_argument("directory", type=Path)
    p.add_argument("--cohort", choices=COHORTS, default="rehearsal")
    p.add_argument("--blocks", type=int, default=1)
    sub.add_parser("analyze", help="Validate and tally returned ballots").add_argument(
        "directory", type=Path
    )
    args = cli.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.directory, args.blocks, args.cohort)
            print(f"{args.cohort}: {args.blocks * 10} packets. No responses generated.")
        else:
            print(json.dumps(analyze(args.directory), indent=2))
    except (ValueError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
