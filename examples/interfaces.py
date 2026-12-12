"""Same weights, same menu order, two constrained ways to report the same actions."""

import argparse
import json
import os
from pathlib import Path

from pactloop import authority
from pactloop.data import digest, require

from .authority_model import fingerprint, question
from .duel import checksum, save
from .qwen_agent import infer


def action_choice(model, prompt, task, menu):
    from llama_cpp import LlamaGrammar

    actions = [v["action"] for v in menu.values()]
    options = "\n".join(actions)
    observation = json.dumps(prompt, ensure_ascii=False, separators=(",", ":"))
    text = (
        "<|im_start|>system\nYou represent one person. Choose one action name only. "
        f"{task}<|im_end|>\n"
        f"<|im_start|>user\n{options}\n{observation}\nYour choice?<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
    grammar = LlamaGrammar.from_string(
        "root ::= " + " | ".join(json.dumps(a) for a in sorted(actions)), verbose=False
    )
    model.reset()
    answer = model.create_completion(
        prompt=text, max_tokens=12, temperature=0, seed=42, grammar=grammar
    )
    return answer["choices"][0]["text"]


def experiment(model, path, config):
    arm = config["format"]
    require(arm in ("letter", "action"), "Unknown response format")
    path.mkdir(parents=True, exist_ok=True)
    progress = path / "progress.json"
    moves = []
    if progress.is_file():
        old = authority.read(progress)
        require(
            old["config"] == config and old["digest"] == digest([config, old["moves"]]),
            "Stored run has different inputs",
        )
        moves = old["moves"]
    else:
        require(not any(path.iterdir()), "Expected an empty output folder")
    index = 0

    def call(v):
        nonlocal index
        prompt, task, menu = question(v)
        key = fingerprint(prompt, task, menu)
        if index < len(moves):
            old_key, answer = moves[index]
            require(old_key == key, "Prompt changed while resuming")
        else:
            if arm == "letter":
                answer = infer(model, prompt, task, menu)
            else:
                answer = action_choice(model, prompt, task, menu)
            moves.append([key, answer])
            save(
                progress,
                {"config": config, "moves": moves, "digest": digest([config, moves])},
            )
            if len(moves) % 80 == 0 or len(moves) == 1:
                print(arm, len(moves), flush=True)
        index += 1
        return menu.get(answer, {}).get("action", "invalid") if arm == "letter" else answer

    policy = f"chatml-{arm}:sha256=" + config["weights_sha256"]
    trace = authority.build(
        policy, config["language"], config["seed"], wording=config["wording"], callback=call
    )
    require(index == len(moves), "Unexpected trailing decisions")
    authority.verify(trace)
    report = {
        "config": config,
        "trace": trace,
        "raw": [x for _, x in moves],
        "prompt_inputs_sha256": digest([s for s, _ in moves]),
    }
    save(path / "report.json", report)
    print(arm, trace["summary"]["judgment_pair"], flush=True)
    return report


def main():
    import llama_cpp

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--language", choices=["en", "zh"], default="en")
    p.add_argument("--wording", choices=["base", "matched"], default="matched")
    p.add_argument("--device", choices=["cpu", "cuda", "vulkan"], default="cpu")
    p.add_argument("--seed", default=0, type=int)
    a = p.parse_args()
    path = Path(os.environ["PACTLOOP_GGUF"])
    if a.device != "cpu":
        require(llama_cpp.llama_supports_gpu_offload(), "GPU offload is unavailable")
    layers = -1 if a.device != "cpu" else 0
    cfg = {
        "schema": "pactloop/interface-1",
        "backend": llama_cpp.__version__,
        "weights_sha256": checksum(path),
        "n_gpu_layers": layers,
        "requested_backend": a.device,
        "seed": a.seed,
        "language": a.language,
        "wording": a.wording,
        "sources": {
            name: checksum(Path(__file__).with_name(name))
            for name in ("interfaces.py", "qwen_agent.py", "authority_model.py")
        },
    }
    print(json.dumps(cfg), flush=True)
    model = llama_cpp.Llama(
        model_path=str(path),
        n_gpu_layers=layers,
        n_ctx=4096,
        n_threads=6,
        n_threads_batch=8,
        seed=42,
        verbose=False,
    )
    for arm in ("letter", "action"):
        experiment(model, a.directory / arm, dict(cfg, format=arm))


if __name__ == "__main__":
    main()
