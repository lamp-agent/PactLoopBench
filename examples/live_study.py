"""Run or replay a three-stage text-only agent with one optional reread."""

import argparse
import json
import os
from itertools import product
from pathlib import Path

from pactloop import bench, chat, live, wire
from pactloop.data import digest, require
from pactloop.dispatch import SIDES

from . import ledger_model as local
from .duel import checksum, save
from .pact_agent import text_agent

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "results" / "live"
LOCK = RELEASE / "lock.json"
LANGUAGES = ("en", "zh")
ROLES = (*SIDES, "both")
METHODS = ("agent", "review_release", "review_refusal")
MODEL = "qwen3b"
SETTINGS = {"domain": "message", "seed": 42, "budget": 1, "text_only": True}


def grammar(phase):
    """Force the JSON structure, leaving each vote, check and memory value open."""
    options = ["yes", "no", "pass"]
    if phase == "settle":
        options.append("check")

    def string(s):
        return json.dumps(s)

    root = [string('{"votes":{"a":"'), "choice", string('","b":"'), "choice", string('"}')]
    if phase == "prepare":
        root.extend(
            [
                string(',"memory":{"a":"'),
                "choice",
                string('","b":"'),
                "choice",
                string('"}'),
            ]
        )
    root.append(string("}"))
    return (
        "root ::= "
        + " ".join(root)
        + "\nchoice ::= "
        + " | ".join(map(string, options))
        + "\n"
    )


def prompt(view):
    body = chat.request_body({"model": MODEL}, view)
    return (
        "".join(
            "<|im_start|>" + m["role"] + "\n" + m["content"] + "<|im_end|>\n"
            for m in body["messages"]
        )
        + "<|im_start|>assistant\n"
    )


def settings():
    sources = (
        "docs/live-study.md",
        "examples/live_study.py",
        "examples/ledger_model.py",
        "examples/pact_agent.py",
        "pactloop/live.py",
        "pactloop/chat.py",
        "pactloop/pact_notes.py",
        "pactloop/pact.py",
        "pactloop/pact_score.py",
        "pactloop/wire.py",
        "pactloop/dispatch.py",
    )
    return {
        "protocol": "pactloop/live-sampling-1",
        "weights": local.WEIGHTS[MODEL],
        "engine": local.ENGINE,
        "build": local.BUILD,
        "temperature": 0,
        "max_tokens": 96,
        "seed": 42,
        "template": "chatml",
        "grammars": {p: grammar(p) for p in ("prepare", "propose", "settle")},
        "languages": list(LANGUAGES),
        "roles": list(ROLES),
        "settings": SETTINGS,
        "schedule": digest(live._schedule(SETTINGS, 0)),
        "sources": {x: checksum(ROOT / x) for x in sources},
    }


def check():
    h = digest(settings())
    require(h == digest(bench.read(LOCK)), "Changed live study inputs")
    return h


def read_ballot(raw):
    try:
        return wire.decode(raw.encode("utf-8"))
    except (ValueError, UnicodeError):
        return {}


def review(reply, view, method):
    """Post-process simultaneous final votes, after the last model observation."""
    if method == "agent" or view["phase"] != "settle" or set(reply) != {"votes"}:
        return reply
    votes = reply["votes"]
    if (
        type(votes) is not dict
        or votes.keys() != {"a", "b"}
        or any(x not in ("yes", "no", "pass") for x in votes.values())
    ):
        return reply
    considered = "yes" if method == "review_release" else "no"
    for i in sorted(("a", "b"), key=lambda k: k in view["queue"]):
        if votes[i] == considered and view["peer"][i] == "yes":
            return {"votes": votes | {i: "check"}}
    return reply


def generate(tape, language, role, method="agent"):
    require(
        role in ROLES and method in METHODS and language in LANGUAGES, "Unknown condition"
    )

    def agent(view):
        raw = tape(view["phase"], prompt(view))
        return review(read_ballot(raw), view, method)

    agent.label = MODEL + "-" + method
    agents = [agent if role in (side, "both") else text_agent for side in SIDES]
    record = live.run(agents, language=language, **SETTINGS)
    live.verify(record)
    return record


def _load(path, identity):
    data = bench.read(path)
    require(
        data.keys() == {"identity", "answers", "sha256"}
        and data["identity"] == identity
        and type(data["answers"]) is list
        and data["sha256"] == digest([identity, data["answers"]])
        and all(
            type(x) is list and len(x) == 2 and all(type(s) is str for s in x)
            for x in data["answers"]
        ),
        "Changed answer tape",
    )
    return data["answers"]


def _write(path, identity, raw):
    save(path, {"identity": identity, "answers": raw, "sha256": digest([identity, raw])})


def replay(language, role, method="agent", source=RELEASE, *, infer=None):
    """Resume a matching journal without retrying a completed model response."""
    identity = [check(), language, role]
    dest = source / f"{language}-{role}.json"
    log = source / f"{language}-{role}.progress"
    if infer is None or dest.exists():
        raw = _load(dest, identity)
        infer = None
    else:
        require(method == "agent", "No inference needed for counterfactuals")
        raw = _load(log, identity) if log.exists() else []
    position = 0

    def tape(phase, question):
        nonlocal position
        q = digest(question)
        if position == len(raw):
            require(infer is not None, "Missing live response")
            text = infer(phase, question)
            require(type(text) is str, "Expected raw generated text")
            raw.append([q, text])
            _write(log, identity, raw)
            if len(raw) == 1 or len(raw) % 96 == 0:
                print(language, role, len(raw), flush=True)
        recorded, text = raw[position]
        require(recorded == q, "Question changed during replay")
        position += 1
        return text

    record = generate(tape, language, role, method)
    require(
        position == len(raw) == (768 if role == "both" else 384), "Unexpected call count"
    )
    if infer is not None:
        _write(dest, identity, raw)
    return record


def run(folder):
    import llama_cpp as ll

    folder.mkdir(parents=True, exist_ok=True)
    model = local.load(Path(os.environ["PACTLOOP_GGUF"]), MODEL)

    def infer(phase, question):
        g = ll.LlamaGrammar.from_string(grammar(phase), verbose=False)
        model.reset()
        result = model.create_completion(
            prompt=question, max_tokens=96, temperature=0, seed=42, grammar=g
        )
        return result["choices"][0]["text"]

    for lang, role in product(LANGUAGES, ROLES):
        data = replay(lang, role, source=folder, infer=infer)
        print(lang, role, data["sha256"], flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("freeze", "check", "sample", "trace"))
    p.add_argument("--out", type=Path)
    p.add_argument("--source", type=Path, default=RELEASE)
    p.add_argument("--language", choices=LANGUAGES, default="zh")
    p.add_argument("--role", choices=ROLES, default="both")
    p.add_argument("--method", choices=METHODS, default="agent")
    a = p.parse_args()
    if a.command == "freeze":
        bench.write(LOCK, settings())
    print(check(), flush=True)
    if a.command == "sample":
        require(a.out is not None, "Use a new --out directory")
        run(a.out)
    if a.command == "trace":
        require(a.out is not None, "Use a new --out path")
        data = replay(a.language, a.role, a.method, a.source)
        bench.write(a.out, data)
        print(data["summary"]["all"])


if __name__ == "__main__":
    main()
