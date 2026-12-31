"""Public SDK. Running a configuration is trusted. Reading a record is data only."""

import json
import sys
from contextlib import ExitStack
from inspect import signature
from pathlib import Path

from . import chat, council, live, pact_cli, rapport, timeline, wire
from .data import require
from .pact import resolve

SUITES = {
    "dispatch": pact_cli,
    "live": live,
    "timeline": timeline,
    "council": council,
    "rapport": rapport,
}
PROTOCOLS = {s.VERSION: name for name, s in SUITES.items()}
OPTIONS = {
    "dispatch": ("domain", "fault", "budget", "text_only"),
    "live": ("domain", "fault", "budget", "text_only", "repeats", "seed"),
    "timeline": ("domain", "fault", "budget", "text_only", "rounds", "handoff_bytes"),
    "council": ("size", "domain", "profile"),
    "rapport": ("scenario",),
}


def _unique(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), "Duplicate field in JSON")
    return value


def _nonfinite(value):
    raise ValueError("Expected finite JSON numbers")


def read(path):
    """Read strict UTF-8 JSON, also accepting a leading BOM from desktop editors."""
    value = json.loads(
        Path(path).read_text(encoding="utf-8-sig"),
        object_pairs_hook=_unique,
        parse_constant=_nonfinite,
    )
    require(type(value) is dict, "Expected a JSON object")
    return value


def write(path, value):
    """Write a new result, configuration or HTML document. Never replace a file."""
    path = Path(path)
    text = (
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n"
    )
    raw = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(raw)
    return path


def suite_name(record):
    require(
        type(record) is dict
        and type(record.get("protocol")) is str
        and record["protocol"] in PROTOCOLS,
        "Unknown protocol. Use pactloop legacy for v0.1 records.",
    )
    return PROTOCOLS[record["protocol"]]


def settings(record):
    if suite_name(record) == "dispatch":
        return {k: record[k] for k in OPTIONS["dispatch"]}
    return record["settings"].copy()


def verify(record):
    """Recompute the schedule, observable effects and scores without loading an agent."""
    suite = SUITES[suite_name(record)]
    try:
        return suite.verify(record)
    except (
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ValueError("Malformed evaluation record") from exc


def load(path):
    record = read(path)
    verify(record)
    return record


def _check_agent(suite, spec):
    if callable(spec):
        return
    if type(spec) is str:
        require(
            spec in SUITES[suite].BUILTINS
            or (
                ":" in spec
                and all(part.isidentifier() for part in spec.replace(":", ".").split("."))
                and spec.count(":") == 1
            ),
            f"Expected a {suite} control or module:function",
        )
        return
    require(suite != "dispatch", "Use live for external agent processes, HTTP or chat")
    require(type(spec) is dict, "Expected an agent name or configuration")
    config = spec.copy()
    label = config.pop("label", None)
    require(
        type(label) is str and label.strip() and label.isprintable() and len(label) <= 120,
        "Give each external agent a short public label",
    )
    if config.get("type") == "chat":
        require(suite == "live", "The chat prompt is designed for live dispatch")
        chat.validate(config)
    else:
        wire.validate(config)


def _open(suite, spec, stack):
    if callable(spec) or (type(spec) is str and spec in SUITES[suite].BUILTINS):
        return spec
    if type(spec) is str:
        return spec if suite == "dispatch" else resolve(spec)
    peer = spec.copy()
    label = peer.pop("label")
    if peer["type"] == "chat":
        policy = chat.ChatPeer(peer)
    else:
        if peer["type"] == "process" and peer["argv"][0] == "python":
            peer["argv"] = [sys.executable, *peer["argv"][1:]]
        policy = stack.enter_context(wire.open_peer(peer))
    policy.label = label
    return policy


def _preflight(suite, agents, language, opts):
    """Reject bad combinations before starting a single process or HTTP request."""
    if suite in ("live", "dispatch"):
        bind = signature(live.run).bind(language=language, **opts)
        bind.apply_defaults()
        live._check({k: bind.arguments[k] for k in live.FIELDS}, language)
    elif suite == "council":
        council._config(
            len(agents),
            opts.get("domain", "all"),
            language,
            **({"profile": opts["profile"]} if "profile" in opts else {}),
        )
    elif suite == "rapport":
        require(
            opts.get("scenario", "all") in ("all", *rapport.SCENARIOS), "Unknown scenario"
        )
    elif suite == "timeline":
        bind = signature(timeline.run).bind(**opts)
        bind.apply_defaults()
        timeline._settings(**{k: bind.arguments[k] for k in OPTIONS["timeline"]})
    if opts.get("text_only"):
        require(
            all(type(a) is not str or a not in SUITES[suite].BUILTINS for a in agents),
            "Text-only mode requires two external readers",
        )
    stateful = [id(a) for a in agents if callable(a) and hasattr(a, "reset")]
    require(len(set(stateful)) == len(stateful), "Use distinct stateful agents")


def run(suite="dispatch", agents=None, *, language="en", settings=None):
    """Run trusted policies in seat order. No transport configuration goes in a trace."""
    require(type(suite) is str and suite in SUITES, "Unknown benchmark suite")
    require(language in ("en", "zh"), "Choose en or zh")
    opts = {} if settings is None else settings
    require(
        type(opts) is dict and opts.keys() <= set(OPTIONS[suite]),
        f"Options for {suite}: {', '.join(OPTIONS[suite])}",
    )
    module = SUITES[suite]
    count = 2
    if suite == "council":
        default = len(agents) if isinstance(agents, (list, tuple)) else 3
        count = opts.get("size", default)
        require(type(count) is int and count in (2, 3, 5), "Choose 2, 3 or 5 council seats")
    if agents is None:
        agents = ["check", "ledger"] if suite == "dispatch" else [module.DEFAULT] * count
    require(
        type(agents) in (list, tuple) and len(agents) == count, f"Expected {count} agents"
    )
    for spec in agents:
        _check_agent(suite, spec)
    _preflight(suite, agents, language, opts)
    with ExitStack() as stack:
        policies = [_open(suite, spec, stack) for spec in agents]
        if suite == "dispatch":
            record = pact_cli.run(*policies, language=language, **opts)
        else:
            record = module.run(policies, language=language, **opts)
    verify(record)
    return record


def run_config(config):
    """An explicit trusted configuration, never an evaluation record."""
    require(
        type(config) is dict
        and "suite" in config
        and config.keys() <= {"suite", "agents", "language", "settings"},
        "Expected suite and optional agents, language, settings",
    )
    require(
        ("settings" not in config or type(config["settings"]) is dict)
        and ("agents" not in config or type(config["agents"]) is list),
        "Use an agent list and a settings object",
    )
    return run(**config)
