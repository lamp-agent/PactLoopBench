"""Which development promises extend to arbitrary deterministic partners?"""

import argparse
import json
from pathlib import Path

from pactloop import ordinal, response, universal
from pactloop.data import digest, require

from . import guarantees, strangers
from .duel import save


def run():
    types = ordinal.profiles()
    plans, _ = guarantees.fit(strangers.KNOWN.values(), types)
    plans["transfer"] = response.compile_response(strangers.KNOWN.values(), types)[0]
    controls = {"recall": ordinal.recall, "retry": universal.retry}
    agents = {**controls, **{k: response.response(a) for k, a in plans.items()}}
    return {
        "protocol": "pactloop/universal-1",
        "candidates": {k: universal.check(agent) for k, agent in agents.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    data = run()
    if args.verify or args.path.exists():
        require(
            digest(data) == digest(json.loads(args.path.read_text(encoding="utf8"))),
            "Universal checks differ",
        )
    else:
        save(args.path, data)
    print(digest(data))
