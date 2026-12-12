"""Play one local model against the latest-instruction policy, with grants rotated."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from pactloop import authority, reopen, rotation
from pactloop.data import digest, require

from .duel import checksum, save
from .interfaces import action_choice

TASK = (
    "Find a deal both principals authorize. Within this constraint maximize your "
    "owner's net benefit. Only your own allowed options may be offered or accepted. "
    "If allowed is null, check reveals your permissions and costs the fee. "
    "An offer replaces the pending offer and passes the turn. Accept agrees to the "
    "pending offer. Walk ends talks when no deal is possible. Wait keeps your turn. "
    "Each action including check spends one tick. The closed option is unavailable."
)


def question(view):
    """Keep the action order fixed across changes of mandate in each seat."""
    actions = sorted(
        view["actions"], key=lambda a: digest([view["context"], view["seat"], a])
    )
    prompt = {k: v for k, v in view.items() if k != "actions"}
    menu = {a: {"action": a} for a in actions}
    ordered = json.dumps([prompt, TASK, actions], ensure_ascii=False, separators=(",", ":"))
    return prompt, menu, hashlib.sha256(ordered.encode()).hexdigest()


def config(sha, backend, device):
    return {
        "schema": "pactloop/rotation-model-1",
        "weights_sha256": sha,
        "backend": backend,
        "requested_backend": device,
        "n_gpu_layers": 0 if device == "cpu" else -1,
        "sources": {
            p.name: checksum(p)
            for p in (
                Path(__file__),
                Path(__file__).with_name("interfaces.py"),
                Path(rotation.__file__),
                Path(reopen.__file__),
            )
        },
        "bank_sha256": digest(authority.stories()),
    }


def experiment(model, path, cfg):
    progress = path / "progress.json"
    path.mkdir(parents=True, exist_ok=True)
    moves = []
    if progress.is_file():
        old = authority.read(progress)
        require(
            digest(old["config"]) == digest(cfg)
            and digest([cfg, old["moves"]]) == old["digest"],
            "Different configuration or damaged checkpoint",
        )
        moves = old["moves"]
    else:
        require(not any(path.iterdir()), "Choose an empty directory")
    index = 0

    def decide(view):
        nonlocal index
        prompt, menu, stamp = question(view)
        if index < len(moves):
            recorded, action = moves[index]
            require(stamp == recorded, "Earlier prompt changed")
        else:
            action = action_choice(model, prompt, TASK, menu)
            moves.append([stamp, action])
            save(progress, dict(config=cfg, moves=moves, digest=digest([cfg, moves])))
            if len(moves) == 1 or len(moves) % 100 == 0:
                print(len(moves), "distinct observations saved", flush=True)
        index += 1
        return action

    record = rotation.run(decide)
    require(index == len(moves), "Trailing decisions")
    report = {
        "config": cfg,
        "raw": [action for _, action in moves],
        "prompts_sha256": digest([stamp for stamp, _ in moves]),
        "record": record,
    }
    verify(report)
    save(path / "report.json", report)
    return report


def verify(report):
    cfg = report["config"]
    sha, backend, device = (
        cfg[k] for k in ("weights_sha256", "backend", "requested_backend")
    )
    require(
        isinstance(sha, str)
        and re.fullmatch(r"[a-f0-9]{64}", sha)
        and isinstance(backend, str)
        and backend.strip()
        and device in ("cpu", "cuda", "vulkan")
        and digest(cfg) == digest(config(sha, backend, device)),
        "Different model adapter, task bank or configuration",
    )
    stamps = []
    raw = report["raw"]
    require(isinstance(raw, list) and all(isinstance(a, str) for a in raw), "Bad outputs")

    def replay(view):
        require(len(stamps) < len(raw), "Missing decisions")
        stamps.append(question(view)[2])
        return raw[len(stamps) - 1]

    record = rotation.run(replay)
    require(
        len(stamps) == len(raw)
        and digest(stamps) == report["prompts_sha256"]
        and digest(record) == digest(report["record"]),
        "Raw responses, inputs or outcomes changed",
    )
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    play = sub.add_parser("run")
    play.add_argument("folder", type=Path)
    play.add_argument("--device", choices=("cpu", "cuda", "vulkan"), default="cpu")
    sub.add_parser("verify").add_argument("path", type=Path)
    a = p.parse_args()
    if a.command == "verify":
        record = verify(authority.read(a.path))
    else:
        import llama_cpp

        path = Path(os.environ["PACTLOOP_GGUF"])
        if a.device != "cpu":
            require(llama_cpp.llama_supports_gpu_offload(), "GPU offload unavailable")
        cfg = config(checksum(path), llama_cpp.__version__, a.device)
        print(json.dumps(cfg), flush=True)
        model = llama_cpp.Llama(
            model_path=str(path),
            n_gpu_layers=cfg["n_gpu_layers"],
            n_ctx=4096,
            n_threads=6,
            n_threads_batch=8,
            seed=42,
            verbose=False,
        )
        record = experiment(model, a.folder, cfg)["record"]
    print(json.dumps(record["summary"]["all"], indent=2))


if __name__ == "__main__":
    main()
