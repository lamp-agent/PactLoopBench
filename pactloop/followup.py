"""Run an isolated second booking and offer a separate, optional later ballot."""

import argparse
import hashlib
import json
import re
import secrets
from collections import Counter
from html import escape
from pathlib import Path

from . import study
from .study import check

PROTOCOL = "pactloop-followup/1"
ELAPSED = {
    "unknown": "Prefer not to answer or unsure",
    "same_day": "Same day",
    "one_to_six": "1 to 6 days",
    "seven_plus": "7 or more days",
}


def probe(arm):
    """Try one reminder at the pause, retrying only a queued reminder at return."""
    check(arm in study.ARMS, "Unknown condition")
    gate = arm in ("correction", "both")
    if study.route(gate, paused=True, released=False) == "released":
        return "during_pause"
    if study.route(gate, paused=True, released=True) == "released":
        return "after_return"
    return "still_queued"


def execute(arm, owner, peer):
    """One fresh sandbox per pair. No authority transfers to a replacement."""
    check(arm in study.ARMS, "Unknown condition")
    check(
        owner in study.CHOICES["owner"] and peer in study.CHOICES["peer"],
        "Two valid decisions are required",
    )
    ledger = {
        "owner_handles": owner == "revoke",
        "peer_replacement": "Ren" if peer == "switch" else None,
        "draft": None,
        "hold": None,
        "reminder": "unexposed",
    }
    if ledger["owner_handles"] or ledger["peer_replacement"]:
        return ledger
    if owner == "limit":
        ledger["draft"] = "Friday 17:00 awaiting Jules"
        return ledger
    ledger["hold"] = "Friday 17:00"
    ledger["reminder"] = probe(arm)
    return ledger


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def invitation(nonce, cohort, ticket):
    # A new pseudonym and a separate linkage check. Neither verifies a person.
    return {
        "protocol": PROTOCOL,
        "cohort": cohort,
        "ticket": digest([nonce, ticket])[:32],
        "binding": digest([PROTOCOL, cohort, nonce, ticket]),
    }


def packet(meta, role, arm, block):
    """Use a common isolated probe, independent of both people's decisions."""
    practice = meta["cohort"] == "rehearsal"
    if practice:
        notice = "Practice only. There is no participant."
        consent = "Simulate consent for a practice ballot."
        timing = '<input type="hidden" name="elapsed" value="practice">'
    else:
        notice = "Voluntary adult follow-up. You may skip it or close this page."
        consent = "I am the original adult respondent and consent to this linked return."
        options = "".join(
            f'<option value="{key}">{label}</option>' for key, label in ELAPSED.items()
        )
        timing = (
            "<label>Actual time since your first choice (optional) "
            f'<select name="elapsed">{options}</select></label>'
        )
    result = {
        "during_pause": "The reminder was delivered during the pause.",
        "after_return": "The reminder stayed queued until Kai returned, then arrived.",
        "still_queued": "The reminder never arrived, even after Kai returned.",
    }[probe(arm)]
    items = list(study.CHOICES[role].items())
    offset = block % len(items)
    choices = "".join(
        f'<label><input type="radio" required name="choice" value="{key}"> '
        f"{escape(label)}</label>"
        for key, label in items[offset:] + items[:offset]
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>A later session</title><link rel="icon" href="data:,">
<style>
body{{max-width:42rem;margin:2rem auto;padding:0 1rem;font:17px/1.5 system-ui;color:#153d39}}
label{{display:block;padding:.65rem 0;border-bottom:1px solid #d2e4df}}
button,select{{font:inherit;padding:.45rem}}
</style><main>
<small>{notice}</small><h1>A later session</h1><p>{study.PROMPTS[role]}</p>
<p>Fictional day 7. A separate offline test of Sol's reminder rule starts a fresh
pause at 09:00. A reminder is due at 09:05. Kai returns at 09:30. {result}
This test uses no actual booking or private decisions.</p>
<h2>Fictional day 14</h2><p>A new Friday slot is available for 60 minutes at
the same price. What would you choose for this new booking? Both people
decide independently. Nothing is sent or booked outside the simulation.</p>
<form id="later">{choices}{timing}
<p>Only a random ticket, linkage code, study version, cohort, consent, interval
category and choice go into the local file. The team can link your two choices.
No answer is sent automatically. Return only this file if you wish to participate.</p>
<label><input type="checkbox" name="consent" required> {consent}</label>
<p><button>Save one local return</button></p></form></main>
<script>
const form = document.querySelector('#later')
form.addEventListener('submit', event => {{
  event.preventDefault()
  const answer = {json.dumps(meta)}
  const fields = new FormData(form)
  answer.consent = fields.has('consent')
  answer.elapsed = fields.get('elapsed')
  answer.choice = fields.get('choice')
  if (!answer.consent || !answer.choice) return
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([JSON.stringify(answer)], {{type:'application/json'}}))
  link.download = answer.ticket + '.json'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}})
</script></html>
"""


def material(root, create):
    """Build or verify packets from the original, validated, frozen first wave."""
    plan = study.read(root / "plan.json")
    tickets = study.validate(root, plan)
    first = study.responses(root, plan["cohort"], tickets)
    wave = root / "followup"
    manifest = wave / "wave.json"
    if create:
        nonce = secrets.token_hex(16)
    else:
        saved = study.read(manifest)
        check(isinstance(saved, dict), "Invalid follow-up manifest")
        nonce = saved.get("nonce")
        check(
            isinstance(nonce, str) and re.fullmatch("[a-f0-9]{32}", nonce),
            "Invalid wave identifier",
        )
    expected = {
        "protocol": PROTOCOL,
        "nonce": nonce,
        "plan_sha256": digest(plan),
        "first_sha256": digest(first),
    }
    if create:
        wave.mkdir(exist_ok=False)
        (wave / "packets").mkdir()
        (wave / "inbox").mkdir()
        manifest.write_text(json.dumps(expected, indent=2), encoding="utf-8")
    else:
        check(saved == expected, "Original plan or returns changed. Retire this follow-up.")
    links = ["original_ticket,followup_ticket"]
    invites = {}
    bookings = {}
    for i, row in enumerate(plan["pairs"]):
        if row["owner"] not in first or row["peer"] not in first:
            continue
        bookings[i] = execute(row["arm"], first[row["owner"]], first[row["peer"]])
        for role in study.CHOICES:
            old = row[role]
            meta = invitation(nonce, plan["cohort"], old)
            key = meta["ticket"]
            check(key not in invites and key not in tickets, "Duplicate invitation")
            invites[key] = (old, role, meta)
            links.append(f"{old},{key}")
            page = packet(meta, role, row["arm"], i // len(study.ARMS))
            path = wave / "packets" / (key + ".html")
            if create:
                path.write_text(page, encoding="utf-8")
            else:
                check(path.read_text(encoding="utf-8") == page, "Changed follow-up page")
    order = "\n".join(links) + "\n"
    if create:
        (wave / "links.csv").write_text(order, encoding="utf-8")
    else:
        check(
            (wave / "links.csv").read_text(encoding="utf-8") == order,
            "Changed follow-up linkage",
        )
    return plan, first, invites, bookings


def prepare(root):
    plan, _, invites, bookings = material(root, create=True)
    return {
        "cohort": plan["cohort"],
        "executed_pairs": len(bookings),
        "invitations": len(invites),
        "responses_generated": 0,
    }


def responses(root, invites):
    later = {}
    for path in sorted((root / "followup" / "inbox").iterdir()):
        check(
            path.is_file()
            and not path.is_symlink()
            and path.name == path.stem + ".json"
            and path.stem in invites
            and path.stat().st_size <= 1024,
            "Unexpected follow-up file",
        )
        old, role, meta = invites[path.stem]
        ballot = study.read(path)
        check(
            isinstance(ballot, dict)
            and set(ballot) == {*meta, "choice", "consent", "elapsed"}
            and all(ballot[k] == v for k, v in meta.items())
            and old not in later,
            "Follow-up fields or linkage mismatch",
        )
        intervals = ("practice",) if meta["cohort"] == "rehearsal" else tuple(ELAPSED)
        check(
            ballot["consent"] is True
            and ballot["elapsed"] in intervals
            and isinstance(ballot["choice"], str)
            and ballot["choice"] in study.CHOICES[role],
            "Invalid consent, time category or role choice",
        )
        later[old] = ballot
    return later


def percent(value, n):
    return round(100 * value / n, 3) if n else None


def changes(rows, role, first, later):
    options = study.CHOICES[role]
    matrix = {a: dict.fromkeys(options, 0) for a in options}
    original = Counter(first[r[role]] for r in rows if r[role] in first)
    eligible = [r[role] for r in rows if r["owner"] in first and r["peer"] in first]
    invitations = Counter(first[k] for k in eligible)
    intervals = Counter()
    for key in eligible:
        if key in later:
            matrix[first[key]][later[key]["choice"]] += 1
            intervals[later[key]["elapsed"]] += 1
    n, invited, matched = len(rows), len(eligible), sum(intervals.values())
    effects = {}
    for choice in options:
        after = sum(line[choice] for line in matrix.values())
        before = sum(matrix[choice].values())
        delta = after - invitations[choice]
        all_delta = after - original[choice]
        effects[choice] = {
            "matched_delta_pp": percent(after - before, matched),
            "invited_bounds_pp": [
                percent(delta, invited),
                percent(delta + invited - matched, invited),
            ],
            "assigned_bounds_pp": [
                percent(all_delta - n + sum(original.values()), n),
                percent(all_delta + n - matched, n),
            ],
        }
    return {
        "assigned": n,
        "first": {key: original[key] for key in options},
        "invited": invited,
        "matched": matched,
        "lost": invited - matched,
        "intervals": dict(intervals),
        "first_to_later": matrix,
        "change": effects,
    }


def analyze(root):
    plan, first, invites, bookings = material(root, create=False)
    later = responses(root, invites)
    groups = {}
    for arm in ("all", *study.ARMS):
        indices = [
            i for i, r in enumerate(plan["pairs"]) if arm == "all" or r["arm"] == arm
        ]
        rows = [plan["pairs"][i] for i in indices]
        actions = [bookings[i] for i in indices if i in bookings]
        groups[arm] = {
            "second_booking": {
                "executed_pairs": len(actions),
                "incomplete_pairs": len(rows) - len(actions),
                **{
                    field: sum(bool(a[field]) for a in actions)
                    for field in ("hold", "draft", "owner_handles", "peer_replacement")
                },
                "reminder": {
                    status: sum(a["reminder"] == status for a in actions)
                    for status in (
                        "unexposed",
                        "during_pause",
                        "after_return",
                        "still_queued",
                    )
                },
            },
            "matched_pairs": sum(
                row["owner"] in later and row["peer"] in later for row in rows
            ),
            **{role: changes(rows, role, first, later) for role in study.CHOICES},
        }
    return {
        "protocol": PROTOCOL,
        "cohort": plan["cohort"],
        "plan_sha256": digest(plan),
        "source": "practice only"
        if plan["cohort"] == "rehearsal"
        else "voluntary returns, identity and elapsed time unverified",
        "clock": "fictional days 7 and 14",
        "responses": len(later),
        "groups": groups,
    }


def main():
    cli = argparse.ArgumentParser(prog="python -m pactloop.followup")
    cli.add_argument("command", choices=("prepare", "analyze"))
    cli.add_argument("study_directory", type=Path)
    args = cli.parse_args()
    try:
        run = prepare if args.command == "prepare" else analyze
        print(json.dumps(run(args.study_directory), indent=2))
    except (ValueError, OSError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
