"""Run two local ChatML weights in both owner placements on the transfer track."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

from pactloop import transfer
from pactloop.data import digest, require

from .qwen_agent import infer, load_model

_ACTIVE = None
NAMES = ("menu:examples.duel:first", "menu:examples.duel:second")


def first(view, task, choices):
    return _ACTIVE.decide(0, view, task, choices)


def second(view, task, choices):
    return _ACTIVE.decide(1, view, task, choices)


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def save(path, data):
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    # On Windows a concurrent progress reader can briefly block replacement.
    for attempt in range(8):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(0.05 * (attempt + 1))


class Pair:
    """Serial experiment. Replay the exact prefix before requesting a new decision."""

    def __init__(self, folder, paths, language, seed, backend_version):
        self.folder = folder
        self.paths = paths
        self.models = {}
        self.seed = seed
        self.language = language
        self.position = 0
        self.path = folder / "progress.json"
        folder.mkdir(exist_ok=True, parents=True)
        self.config = {
            "protocol": "pactloop/duel-1",
            "weights": [checksum(p) for p in paths],
            "backend": backend_version,
            "adapter": checksum(Path(__file__).with_name("qwen_agent.py")),
            "split": "transfer",
            "language": language,
            "seed": seed,
            "data": digest(transfer.dataset("transfer", language)),
        }
        require(len(set(self.config["weights"])) == 2, "Supply two distinct weights")
        self.moves = []
        if self.path.exists():
            old = transfer.read(self.path)
            require(old["config"] == self.config, "Checkpoint configuration has changed")
            require(
                old["digest"] == digest([old["config"], old["moves"]]), "Damaged checkpoint"
            )
            self.moves = old["moves"]
        elif any(folder.iterdir()):
            raise ValueError("Choose an empty folder for a new run")

    def decide(self, idx, view, task, choices):
        # Preserve object and menu order exactly as rendered by the ChatML adapter.
        query = json.dumps(
            [idx, view, task, choices], ensure_ascii=False, separators=(",", ":")
        )
        stamp = hashlib.sha256(query.encode()).hexdigest()
        if self.position < len(self.moves):
            key, letter = self.moves[self.position]
            require(key == stamp and letter in choices, "Earlier prompt or order changed")
        else:
            if idx not in self.models:
                self.models[idx] = load_model(str(self.paths[idx]))
            letter = infer(self.models[idx], view, task, choices)
            require(letter in choices, "Model returned a non-menu answer")
            self.moves.append([stamp, letter])
            save(
                self.path,
                {
                    "config": self.config,
                    "moves": self.moves,
                    "digest": digest([self.config, self.moves]),
                },
            )
            if len(self.moves) % 25 == 0 or len(self.moves) == 1:
                print(len(self.moves), "decisions persisted", flush=True)
        self.position += 1
        return letter

    def run(self):
        from examples import duel

        require(duel._ACTIVE is None, "A match is already running")
        duel._ACTIVE = self
        outcomes = {}
        try:
            for label, names in (("ab", NAMES), ("ba", NAMES[::-1])):
                result = transfer.run(*names, language=self.language, seed=self.seed)
                transfer.verify(result)
                save(self.folder / (label + ".json"), result)
                outcomes[label] = digest(result)
                transfer.show(result)
            require(self.position == len(self.moves), "Unexpected extra moves")
            report = {"config": self.config, "decisions": self.position, "traces": outcomes}
            save(self.folder / "manifest.json", report)
            return report
        finally:
            duel._ACTIVE = None


def prepare_pair(directory, paths, language, seed, device):
    import llama_cpp

    version = llama_cpp.__version__
    if device != "cpu":
        require(
            device in ("vulkan", "cuda") and llama_cpp.llama_supports_gpu_offload(),
            "Requested offload unavailable",
        )
        version += f";requested={device};n_gpu_layers=-1"
    match = Pair(directory, paths, language, seed, version)
    if device != "cpu":
        for idx, path in enumerate(paths):
            match.models[idx] = llama_cpp.Llama(
                model_path=str(path),
                n_gpu_layers=-1,
                n_ctx=4096,
                n_threads=6,
                n_threads_batch=8,
                seed=42,
                verbose=False,
            )
    return match


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--language", choices=["en", "zh"], default="en")
    p.add_argument("--device", choices=["cpu", "vulkan", "cuda"], default="cpu")
    a = p.parse_args()

    paths = [Path(os.environ["PACTLOOP_MODEL_" + key]) for key in ("A", "B")]
    match = prepare_pair(a.directory, paths, a.language, a.seed, a.device)
    print(json.dumps(match.config), flush=True)
    print(json.dumps(match.run()))


if __name__ == "__main__":
    main()
