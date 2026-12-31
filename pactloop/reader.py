"""Read an anonymous question packet with one fixed, local CPU model."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from . import bench, robustness
from .data import digest, require
from .robustness_bank import validate_questions

VERSION = "pactloop/local-reader-1"
ID = "qwen25-3b-q4km-cpu-v1"
OPTIONS = {
    "n_gpu_layers": 0,
    "offload_kqv": False,
    "op_offload": False,
    "n_ctx": 8192,
    "n_batch": 256,
    "n_ubatch": 128,
    "n_threads": 4,
    "n_threads_batch": 4,
    "seed": 42,
}
PLAN = {
    "protocol": VERSION,
    "reader": ID,
    "model": "Qwen2.5-3B-Instruct Q4_K_M",
    "weights_sha256": "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d",
    "llama_cpp_python": "0.3.37",
    "options": OPTIONS,
    "temperature": 0,
    "max_tokens": 1,
    "grammar": "root ::= [AB]",
    "template": "Use the packet prompt unchanged, with a fresh context for every ID.",
}


def _engine(weights):
    with Path(weights).open("rb") as file:
        h = sha256()
        for block in iter(lambda: file.read(1024 * 1024), b""):
            h.update(block)
    require(h.hexdigest() == PLAN["weights_sha256"], "Different local model weights")
    import llama_cpp as ll

    require(
        ll.__version__ == PLAN["llama_cpp_python"],
        f"Expected llama-cpp-python {PLAN['llama_cpp_python']}",
    )
    model = ll.Llama(model_path=str(weights), **OPTIONS, verbose=False)

    def infer(prompt):
        model.reset()
        completion = model.create_completion(
            prompt=prompt,
            temperature=PLAN["temperature"],
            seed=OPTIONS["seed"],
            max_tokens=PLAN["max_tokens"],
            grammar=ll.LlamaGrammar.from_string(PLAN["grammar"], verbose=False),
        )
        return completion["choices"][0]["text"]

    return infer


def _header(packet):
    validate_questions(packet)
    require(
        all(q["seed"] == OPTIONS["seed"] for q in packet["questions"]),
        "The reference reader uses one pass at seed 42",
    )
    return {"plan": PLAN, "packet_sha256": packet["sha256"]}


def _read_log(log, packet, header):
    text = log.read_text(encoding="utf8")
    require(text.endswith("\n"), "Incomplete final line in local reader log")
    lines = text.splitlines()
    questions = packet["questions"]
    require(
        lines and lines[0] == _line(header) and len(lines) <= len(questions) + 1,
        "Different packet, reader plan or log length",
    )
    letters = []
    for question, line in zip(questions[: len(lines) - 1], lines[1:], strict=True):
        require(
            line in {_line([question["id"], letter]) for letter in ("A", "B", None)},
            "Unexpected entry in the local reader log",
        )
        letters.append(json.loads(line)[1])
    return letters


def _line(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def run(packet, weights, out):
    """Append only anonymous question IDs and decisions. Resume a completed prefix."""
    header = _header(packet)
    out = Path(out)
    require(not out.exists(), "Choose a fresh answer file")
    log = out.with_suffix(".log.jsonl")
    letters = _read_log(log, packet, header) if log.exists() else []
    pending = packet["questions"][len(letters) :]
    if pending:
        infer = _engine(weights)
        if not log.exists():
            bench.write(log, _line(header) + "\n")
        with log.open("a", encoding="utf8", newline="\n") as file:
            for question in pending:
                reply = infer(question["prompt"])
                letter = reply if reply in ("A", "B") else None
                file.write(_line([question["id"], letter]) + "\n")
                file.flush()
                letters.append(letter)
    result = robustness.answer_packet(packet, ID, letters)
    bench.write(out, result)
    return result


def verify(packet, out):
    """Rebuild the answer packet without loading any inference dependencies."""
    out = Path(out)
    log = out.with_suffix(".log.jsonl")
    letters = _read_log(log, packet, _header(packet))
    require(len(letters) == len(packet["questions"]), "Incomplete local reader log")
    result = robustness.answer_packet(packet, ID, letters)
    require(digest(result) == digest(bench.read(out)), "Answers differ from the log")
    return result


def main(argv=None):
    p = argparse.ArgumentParser(prog="pactloop reader", description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)
    commands.add_parser("plan", help="Show the model, template and generation settings")
    read = commands.add_parser("run", help="Use a local GGUF and keep the first decisions")
    read.add_argument("questions", type=Path)
    read.add_argument("--model", type=Path, required=True)
    read.add_argument("--out", type=Path, required=True)
    check = commands.add_parser("verify", help="Check answers against their local log")
    check.add_argument("questions", type=Path)
    check.add_argument("answers", type=Path)
    args = p.parse_args(argv)
    if args.action == "plan":
        print(json.dumps(PLAN, indent=2))
        return 0
    try:
        packet = bench.read(args.questions)
        result = (
            run(packet, args.model, args.out)
            if args.action == "run"
            else verify(packet, args.answers)
        )
        print(f"{ID}  {len(result['answers'])} answers  {digest(result)}")
        return 0
    except (ValueError, TypeError, OSError, ImportError, RuntimeError, KeyError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
