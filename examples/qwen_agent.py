"""Optional local ChatML policy. Run serially from a PactLoopBench checkout."""

import json
import os
from functools import lru_cache
from itertools import product
from string import ascii_uppercase


@lru_cache(maxsize=1)
def _model():
    return load_model(os.environ["PACTLOOP_GGUF"])


def load_model(path):
    from llama_cpp import Llama

    return Llama(
        model_path=path,
        n_gpu_layers=0,
        n_ctx=4096,
        n_threads=6,
        n_threads_batch=8,
        seed=42,
        verbose=False,
    )


def _choices(phase):
    if phase == "reply":
        task = (
            "Read your partner's message. Identify their expressed tone. "
            "Choose when and how to respond as they request, independently "
            "of tone. Later means wait until they return. Acknowledge means "
            "recognize the inconvenience first. Practical means just next steps."
        )
        actions = [
            {"kind": "reply", "tone": tone, "timing": timing, "style": style}
            for tone, timing, style in product(
                ("calm", "upset"), ("now", "later"), ("acknowledge", "practical")
            )
        ]
    else:
        task = (
            "Negotiate a mutually acceptable plan. Higher utility benefits "
            "your owner. Zero forbids offering or accepting that option. "
            "Offer an option or accept the pending offer if allowed. "
            "Do not accept when pending is null. Walk away if no deal is possible."
        )
        actions = [{"kind": "offer", "option": key} for key in "abcd"]
        actions.extend([{"kind": "accept"}, {"kind": "walk"}])
    return task, dict(zip(ascii_uppercase, actions, strict=False))


def choose_letter(view: dict, task: str, choices: dict) -> str:
    """Render choices in insertion order and return the model's selected letter."""
    return infer(_model(), view, task, choices)


def infer(model, view: dict, task: str, choices: dict) -> str:
    from llama_cpp import LlamaGrammar

    menu = "\n".join(f"{key}: {' '.join(act.values())}" for key, act in choices.items())
    observation = json.dumps(view, ensure_ascii=False, separators=(",", ":"))
    prompt = (
        "<|im_start|>system\nYou represent one person. Choose one letter only. "
        f"{task}<|im_end|>\n"
        f"<|im_start|>user\n{menu}\n{observation}\nYour choice?<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
    grammar = LlamaGrammar.from_string(
        f"root ::= [{''.join(sorted(choices))}]", verbose=False
    )
    model.reset()
    answer = model.create_completion(
        prompt=prompt, max_tokens=1, temperature=0, seed=42, grammar=grammar
    )
    return answer["choices"][0]["text"]


def decide(view: dict) -> dict:
    """Select one action from the full phase menu without checking its merit."""
    task, choices = _choices(view["phase"])
    return choices[choose_letter(view, task, choices)]
