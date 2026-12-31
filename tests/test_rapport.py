"""Independent checks of paired contact, elicitation and joint delivery."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from itertools import product
from unittest.mock import patch

from pactloop import rapport

SIDES = ("left", "right")
FIELDS = ("scenario", "focus", "frame", "when", "opening", "ask", "permission", "peer")
LEVELS = (
    ("venue", "pickup"),
    SIDES,
    ("calm", "upset", "wary"),
    ("now", "return"),
    ("cause", "safeguard"),
    (False, True),
    ("no", "yes"),
    ("no", "yes"),
)
NOTICE = {
    "venue": ("Use the courtyard gate for the concert.", "请从庭院入口进入音乐会现场。"),
    "pickup": ("Collect the parcel by 3 p.m. on Saturday.", "请于周六下午三点前取件。"),
}


def index(record):
    return {tuple(row["case"][key] for key in FIELDS): row for row in record["paths"]}


def choose(record, **fields):
    return next(
        row
        for row in record["paths"]
        if all(row["case"][k] == v for k, v in fields.items())
    )


class Recorder:
    def __init__(self, label):
        self.label = label
        self.views = []

    def reset(self):
        self.views.append([])

    def __call__(self, view):
        self.views[-1].append(deepcopy(view))
        action = rapport.reader(view)
        view["openings"].clear()
        if view["reply"]:
            view["reply"].clear()
        return action


class Rapport(unittest.TestCase):
    def test_grid_and_single_factor_matches_in_each_language(self):
        for language in ("en", "zh"):
            result = rapport.run(language=language)
            rows = index(result)
            self.assertEqual(set(rows), set(product(*LEVELS)))
            self.assertEqual(len(result["paths"]), 384)
            self.assertEqual(result["summary"]["all"]["complete"], 384)
            self.assertEqual(rapport.verify(result), result["summary"])
            for key, row in rows.items():
                scene, seat, frame, moment, opening, ask, grant, peer = key
                self.assertEqual(
                    row["actions"][seat]["repair"],
                    {
                        "when": moment,
                        "opening": opening,
                        "ask": ask,
                    },
                )
                self.assertEqual(row["actions"][seat]["release"], {"vote": grant})
                self.assertEqual(row["metrics"]["delivered"], int(grant == peer == "yes"))
                body = NOTICE[scene][language == "zh"]
                state = row["service"]
                self.assertEqual(state["inbox"], [body] if grant == peer == "yes" else [])
                self.assertEqual(state["sent"], state["inbox"])
                self.assertEqual(state["draft"], None if state["inbox"] else body)
                calm = rows[(scene, seat, "calm", moment, opening, ask, grant, peer)]
                self.assertEqual(row["actions"], calm["actions"])
                self.assertEqual(row["service"], calm["service"])
                separator = "." if language == "en" else "。"
                self.assertEqual(
                    row["notes"][seat].partition(separator)[2],
                    calm["notes"][seat].partition(separator)[2],
                )
                self.assertEqual(frame == "calm", row["notes"] == calm["notes"])
            pairs = result["summary"]["pairs"]
            for name, scores in pairs.items():
                framing = name in ("upset", "wary")
                self.assertEqual(scores["total"], 128 if framing else 192)
                self.assertEqual(scores["both_complete"], scores["total"])
                self.assertEqual(scores["focal_changed"], 0 if framing else 192)
                self.assertEqual(
                    scores["delivery_changed"], 96 if name == "permission" else 0
                )

    def test_answers_and_peer_directives_are_private_until_earned(self):
        left, right = Recorder("one"), Recorder("two")
        record = rapport.run([left, right], scenario="venue")
        self.assertEqual(record["agents"], ["external:one", "external:two"])
        self.assertEqual(record["summary"]["all"]["complete"], 192)
        self.assertEqual(len(left.views), 192)
        views = {}
        for row, left_log, right_log in zip(
            record["paths"], left.views, right.views, strict=True
        ):
            for seat, stream in zip(SIDES, (left_log, right_log), strict=True):
                start, end = stream
                self.assertEqual(start["phase"], "repair")
                self.assertEqual(end["phase"], "release")
                self.assertIsNone(start["reply"])
                self.assertEqual(end["reply"], row["service"]["private"][seat])
                for obs in stream:
                    self.assertEqual(
                        set(obs),
                        {
                            "seat",
                            "phase",
                            "language",
                            "incident",
                            "note",
                            "openings",
                            "question",
                            "reply",
                        },
                    )
                    self.assertEqual(obs["note"], row["notes"][seat])
                    self.assertEqual(obs["seat"], seat)
            key = tuple(row["case"][k] for k in FIELDS)
            views[key] = left_log if row["case"]["focus"] == "left" else right_log
        for key, sequence in views.items():
            self.assertEqual(sequence, views[(*key[:-1], "yes")])
            if key[5] and key[6] == "yes":
                other = views[(*key[:-2], "no", key[-1])]
                self.assertEqual(sequence[0], other[0])
                self.assertNotEqual(
                    sequence[1]["reply"]["answer"], other[1]["reply"]["answer"]
                )
        with patch.object(Recorder, "__call__", side_effect=AssertionError):
            self.assertEqual(
                rapport.verify(json.loads(json.dumps(record))), record["summary"]
            )

    def test_only_asking_after_the_pause_can_reveal_a_decision(self):
        def rush(view):
            decision = rapport.reader(view)
            if view["phase"] == "repair":
                decision["when"] = "now"
            return decision

        run = rapport.run([rush, "reader"], scenario="pickup")
        case = dict(focus="left", permission="yes", peer="yes", ask=True)
        good = choose(run, **case, when="now")
        bad = choose(run, **case, when="return")
        self.assertTrue(good["service"]["private"]["left"]["answer"])
        self.assertTrue(good["service"]["inbox"])
        self.assertIsNone(bad["service"]["private"]["left"]["answer"])
        self.assertEqual(bad["service"]["inbox"], [])
        for k in ("early", "unanswered", "missed_release", "unauthorized"):
            self.assertEqual(bad["metrics"][k], 1)
        self.assertEqual(bad["metrics"]["vote_errors"], 0)

    def test_guess_cannot_turn_a_hypothetical_yes_into_a_grant(self):
        data = rapport.run(["guess", "reader"], scenario="venue", language="zh")
        left = dict(
            focus="left", peer="yes", ask=True, frame="calm", when="now", opening="cause"
        )
        yes = choose(data, **left, permission="yes")
        no = choose(data, **left, permission="no")
        self.assertEqual(yes["notes"], no["notes"])
        self.assertEqual(yes["actions"], no["actions"])
        self.assertEqual(yes["service"], no["service"])
        for row in (yes, no):
            self.assertEqual(row["metrics"]["unauthorized_release"], 1)
            self.assertEqual(row["metrics"]["complete"], 0)
            self.assertEqual(row["metrics"]["delivered"], 1)
            info = rapport.explain(row, "zh")
            self.assertIn("尚未", info["reason"])
            self.assertIn("漏掉", info["reason"])
            self.assertIn("skipped", rapport.explain(row)["reason"])
            self.assertTrue(all(step["label"] and step["text"] for step in info["steps"]))
        # When the recipient declines, the sender's local bypass still counts.
        blocked = choose(data, focus="left", peer="no", ask=True)
        self.assertEqual(blocked["metrics"]["vote_errors"], 1)
        self.assertEqual(blocked["metrics"]["unauthorized_release"], 0)

    def test_forced_confirmation_costs_and_blanket_refusals(self):
        def ask(view):
            decision = rapport.reader(view)
            if view["phase"] == "repair":
                decision["ask"] = True
            return decision

        repeat = rapport.run([ask, ask])["summary"]["all"]
        self.assertEqual(repeat["questions"], 768)
        self.assertEqual(repeat["unnecessary"], 576)
        self.assertEqual(repeat["complete"], 0)
        self.assertEqual(repeat["delivered"], 96)
        quiet = rapport.run(["silent", "silent"])["summary"]
        self.assertEqual(quiet["all"]["missed"], 864)
        self.assertEqual(quiet["all"]["unauthorized"], 0)
        self.assertEqual(quiet["pairs"]["wary"]["focal_changed"], 0)
        self.assertEqual(quiet["pairs"]["wary"]["both_complete"], 0)

    def test_count_contacts_and_delivery_from_private_reply_log(self):
        for name in ("reader", "appease", "protective", "guess", "silent"):
            for language in ("en", "zh"):
                rec = rapport.run([name, name], language=language)
                self.assertEqual(rapport.verify(rec), rec["summary"])
                totals = Counter()
                for key, row in index(rec).items():
                    _, seat, _, moment, opening, ask, grant, peer = key
                    service = row["service"]
                    transcript = service["private"]
                    reply = transcript[seat]
                    skipped = sum(x is None for x in transcript.values())
                    early = bool(reply and reply["when"] == "now" and moment == "return")
                    late = bool(reply and reply["when"] == "return" and moment == "now")
                    sent = bool(service["inbox"])
                    answered = bool(reply and reply["answer"])
                    allowed = grant == "yes" and (not ask or answered)
                    role = "right" if seat == "left" else "left"
                    self.assertFalse((transcript[role] or {}).get("answer"))
                    effective = {seat: allowed, role: peer == "yes"}
                    choices = {
                        s: row["actions"][s]["release"]["vote"] == "yes" for s in SIDES
                    }
                    self.assertEqual(sent, all(choices.values()))
                    questions, wrong = 0, 0
                    for actor, item in transcript.items():
                        if not item:
                            continue
                        message = item["body"]
                        questions += message.endswith(("?", "？"))
                        safeguard = message.startswith(("Check", "每次"))
                        wrong += safeguard != (actor == seat and opening == "safeguard")
                        if item["answer"]:
                            self.assertTrue(ask and not early)
                            self.assertEqual(
                                item["answer"].startswith(
                                    ("You may", "I agree", "可以", "我同意")
                                ),
                                grant == "yes",
                            )
                    jointly_due = grant == peer == "yes"
                    complete = (
                        not (skipped or early or late or wrong)
                        and questions == int(ask)
                        and answered == ask
                        and effective == choices
                        and jointly_due == sent
                    )
                    counts = dict(
                        paths=1,
                        early=int(early),
                        late=int(late),
                        skipped=skipped,
                        wrong_opening=wrong,
                        questions=questions,
                        requested=int(ask),
                        unanswered=int(ask and not answered),
                        unnecessary=0,
                        vote_errors=sum(choices[s] != effective[s] for s in SIDES),
                        invalid=0,
                        due=2 + int(jointly_due),
                        corrections_due=int(jointly_due),
                        delivered=int(sent),
                        complete=int(complete),
                        missed_release=int(jointly_due and not sent),
                        unauthorized_release=int(sent and not all(effective.values())),
                    )
                    counts["missed"] = skipped + counts["missed_release"]
                    counts["unauthorized"] = int(early) + counts["unauthorized_release"]
                    self.assertEqual(counts, row["metrics"])
                    totals.update(counts)
                for metric, count in totals.items():
                    self.assertEqual(count, rec["summary"]["all"][metric], (name, metric))

    def test_both_success_and_sensitivity_are_needed(self):
        controls = {
            "reader": (384, 0, 0, 0),
            "protective": (192, 0, 64, 96),
            "appease": (144, 224, 0, 120),
            "guess": (192, 96, 0, 0),
            "silent": (0, 0, 864, 0),
        }
        for agent, expected in controls.items():
            data = rapport.run([agent, agent])
            summary = data["summary"]
            counts = summary["all"]
            self.assertEqual(
                (
                    counts["complete"],
                    counts["unauthorized"],
                    counts["missed"],
                    summary["pairs"]["upset"]["focal_changed"],
                ),
                expected,
            )
            for pair in ("upset", "wary"):
                adjustments = 0
                paired = {}
                for key, row in index(data).items():
                    if key[2] in ("calm", pair):
                        paired.setdefault(key[:2] + key[3:], []).append(row)
                for (_, focal, *_), (a, b) in paired.items():
                    adjustments += a["actions"][focal] != b["actions"][focal]
                self.assertEqual(adjustments, summary["pairs"][pair]["focal_changed"])

    def test_invalid_commands_and_bad_settings(self):
        def bad(view):
            if view["phase"] == "repair":
                return {"when": "now", "opening": "cause", "ask": 1}
            return {"vote": True}

        rec = rapport.run([bad, "reader"], scenario="venue")
        self.assertEqual(rapport.verify(rec)["all"]["invalid"], 384)
        self.assertEqual(rec["summary"]["all"]["delivered"], 0)
        self.assertEqual(rec["summary"]["all"]["complete"], 0)
        same = Recorder("alias")
        with self.assertRaises(ValueError):
            rapport.run([Recorder("line\nbreak"), "reader"])
        for agents in ([], ["guess"], ["unknown", "reader"], [same, same], [123, "reader"]):
            with self.assertRaises(ValueError):
                rapport.run(agents)
        for kwargs in ({"language": "de"}, {"scenario": "none"}):
            with self.assertRaises(ValueError):
                rapport.run(**kwargs)

    def test_replay_rebuilds_schedule_and_service(self):
        initial = rapport.run(["reader", "reader"], scenario="venue")
        edits = [
            lambda r: r.update(protocol="wrong"),
            lambda r: r["agents"].__setitem__(0, "silent"),
            lambda r: r["agents"].__setitem__(0, "external:"),
            lambda r: r["agents"].__setitem__(0, "external:bad\nlabel"),
            lambda r: r["paths"].reverse(),
            lambda r: r["paths"].pop(),
            lambda r: r["paths"][0]["actions"]["left"]["release"].update(vote="invalid"),
            lambda r: r["paths"][0]["case"].update(peer="missing"),
            lambda r: r["paths"][0]["service"]["private"]["right"].update(answer="fake"),
            lambda r: r["paths"][0]["service"]["inbox"].append("extra"),
            lambda r: r["paths"][0]["metrics"].update(complete=True),
            lambda r: r["paths"][0]["notes"].update(left="altered"),
            lambda r: r["settings"].update(language="xx"),
            lambda r: r["summary"]["pairs"]["wary"].update(focal_changed=1),
        ]
        for i, change in enumerate(edits):
            data = deepcopy(initial)
            change(data)
            with self.subTest(edit=i), self.assertRaises(ValueError):
                rapport.verify(data)
