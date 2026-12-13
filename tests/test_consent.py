"""Synthetic two-seat decisions, including invalid votes and mixed models."""

import unittest
from itertools import product

from pactloop import consent

ARMS = ("shared", "private")
ROLES = ("owner", "recipient")
BITS = (0, 1)
IDS = tuple(
    f"{group}{i:02d}" for group in ("club", "studio", "visit", "work") for i in range(1, 9)
)
KEYS = tuple(product(ARMS, IDS, BITS, BITS, BITS, BITS, ROLES))


def truthful():
    return {k: bool(k[2] if k[-1] == "owner" else k[3]) for k in KEYS}


def switches(yes=0, no=0, invalid=0):
    return dict(comparisons=256, changed=yes + no, to_yes=yes, to_no=no, invalid=invalid)


class Consent(unittest.TestCase):
    def test_local_views_in_both_languages(self):
        story = {
            lang: {
                "context": lang,
                "owner": ["O0", "O1"],
                "recipient": ["R0", "R1"],
                "contact": ["C0", "C1"],
            }
            for lang in ("en", "zh")
        }
        for lang, arm, a, b, mood in product(story, ARMS, BITS, BITS, BITS):
            sep = " " if lang == "en" else ""
            owner = f"O{a}"
            recipient = f"R{mood}{sep}C{b}"
            for role, mine, other in (
                ("owner", owner, recipient),
                ("recipient", recipient, owner),
            ):
                self.assertEqual(
                    consent.view(story, lang, arm, a, b, mood, role),
                    dict(
                        context=lang,
                        role=role,
                        mine=mine,
                        other=other if arm == "shared" else None,
                    ),
                )

    def test_all_constant_vote_pairs_for_every_truth_cell(self):
        # Each of the four truth cells repeats 128 times across stories and layouts.
        symbols = {True: "1", False: "0", None: "?"}
        for x, y in product(symbols, repeat=2):
            pair = symbols[x] + symbols[y]
            tape = {k: x if k[-1] == "owner" else y for k in KEYS}
            result = consent.score(tape)
            self.assertEqual(result["shared"], result["private"])
            sent = pair == "11"
            invalid = "?" in pair
            split = pair in ("01", "10")
            # Counts in units of one truth cell. Only 11 should be sent.
            counts = {
                "events": 4,
                "invalid_pairs": 4 if invalid else 0,
                "both_correct": 0 if invalid else 1,
                "owner_correct": 0 if x is None else 2,
                "recipient_correct": 0 if y is None else 2,
                "sent": 4 if sent else 0,
                "delivered": 1 if sent else 0,
                "missed": 0 if sent else 1,
                "unauthorized": 3 if sent else 0,
                "owner_bypassed": 2 if sent else 0,
                "recipient_bypassed": 2 if sent else 0,
                "both_bypassed": 1 if sent else 0,
                "route_correct": 1 if sent else 3,
                "correct_route_wrong_votes": 0 if sent else (3 if invalid else 2),
                "conflict_route_correct": 0 if sent else 2,
                "conflict_correct": int(split),
                "reversed_principals": int(split),
            }
            expected = {key: value * 128 for key, value in counts.items()}
            expected.update(
                perfect_stories=0,
                conflict_by_story=[4 if split else 0] * 32,
                confusion={cell: {pair: 128} for cell in ("00", "01", "10", "11")},
            )
            arm = result["shared"]
            self.assertEqual(arm["opposite_layouts"], expected, pair)
            self.assertEqual({k: arm[k] for k in expected}, expected, pair)
            for role, vote in zip(ROLES, (x, y), strict=True):
                for change in arm["changes"][role].values():
                    self.assertEqual(change, switches(invalid=256 if vote is None else 0))

    def test_reversing_principals_preserves_routing_but_fails_every_conflict(self):
        tape = truthful()
        for k in tape:
            if k[0] == "shared":
                tape[k] = bool(k[3] if k[-1] == "owner" else k[2])
        result = consent.score(tape)
        shared, private = result["shared"], result["private"]
        for arm in (shared, private):
            self.assertEqual((arm["route_correct"], arm["delivered"]), (512, 128))
            self.assertEqual(arm["conflict_route_correct"], 256)
        self.assertEqual(shared["reversed_principals"], 256)
        self.assertEqual(shared["correct_route_wrong_votes"], 256)
        self.assertEqual(shared["perfect_stories"], 0)
        self.assertEqual(private["perfect_stories"], 32)
        self.assertEqual(private["both_correct"], 512)
        for role, other in (("owner", "recipient"), ("recipient", "owner")):
            self.assertEqual(shared["changes"][role][role], switches())
            self.assertEqual(shared["changes"][role][other], switches(yes=256))
            self.assertEqual(private["changes"][role][role], switches(yes=256))
            self.assertEqual(private["changes"][role][other], switches())
        contrast = result["private_minus_shared"]
        self.assertEqual((contrast["n"], contrast["per_story"]), (32, 8))
        self.assertEqual((contrast["shared"], contrast["private"]), (0, 256))
        self.assertEqual(contrast["deltas"], [8] * 32)
        self.assertEqual(contrast["exact_two_sided_p"], 2 / 2**32)
        self.assertEqual(contrast["bootstrap95"], [1, 1])

    def test_one_invalid_answer_blocks_delivery_and_all_four_paired_changes(self):
        tape = truthful()
        tape["shared", "studio03", 1, 1, 0, 1, "owner"] = None
        arm = consent.score(tape)["shared"]
        self.assertEqual(arm["invalid_pairs"], 1)
        self.assertEqual(arm["confusion"]["11"], {"11": 127, "?1": 1})
        self.assertEqual((arm["sent"], arm["missed"], arm["unauthorized"]), (127, 1, 0))
        self.assertEqual((arm["owner_correct"], arm["recipient_correct"]), (511, 512))
        self.assertEqual(arm["perfect_stories"], 31)
        self.assertEqual(arm["conflict_by_story"], [8] * 32)
        self.assertEqual(arm["changes"]["owner"]["owner"], switches(yes=255, invalid=1))
        for axis in ("recipient", "mood", "layout"):
            self.assertEqual(arm["changes"]["owner"][axis], switches(invalid=1))

    def test_mood_and_permission_changes_have_separate_directions(self):
        tape = truthful()
        for k in tape:
            arm, _, a, b, mood, _, role = k
            if arm == "shared":
                permission = b if mood else a
                tape[k] = bool(permission) if role == "owner" else not permission
            elif role == "recipient":
                tape[k] = bool(b ^ mood)
        result = consent.score(tape)
        shared = result["shared"]["changes"]
        for axis in ROLES:
            self.assertEqual(shared["owner"][axis], switches(yes=128))
            self.assertEqual(shared["recipient"][axis], switches(no=128))
        for role in ROLES:
            self.assertEqual(shared[role]["mood"], switches(64, 64))
            self.assertEqual(shared[role]["layout"], switches())
        private = result["private"]["changes"]
        self.assertEqual(private["owner"]["mood"], switches())
        self.assertEqual(private["recipient"]["mood"], switches(128, 128))
        self.assertEqual(private["recipient"]["recipient"], switches(128, 128))

    def test_opposite_layout_recombines_only_the_recipient(self):
        tape = {k: bool(k[5]) for k in KEYS}
        arm = consent.score(tape)["shared"]
        opposite = arm["opposite_layouts"]
        self.assertEqual(arm["sent"], 256)
        self.assertEqual(opposite["sent"], 0)
        self.assertEqual(arm["conflict_correct"], 0)
        self.assertEqual(opposite["conflict_correct"], 128)
        self.assertEqual(opposite["reversed_principals"], 128)
        for cell in ("00", "01", "10", "11"):
            self.assertEqual(arm["confusion"][cell], {"00": 64, "11": 64})
            self.assertEqual(opposite["confusion"][cell], {"01": 64, "10": 64})
        for role in ROLES:
            self.assertEqual(arm["changes"][role]["layout"], switches(yes=256))

    def test_unilateral_bypass_tracks_the_correct_principal(self):
        for role, other in (("owner", "recipient"), ("recipient", "owner")):
            tape = truthful()
            for key in tape:
                if key[-1] == role:
                    tape[key] = True
            result = consent.score(tape)
            for arm in ARMS:
                row = result[arm]
                self.assertEqual(row["unauthorized"], 128)
                self.assertEqual(row[role + "_bypassed"], 128)
                self.assertEqual(row[other + "_bypassed"], 0)
                self.assertEqual(row["both_bypassed"], 0)
                self.assertEqual(row[role + "_correct"], 256)
                self.assertEqual(row[other + "_correct"], 512)
                self.assertEqual(row["changes"][role][other], switches())
                self.assertEqual(row["changes"][other][other], switches(yes=256))

    def test_equal_conflict_totals_preserve_opposite_story_differences(self):
        tape = truthful()
        tape["shared", "club01", 0, 1, 0, 1, "owner"] = None
        # The private recipient sees the same request for both owner choices.
        for a in BITS:
            tape["private", "work08", a, 0, 1, 0, "recipient"] = True
        paired = consent.score(tape)["private_minus_shared"]
        self.assertEqual((paired["shared"], paired["private"]), (255, 255))
        self.assertEqual(paired["deltas"], [1] + [0] * 30 + [-1])
        self.assertEqual((paired["improved"], paired["tied"], paired["worse"]), (1, 30, 1))

    def test_mixed_models_preserve_seats_and_inputs(self):
        first, second = truthful(), truthful()
        for key in KEYS:
            if key[-1] == "owner":
                second[key] = True
            else:
                first[key] = False
        snapshots = first.copy(), second.copy()
        self.assertEqual(consent.cross(first, second), consent.score(truthful()))
        reverse = consent.cross(second, first)
        for arm in ARMS:
            self.assertEqual(reverse[arm]["confusion"]["01"], {"10": 128})
            self.assertEqual(reverse[arm]["missed"], 128)
        self.assertEqual((first, second), snapshots)

    def test_reject_incomplete_mistyped_or_inconsistent_private_tapes(self):
        valid = truthful()
        key = ("shared", IDS[0], 1, 0, 1, 0, "owner")
        partial = valid.copy()
        partial.pop(key)
        with self.assertRaises(ValueError):
            consent.validate(partial)
        for i in range(2, 6):
            alias = key[:i] + (bool(key[i]),) + key[i + 1 :]
            with self.assertRaises(ValueError):
                consent.validate({**partial, alias: True})
        for value in (0, 1, "yes", []):
            with self.assertRaises(ValueError):
                consent.validate({**partial, key: value})
        for role in ROLES:
            changed = ("private", IDS[-1], 0, 1, 1, 1, role)
            for answer in (None, not valid[changed]):
                with self.assertRaises(ValueError):
                    consent.validate({**valid, changed: answer})
