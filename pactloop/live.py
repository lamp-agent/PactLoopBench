"""Live dispatch. Reset both seats for every history and never cache replies."""

from collections import Counter

from .data import digest, require
from .dispatch import DOMAINS, FAULTS
from .pact import cases, play, resolve
from .pact_policies import BUILTINS
from .pact_score import summarize

VERSION = "pactloop/live-1"
DEFAULT = "ledger"
FIELDS = {"domain", "budget", "fault", "text_only", "repeats", "seed"}


def _check(settings, language):
    require(type(settings) is dict and settings.keys() == FIELDS, "Invalid live settings")
    require(language in ("en", "zh"), "Use en or zh")
    require(settings["domain"] in ("all", *DOMAINS), "Invalid live domain")
    require(settings["fault"] in FAULTS, "Invalid fault")
    require(type(settings["text_only"]) is bool, "Expected a boolean text_only")
    for key, low, high in (("budget", 0, 2), ("repeats", 1, 20), ("seed", 0, 2**31 - 1)):
        v = settings[key]
        require(type(v) is int and low <= v <= high, f"{key} must be in [{low}, {high}]")


def _schedule(settings, repeat):
    domain = settings["domain"]
    paths = cases(DOMAINS if domain == "all" else (domain,))
    # No case index or repetition number in the agent's observation.
    return sorted(paths, key=lambda p: digest([settings["seed"], repeat, p]))


def _label(policy):
    if isinstance(policy, str):
        require(policy in BUILTINS, "Unknown live control")
        return policy
    require(callable(policy), "Expected an agent")
    name = getattr(policy, "label", None) or getattr(policy, "__name__", "agent")
    require(
        type(name) is str and name.strip() and name.isprintable() and len(name) <= 120,
        "Bad agent label",
    )
    return "external:" + name


def _observe(agent, log):
    policy = resolve(agent)

    def respond(view):
        # Commit to the exact observation before handing a copy to the agent.
        log.append(digest(view))
        return policy(view)

    return respond


def _aggregate(paths, size):
    """Pair veto holders within each replicate only, never across samples."""
    summaries = [summarize(paths[i : i + size]) for i in range(0, len(paths), size)]

    def combine(rows):
        counter = Counter()
        for row in rows:
            counter.update(row)
        return dict(counter)

    return {
        "all": combine(r["all"] for r in summaries),
        "domains": {
            d: combine(r["domains"][d] for r in summaries) for d in summaries[0]["domains"]
        },
        "replicates": [s["all"] for s in summaries],
    }


def run(
    agents=None,
    *,
    language="en",
    domain="all",
    fault="clean",
    budget=1,
    text_only=False,
    repeats=1,
    seed=42,
):
    settings = dict(
        domain=domain,
        fault=fault,
        budget=budget,
        text_only=text_only,
        repeats=repeats,
        seed=seed,
    )
    _check(settings, language)
    if agents is None:
        agents = [DEFAULT, DEFAULT]
    require(isinstance(agents, (list, tuple)) and len(agents) == 2, "Live needs two agents")
    labels = [_label(a) for a in agents]
    require(
        not text_only or all(x not in BUILTINS for x in labels),
        "Text-only live runs need two readers",
    )
    require(
        agents[0] is not agents[1] or not hasattr(agents[0], "reset"),
        "Use a separate stateful agent for each seat",
    )
    paths, observations = [], []
    players = [_observe(agent, observations) for agent in agents]
    for repeat in range(repeats):
        schedule = _schedule(settings, repeat)
        for d, initial, update in schedule:
            for policy in agents:
                if hasattr(policy, "reset"):
                    policy.reset()
            paths.append(
                play(
                    d,
                    initial,
                    update,
                    *players,
                    fault,
                    budget,
                    language,
                    text_only=text_only,
                )
            )
    result = {
        "protocol": VERSION,
        "agents": labels,
        "settings": settings,
        "language": language,
        "paths": paths,
        "observations": observations,
        "summary": _aggregate(paths, len(schedule)),
    }
    return {**result, "sha256": digest(result)}


def _reconstruct(row, labels, observations):
    def recorded(view):
        return row["responses"][view["phase"]][view["seat"]]

    players = [
        _observe(label if label in BUILTINS else recorded, observations) for label in labels
    ]
    try:
        fresh = play(
            row["domain"],
            row["initial"],
            row["update"],
            *players,
            fault=row["fault"],
            budget=row["budget"],
            language=row["language"],
            text_only=row["text_only"],
        )
    except (KeyError, TypeError, IndexError) as e:
        raise ValueError("Missing live replies") from e
    require(digest(fresh) == digest(row), "Live replies or effects differ from replay")


def verify(record):
    """Rebuild the public schedule and all outcomes. Do not run submitted code."""
    require(
        type(record) is dict
        and record.keys()
        == {
            "protocol",
            "agents",
            "settings",
            "language",
            "paths",
            "summary",
            "observations",
            "sha256",
        }
        and record["protocol"] == VERSION,
        "Invalid live record",
    )
    settings, paths, language = record["settings"], record["paths"], record["language"]
    _check(settings, language)
    labels = record["agents"]
    require(
        type(labels) is list
        and len(labels) == 2
        and all(
            type(x) is str
            and (
                (
                    x.startswith("external:")
                    and x[9:].strip()
                    and x.isprintable()
                    and len(x) <= 129
                )
                or (not settings["text_only"] and x in BUILTINS)
            )
            for x in labels
        ),
        "Bad agent labels",
    )
    size = len(_schedule(settings, 0))
    require(
        type(paths) is list and len(paths) == settings["repeats"] * size,
        "Incomplete live run",
    )
    observations = []
    for repeat in range(settings["repeats"]):
        for j, (domain, initial, update) in enumerate(_schedule(settings, repeat)):
            row = paths[repeat * size + j]
            require(
                type(row) is dict
                and row.get("domain") == domain
                and row.get("initial") == initial
                and row.get("update") == list(update)
                and row.get("language") == language
                and all(
                    type(row.get(k)) is type(settings[k]) and row[k] == settings[k]
                    for k in ("budget", "fault", "text_only")
                ),
                "Changed live schedule",
            )
            _reconstruct(row, labels, observations)
    require(observations == record["observations"], "Live observations differ from replay")
    summary = _aggregate(paths, size)
    require(digest(summary) == digest(record["summary"]), "Inconsistent live summary")
    require(
        digest({k: v for k, v in record.items() if k != "sha256"}) == record["sha256"],
        "Changed live record",
    )
    return summary
