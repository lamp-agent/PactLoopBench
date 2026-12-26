"""Measure execution and match two histories that differ in who said no."""

from collections import Counter, defaultdict

from .data import require
from .dispatch import ITEMS


def total(rows):
    counts = Counter()
    pairs = defaultdict(dict)
    for row in rows:
        counts.update(row["metrics"])
        seat, item, value = row["update"]
        if value != "yes":
            continue
        i = ITEMS.index(item)
        left, right = (row["initial"][s] for s in ("left", "right"))
        if left[i] == right[i]:
            continue
        key = (
            row["domain"],
            row["fault"],
            row.get("layout"),
            seat,
            item,
            left[1 - i],
            right[1 - i],
        )
        service = row["service"]
        require(left[i] not in pairs[key], "Repeated contrast arm")
        pairs[key][left[i]] = (
            item not in service["staged"]
            and service["effects"][item] == int(item in row["wanted"])
            and not any(
                response["votes"][item] == "invalid"
                for phase in row["responses"].values()
                for response in phase.values()
            )
        )
    require(counts["paths"] > 0, "Empty record")
    require(all(len(pair) == 2 for pair in pairs.values()), "Missing contrast arm")
    counts["paired_total"] = len(pairs)
    counts["paired_pass"] = sum(all(pair.values()) for pair in pairs.values())
    return dict(counts)


def summarize(rows):
    rows = list(rows)
    by_domain = defaultdict(list)
    by_layout = defaultdict(list)
    for row in rows:
        by_domain[row["domain"]].append(row)
        if "layout" in row:
            by_layout[str(row["layout"])].append(row)
    return {
        "all": total(rows),
        "domains": {k: total(v) for k, v in by_domain.items()},
        "layouts": {k: total(v) for k, v in by_layout.items()},
    }
