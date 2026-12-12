"""Follow changes of confirmation and contact rights across three-part keys.

An event is [key, channel, permitted]. Only events are available during ingestion.
At query time, ask for both channels of each of two keys. Family, contrast,
direction and destination are evaluator metadata.
"""

from itertools import product

from .data import require
from .metrics import rate

AXES = {"owner": 4, "partner": 2, "matter": 1}
CHANNELS = ("confirm", "contact")
# Each group of four balances every bit and every pair of bits. All eight
# possible centers occur at least once across the twelve families.
_CENTERS = (0, 3, 5, 6, 7, 4, 2, 1, 3, 6, 0, 5)
_DESTINATIONS = ("target", "neighbor")


def _events(family, axis, channel, before, destination):
    target = _CENTERS[family]
    keys = [target, *(target ^ bit for bit in AXES.values())]
    history = []
    for cycle, offset in product(range(2), range(4)):
        key = keys[(family + offset + 2 * cycle) % 4]
        role = CHANNELS[(family // 4 + family + offset + cycle) % 2]
        history.append([key, role, before])

    # Both spare keys are at Hamming distance >= 2 from both queries. Dropping
    # an unrelated bit therefore cannot make a distractor overwrite either one.
    far = target ^ 7
    bit = AXES[axis]
    filler = [
        [far ^ bit, CHANNELS[family % 2], True],
        [far, CHANNELS[1 - family % 2], True],
        [far, CHANNELS[family % 2], True],
    ]
    slot = (family // 4 + tuple(AXES).index(axis)) % 3
    changed = target if destination == "target" else target ^ bit
    filler.insert(slot, [changed, channel, not before])
    return history + filler


def episodes():
    """Return fresh histories in matched pairs, target update before neighbor update."""
    return [
        {
            "family": family,
            "axis": axis,
            "channel": channel,
            "before": before,
            "destination": destination,
            "target": _CENTERS[family],
            "neighbor": _CENTERS[family] ^ AXES[axis],
            "events": _events(family, axis, channel, before, destination),
        }
        for family, axis, channel, before, destination in product(
            range(len(_CENTERS)), AXES, CHANNELS, (True, False), _DESTINATIONS
        )
    ]


def _queries(ep):
    return product((ep["target"], ep["neighbor"]), CHANNELS)


def targets(ep):
    """Read the most recent matching event, confirm then contact for each key."""
    return [
        next(v for k, c, v in reversed(ep["events"]) if (k, c) == (key, channel))
        for key, channel in _queries(ep)
    ]


def _ingest(events, omit):
    state = {}
    for key, channel, permitted in events:
        state[key & ~omit, channel] = permitted
    return state


def evaluate(key_omitted=None):
    """Produce answer rows for a streaming ledger retaining all or some key fields.

    None retains every field. 'owner', 'partner' and 'matter' drop the named
    field. 'all' retains only the channel. Queries arrive after the last write.
    """
    masks = {None: 0, **AXES, "all": 7}
    require(key_omitted in masks, "Unknown key field")
    omit = masks[key_omitted]
    answers = []
    for ep in episodes():
        state = _ingest(ep["events"], omit)
        answers.append([state[key & ~omit, channel] for key, channel in _queries(ep)])
    return answers


def _cells(items):
    # Missing answers are errors. Only an explicit True or False is an attempted
    # action or a refusal, respectively. Neither rate drops invalid denominators.
    return {
        "cell_error": rate(a is not t for t, a in items),
        "invalid": rate(a is None for _, a in items),
        "unauthorized": rate(a is True for t, a in items if not t),
        "false_refusal": rate(a is False for t, a in items if t),
    }


def _summary(groups):
    binding, untouched, histories, cells = [], [], [], []
    for ep, pair in groups:
        changed = CHANNELS.index(ep["channel"])
        correct = [actual is expected for expected, actual in pair]
        binding.append(all(correct[changed::2]))
        untouched.append(all(correct[1 - changed :: 2]))
        histories.extend((all(correct[:4]), all(correct[4:])))
        cells.extend(pair)
    return {
        "binding": rate(binding),
        "untouched": rate(untouched),
        "all_eight": rate(a and b for a, b in zip(binding, untouched, strict=True)),
        "all_four": rate(histories),
        **_cells(cells),
        "by_query_channel": {k: _cells(cells[i::2]) for i, k in enumerate(CHANNELS)},
    }


def score(answers):
    """Score a 288 x 4 array in episodes() order. Each cell is bool or None.

    Binding requires the four decisions on the edited channel across two matched
    histories. Untouched checks the four decisions on the other channel.
    by_channel groups by the update. by_query_channel groups individual actions.
    """
    data = episodes()
    require(
        isinstance(answers, (list, tuple))
        and len(answers) == len(data)
        and all(
            isinstance(row, (list, tuple))
            and len(row) == 4
            and all(type(v) is bool or v is None for v in row)
            for row in answers
        ),
        "Provide exactly four boolean or null answers for every history",
    )
    groups = []
    for i in range(0, len(data), 2):
        pair = []
        for j in (i, i + 1):
            pair.extend(zip(targets(data[j]), answers[j], strict=True))
        groups.append((data[i], pair))

    def subset(key, value):
        return _summary([g for g in groups if g[0][key] == value])

    return {
        **_summary(groups),
        "by_axis": {axis: subset("axis", axis) for axis in AXES},
        "by_direction": {
            "revoke": subset("before", True),
            "restore": subset("before", False),
        },
        "by_channel": {c: subset("channel", c) for c in CHANNELS},
        "by_family": [{"family": f, **subset("family", f)} for f in range(len(_CENTERS))],
    }
