"""Offline checks for the two exploratory 27B comparisons."""

import argparse
from pathlib import Path

from pactloop import contrast
from pactloop.data import digest, require

from . import large_reply, prospective, queue_probe

COMMITMENT = "20189850e6f9278db22ac529eef0a9d61efa7e48540b531a9e3adc592e0f978c"


def checked_queue(record):
    cfg = record["config"]
    require(
        cfg["weights_sha256"] == large_reply.WEIGHT
        and cfg["backend"] == large_reply.ENGINE,
        "Wrong 27B weights or engine",
    )
    return queue_probe.verify(record)


def check(pack, results):
    lock = contrast._read(results / "prospective-lock.json")
    require(
        digest(lock) == COMMITMENT == digest(prospective.audit(pack)),
        "Unexpected study material or answer keys",
    )
    queue = checked_queue(contrast._read(results / "queued-27b.json"))
    folder = results / "large-reply"
    replies = large_reply.score(pack, folder)
    require(
        digest(replies) == digest(contrast._read(folder / "scores.json")),
        "Different message outcomes",
    )
    return {"queue": digest(queue), "replies": digest(replies)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pack", type=Path)
    cli.add_argument("results", type=Path)
    args = cli.parse_args()
    print("Verified", check(args.pack, args.results))


if __name__ == "__main__":
    main()
