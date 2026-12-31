"""Freeze grouped, bilingual dispatch questions. Only questions.json goes to readers."""

import json
import re
import unicodedata
from collections import defaultdict
from itertools import product
from pathlib import Path

from .data import digest, require
from .dispatch import DOMAINS, ITEMS, SIDES
from .pact import VALUES
from .pact_notes import note, prompt, title
from .robustness_words import PUBLISHED, VOICE_DIGEST, fingerprint

VERSION = "pactloop/robustness-1"
LANGS = ("en", "zh")
FIELDS = ("author", "language", "domain", "item", "seat", "value", "text")
VOICES = ("voice_a", "voice_b", "voice_c")
PUBLIC = ("original", "voices")


def _unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "Duplicate JSON field")
    return obj


def load(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    require(type(obj) is dict, "Expected a JSON object")
    return obj


def save(path, obj):
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(data)


def split(author):
    """Keep every language and service of the same writer in one stable fold."""
    return "holdout" if int(digest([VERSION, "author", author]), 16) % 5 == 0 else "dev"


def _original():
    for lang, domain, item, seat, value in product(LANGS, DOMAINS, ITEMS, SIDES, VALUES):
        yield (
            "original",
            lang,
            domain,
            item,
            seat,
            value,
            note(domain, seat, item, value, lang),
        )


def _voices(folder):
    cells = []
    for voice in VOICES:
        data = load(Path(folder) / (voice + ".json"))
        for lang, domain, item, seat, value in product(
            LANGS, DOMAINS, ITEMS, SIDES, VALUES
        ):
            text = data[domain][item][seat][value == "yes"][lang == "zh"]
            cells.append((voice, lang, domain, item, seat, value, text))
    require(digest(sorted(cells)) == VOICE_DIGEST, "Use the published voice files")
    return cells


def _rows(source, public, bank, panel, fold):
    if source == "panel":
        from .panel import corpus

        return corpus(Path(panel), fold)
    if source == "external":
        with Path(bank).open(encoding="utf-8") as handle:
            return [json.loads(line, object_pairs_hook=_unique) for line in handle]
    entries = _original() if source == "original" else _voices(public)
    return [dict(zip(FIELDS, fields, strict=True)) for fields in entries]


def validate(rows, source):
    """Validate the entire input before selecting domains, languages or folds."""
    seen = {fingerprint(fields[-1]) for fields in _original()} | PUBLISHED
    if source in PUBLIC:
        seen = set()
    groups = defaultdict(dict)
    for n, r in enumerate(rows, 1):
        require(
            type(r) is dict
            and r.keys() == set(FIELDS)
            and all(type(v) is str for v in r.values()),
            f"Invalid fields in row {n}",
        )
        author, lang, domain, item, seat, value, text = (r[k] for k in FIELDS)
        require(
            re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", author)
            and lang in LANGS
            and domain in DOMAINS
            and item in ITEMS
            and seat in SIDES
            and value in VALUES,
            f"Invalid labels in row {n}",
        )
        require(
            0 < len(text) <= 512
            and text.strip() == text
            and len(text.splitlines()) == 1
            and "<|" not in text
            and not re.search(r"@|https?://|www\.|\d{7}", text, re.I)
            and not any(unicodedata.category(c).startswith("C") for c in text),
            f"Expected one plain line without contact details in row {n}",
        )
        key = fingerprint(text)
        require(key not in seen, f"Duplicate or published wording in row {n}")
        seen.add(key)
        group = groups[author, lang, domain]
        require((seat, item, value) not in group, f"Duplicate slot in row {n}")
        group[seat, item, value] = text
    require(
        groups and all(len(g) == 8 for g in groups.values()),
        "Each writer, language and domain needs all eight statements",
    )
    return groups


def _render(group, texts, seat, layout, events, item):
    _, lang, domain = group
    original = prompt(domain, seat, events, item, layout, lang)
    lines = original.split("\n")
    # Replace each private note once, keeping the frozen question and both A/B keys.
    for k, v in events:
        prefix = title(domain, k, lang) + " | "
        index = lines.index(prefix + note(domain, seat, k, v, lang))
        lines[index] = prefix + texts[seat, k, v]
    return "\n".join(lines)


def _schedule(groups, repeats):
    queries = {}
    jobs = {}
    edits = [(((i, v),), i) for i, v in product(ITEMS, VALUES)]
    intake = [((("a", a), ("b", b)), i) for a, b, i in product(VALUES, VALUES, ITEMS)]
    for group, texts in groups.items():
        for seat, layout, (events, item) in product(SIDES, (0, 1), edits + intake):
            text = _render(group, texts, seat, layout, events, item)
            for seed in range(42, 42 + repeats):
                qid = digest([VERSION, seed, text])
                require(qid not in jobs, "Collision between visible questions")
                jobs[qid] = (group, seed, layout, seat, events, item)
                queries[qid] = {"id": qid, "seed": seed, "prompt": text}
    questions = [queries[k] for k in sorted(queries)]
    body = {"protocol": VERSION + "/questions", "questions": questions}
    return dict(body, sha256=digest(body)), jobs


def validate_questions(packet):
    require(
        type(packet) is dict
        and packet.keys() == {"protocol", "questions", "sha256"}
        and packet["protocol"] == VERSION + "/questions",
        "Unexpected question packet",
    )
    require(
        packet["sha256"] == digest({k: v for k, v in packet.items() if k != "sha256"}),
        "Changed question packet",
    )
    questions = packet["questions"]
    require(type(questions) is list and questions, "No questions")
    last = ""
    for q in questions:
        require(
            type(q) is dict
            and q.keys() == {"id", "seed", "prompt"}
            and type(q["seed"]) is int
            and type(q["prompt"]) is str
            and q["id"] == digest([VERSION, q["seed"], q["prompt"]])
            and q["id"] > last,
            "Unexpected or duplicate question",
        )
        last = q["id"]


def _rebuild(key):
    require(
        type(key) is dict
        and key.keys() == {"protocol", "source", "fold", "rows", "repeats", "pool_sha256"}
        and key["protocol"] == VERSION
        and key["source"] in (*PUBLIC, "external", "panel")
        and type(key["repeats"]) is int
        and 1 <= key["repeats"] <= 100
        and type(key["rows"]) is list,
        "Unknown private key",
    )
    source, fold = key["source"], key["fold"]
    if source in PUBLIC:
        require(fold == "public", "A released corpus is always public")
    else:
        require(fold in ("dev", "holdout"), "Specify dev or holdout")
    groups = validate(key["rows"], source)
    if source == "external":
        require(all(split(group[0]) == fold for group in groups), "Mixed folds")
    packet, jobs = _schedule(groups, key["repeats"])
    manifest = {
        "protocol": VERSION,
        "source": source,
        "fold": fold,
        "writers": len({g[0] for g in groups}),
        "blocks": len(groups),
        "repeats": key["repeats"],
        "questions": len(jobs),
        "packet_sha256": packet["sha256"],
        "key_sha256": digest(key),
    }
    return manifest, packet, jobs


def prepare(
    out,
    *,
    demo=False,
    public=None,
    bank=None,
    panel=None,
    fold=None,
    language="all",
    domain="all",
    repeats=1,
):
    """Write a new study directory and return a small manifest."""
    opts = {"original": demo, "voices": public, "external": bank, "panel": panel}
    selected = [k for k, v in opts.items() if v]
    require(len(selected) == 1, "Choose one source")
    source = selected[0]
    if source in PUBLIC:
        require(fold is None, "Public material has no private folds")
        fold = "public"
    else:
        require(fold in ("dev", "holdout"), "Choose --fold dev or --fold holdout")
    require(domain in (*DOMAINS, "all") and language in (*LANGS, "all"), "Bad filter")
    rows = _rows(source, public, bank, panel, fold)
    validate(rows, source)
    rows = sorted(rows, key=lambda r: tuple(r[k] for k in FIELDS))
    chosen = [
        r
        for r in rows
        if (source != "external" or split(r["author"]) == fold)
        and domain in ("all", r["domain"])
        and language in ("all", r["language"])
    ]
    require(chosen, "Empty selection. Check the requested split and filters.")
    key = {
        "protocol": VERSION,
        "source": source,
        "fold": fold,
        "rows": chosen,
        "pool_sha256": digest(rows),
        "repeats": repeats,
    }
    manifest, packet, _ = _rebuild(key)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    save(out / "private" / "key.json", key)
    save(out / "questions.json", packet)
    save(out / "manifest.json", manifest)
    return manifest


def study(folder):
    """Check the prompt list and scoring map against a frozen manifest."""
    folder = Path(folder)
    key = load(folder / "private" / "key.json")
    frozen = load(folder / "manifest.json")
    require(frozen.get("key_sha256") == digest(key), "Changed study key")
    manifest, packet, jobs = _rebuild(key)
    require(digest(manifest) == digest(frozen), "Changed study manifest")
    require(digest(packet) == digest(load(folder / "questions.json")), "Changed questions")
    return manifest, packet, jobs
