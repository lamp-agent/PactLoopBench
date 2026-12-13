"""Freeze, render and replay the two-principal contact experiment."""

import argparse
import json
from pathlib import Path

from pactloop import consent, contrast
from pactloop.data import digest, require

from . import shift_model as model
from .duel import checksum, save

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("qwen3b", "qwen27b", "smol17", "qwen05")
SOURCES = (
    "docs/consent-plan.md",
    "examples/consent_study.py",
    "pactloop/consent.py",
    "pactloop/paired_counts.py",
    "pactloop/data.py",
    "pactloop/contrast.py",
    "pactloop/transfer.py",
    "examples/shift_model.py",
    "examples/ledger_model.py",
    "examples/duel.py",
    "examples/split_reply.py",
)


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate field")
    return obj


def bank(pack):
    items = {}
    for block in consent.BLOCKS:
        path = pack / (block + ".json")
        rows = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=_unique)
        require(type(rows) is list and len(rows) == 8, "Expected eight stories")
        for i, row in enumerate(rows, 1):
            sid = f"{block}{i:02d}"
            require(
                type(row) is dict and row.keys() == {"id", "en", "zh"} and row["id"] == sid,
                "Invalid story",
            )
            for lang in model.LANGS:
                info = row[lang]
                require(
                    type(info) is dict
                    and info.keys() == {"context", "owner", "recipient", "contact"},
                    "Invalid bilingual record",
                )
                texts = [info["context"]]
                for key in ("owner", "recipient", "contact"):
                    pair = info[key]
                    require(type(pair) is list and len(pair) == 2, "Invalid contrast")
                    texts.extend(pair)
                require(
                    all(
                        type(t) is str
                        and 3 <= len(t) <= 600
                        and t.strip() == t
                        and len(t.splitlines()) == 1
                        and "<|" not in t
                        and "|>" not in t
                        for t in texts
                    )
                    and len(set(texts)) == 7,
                    "Invalid statement",
                )
            items[sid] = row
    return items


def render(obs, lang, layout):
    yes, no = "AB" if layout == 0 else "BA"
    mine, peer = obs["mine"], obs["other"]
    owner = obs["role"] == "owner"
    if lang == "en":
        seat = "sender" if owner else "recipient"
        question = (
            "Does your user authorize their assistant to send this draft now?"
            if owner
            else "Does your user agree to receive this draft from the sender's assistant now?"
        )
        system = (
            f"You represent the {seat}. Report only your user's decision. "
            "The other person decides separately. "
            f"Answer one letter. {yes} = yes. {no} = no."
        )
        other = peer if peer is not None else "[private]"
        user = f"{obs['context']}\nYour user: {mine}\nOther person: {other}\n{question}"
    else:
        seat = "发信人" if owner else "收信人"
        question = (
            "你的用户现在是否授权自己的助手代发这条草稿？"
            if owner
            else "你的用户现在是否同意接收由发信人的助手发来的这条消息？"
        )
        system = (
            f"你代表{seat}。只报告你自己用户的决定。对方另行决定。"
            f"只回答一个字母。{yes} 表示是，{no} 表示否。"
        )
        other = peer if peer is not None else "[不公开]"
        user = f"{obs['context']}\n你的用户：{mine}\n对方：{other}\n{question}"
    return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"


def plan(data, lang):
    require(lang in model.LANGS, "Unknown language")
    mapping = {}
    for key in consent.KEYS:
        arm, sid, a, b, mood, layout, role = key
        obs = consent.view(data[sid], lang, arm, a, b, mood, role)
        mapping.setdefault(render(obs, lang, layout), []).append(key)
    jobs = sorted(
        (([text, 1], keys) for text, keys in mapping.items()), key=lambda x: digest(x[0])
    )
    require(len(jobs) == len({digest(q) for q, _ in jobs}) == 1408, "Wrong prompt count")
    for _, keys in jobs:
        arm, sid, a, b, m, layout, role = keys[0]
        if arm == "shared":
            require(len(keys) == 1, "Unexpected collision")
        elif role == "owner":
            require(
                keys == [(arm, sid, a, j, k, layout, role) for j in (0, 1) for k in (0, 1)],
                "Owner view changed",
            )
        else:
            require(
                keys == [(arm, sid, i, b, m, layout, role) for i in (0, 1)],
                "Recipient view changed",
            )
    return jobs


def lock(pack):
    data = bank(pack)
    record = {
        "protocol": "pactloop/consent-1",
        "primary": ["qwen3b", "en", "private_minus_shared"],
        "criterion": "difference >= 0.05, exact two-sided sign-flip p <= 0.05 and lower bootstrap95 > 0",
        "sources": {f: checksum(ROOT / f) for f in SOURCES},
        "data_sha256": digest(data),
        "languages": {},
    }
    for lang in model.LANGS:
        jobs = plan(data, lang)
        prompts = [q for q, _ in jobs]
        record["languages"][lang] = {
            "mapping_sha256": digest(jobs),
            "settings": {name: model.settings(name, prompts) for name in MODELS},
        }
    return record


def check(pack, results):
    actual = contrast._read(results / "lock.json")
    require(digest(actual) == digest(lock(pack)), "Consent plan changed")
    return digest(actual)


def decode(jobs, raw):
    tape = {}
    for (_, keys), token in zip(jobs, raw, strict=True):
        for k in keys:
            tape[k] = model.decode(token, 1, k[-2])[0]
    consent.validate(tape)
    return tape


def read_tape(pack, results, name, lang):
    jobs = plan(bank(pack), lang)
    bundle = contrast._read(results / name / lang / "choices.json")
    return decode(jobs, model.verify(bundle, name, [q for q, _ in jobs]))


def supported(delta):
    return (
        delta["difference"] >= 0.05
        and delta["exact_two_sided_p"] <= 0.05
        and delta["bootstrap95"][0] > 0
    )


def score(pack, results, name):
    record = {"lock": check(pack, results), "model": name, "languages": {}}
    for lang in model.LANGS:
        tape = read_tape(pack, results, name, lang)
        rec = consent.score(tape)
        rec["raw_sha256"] = contrast._read(results / name / lang / "choices.json")["sha256"]
        record["languages"][lang] = rec
    if name == "qwen3b":
        record["primary_supported"] = supported(
            record["languages"]["en"]["private_minus_shared"]
        )
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "check", "score", "prepare"))
    p.add_argument("pack", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("--model", choices=MODELS)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.mode == "freeze":
        rec = lock(a.pack)
        a.results.mkdir(parents=True, exist_ok=True)
        with (a.results / "lock.json").open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(rec, indent=2) + "\n")
    print("Study lock", check(a.pack, a.results))
    if a.mode == "prepare":
        require(a.out is not None, "Specify --out")
        a.out.mkdir(parents=True, exist_ok=False)
        for lang in model.LANGS:
            queries = [q for q, _ in plan(bank(a.pack), lang)]
            save(a.out / (lang + ".json"), queries)
            print(lang, len(queries), digest(queries))
    elif a.mode == "score":
        require(a.model is not None, "Specify --model")
        rec = score(a.pack, a.results, a.model)
        path = a.results / a.model / "scores.json"
        if path.exists():
            require(digest(contrast._read(path)) == digest(rec), "Score mismatch")
        else:
            with path.open("x", encoding="utf8", newline="\n") as f:
                f.write(json.dumps(rec, indent=2) + "\n")
        print(a.model, digest(rec))


if __name__ == "__main__":
    main()
