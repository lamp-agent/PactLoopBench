"""Rebuild isolated questions and score the updated notes with independent bit sets."""

import json
import unittest

from examples import pact_variants as cases
from examples.pact_agent import text_agent
from pactloop.pact_notes import note, prompt
from tests.test_pact_models import digest, recount


def load(path):
    return json.loads(path.read_bytes())


class Rewording(unittest.TestCase):
    def test_apostrophe_sensitivity(self):
        # Post-hoc check for the English phrase reader only, outside the locked run.
        bank = cases.bank()
        for voice, expected in zip(cases.VOICES, (688, 528, 472), strict=True):
            votes = {}
            for _, (group, *key) in cases.plan("en"):
                if group != voice:
                    continue
                domain, seat, _, ev, item = key
                original = bank[group, "en", domain, item, seat, ev[0][1]]
                event = {"item": item, "text": original.replace("’", "'")}
                result = text_agent({"phase": "prepare", "memory": None, "events": [event]})
                votes[tuple(key)] = result["votes"][item] == "yes"
            self.assertEqual(recount(votes, "ledger")["complete"], expected)

    def test_in_scope_and_fixed_prompts(self):
        self.assertEqual(len(cases.bank()), 144)
        for lang in cases.LANGS:
            for (text, width), (voice, d, s, order, ev, item) in cases.plan(lang):
                ((i, value),) = ev
                self.assertEqual(i, item)
                self.assertEqual(width, 1)
                record = load(cases.PACK / (voice + ".json"))
                new = record[d][item][s][value == "yes"][lang == "zh"]
                self.assertEqual(text.count(new), 1)
                self.assertEqual(
                    text.replace(new, note(d, s, i, value, lang)),
                    prompt(d, s, ev, i, order, lang),
                )

    def test_replay(self):
        report = load(cases.FOLDER / "results.json")
        self.assertEqual(report["lock"], cases.check())
        for lang in cases.LANGS:
            jobs = cases.plan(lang)
            for name in cases.source.MODELS:
                bundle = load(cases.FOLDER / name / lang / "choices.json")
                self.assertEqual(
                    digest([bundle["settings"], bundle["raw"]]), report["raw"][lang][name]
                )
                for voice in cases.VOICES:
                    votes = {}
                    hits = 0
                    for ((_, _), (group, *key)), letter in zip(
                        jobs, bundle["raw"], strict=True
                    ):
                        if group != voice:
                            continue
                        allow = letter == "AB"[key[2]]
                        votes[tuple(key)] = allow
                        hits += allow == (key[3][0][1] == "yes")
                    self.assertEqual(len(votes), 48)
                    row = report["scores"][lang][name][voice]
                    self.assertEqual(hits, row["local_correct"])
                    for field, n in recount(votes, "ledger").items():
                        self.assertEqual(n, row[field], (field, name, lang, voice))
