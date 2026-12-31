"""Collect blind readings of privately authored instructions offline."""

import argparse
import json
import re
import secrets
import unicodedata
from pathlib import Path

from .contrast import _read
from .data import digest, require
from .pact_notes import note, title
from .panel_page import render
from .panel_stats import KEYS, RATINGS, analyze
from .robustness_words import PUBLISHED, fingerprint

VERSION = "pactloop/panel-1"
FOLDS = ("dev", "holdout")
SPEAKERS = {
    "calendar": (("Organizer", "会议发起人"), ("Guest", "参会人")),
    "booking": (("Organizer", "活动发起人"), ("Co-organizer", "活动合办人")),
    "message": (("Sender", "发信人"), ("Recipient", "收信人")),
}


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n"


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(data)


def _roster(path, language, authors, readers, holdout, practice):
    require(language in ("en", "zh"), "Choose one language per study")
    require(type(authors) is int and 2 <= authors <= 40, "Use 2 to 40 authors")
    require(type(readers) is int and 2 <= readers <= 40, "Use 2 to 40 readers")
    require(
        type(holdout) is int and 1 <= holdout < authors,
        "Reserve at least one author per fold",
    )
    require(type(practice) is bool, "Invalid study mode")
    path.mkdir(parents=True, exist_ok=False)
    group = {
        "protocol": VERSION,
        "mode": "practice" if practice else "field",
        "language": language,
        "authors": ["a" + secrets.token_hex(8) for _ in range(authors)],
        "readers": ["r" + secrets.token_hex(8) for _ in range(readers)],
        "holdout": holdout,
    }
    _write(path / "study.json", _dump({"setup": group, "sha256": digest(group)}))


def _study(path):
    record = _read(path / "study.json")
    group = record.get("setup")
    require(
        set(record) == {"setup", "sha256"}
        and isinstance(group, dict)
        and set(group) == {"protocol", "mode", "language", "authors", "readers", "holdout"}
        and group["protocol"] == VERSION
        and group["mode"] in ("field", "practice")
        and group["language"] in ("en", "zh")
        and digest(group) == record.get("sha256"),
        "Study registration changed",
    )
    for role in ("authors", "readers"):
        codes = group[role]
        require(
            type(codes) is list
            and 2 <= len(codes) <= 40
            and all(
                type(k) is str and re.fullmatch(role[0] + "[a-f0-9]{16}", k) for k in codes
            )
            and len(codes) == len(set(codes)),
            "Bad participant codes",
        )
    require(
        type(group["holdout"]) is int and 1 <= group["holdout"] < len(group["authors"]),
        "Invalid holdout",
    )
    return group


def _split(group):
    # Fixed before any writing. Reordering the list cannot change membership.
    ordered = sorted(group["authors"], key=lambda x: digest(["author-fold", x]))
    n = group["holdout"]
    return {"dev": ordered[n:], "holdout": ordered[:n]}


def _form(group, code, notes=None):
    """Only the coordinator receives the mapping from opaque item IDs to intentions."""
    writing = notes is None
    lang = group["language"]
    role = "author" if writing else "reader"
    tasks = []
    keybook = {}
    slots = [(code, key) for key in KEYS] if writing else notes.keys()
    for author, key in slots:
        d, item, seat, intent = key
        opaque = digest(["question", code, author, key])[:24]
        entry = {
            "id": opaque,
            "speaker": SPEAKERS[d][seat == "right"][lang == "zh"],
            "action": title(d, item, lang),
        }
        if writing:
            entry["intent"] = intent
        else:
            entry["text"] = notes[author, key]
            order = int(digest(["order", author, key])[0], 16)
            entry["reverse"] = bool((order + group["readers"].index(code)) % 2)
        tasks.append(entry)
        keybook[opaque] = (author, key)
    require(len(tasks) == len(keybook), "Repeated question ID")
    form = {
        "protocol": VERSION,
        "mode": group["mode"],
        "language": lang,
        "role": role,
        "code": code,
        "tasks": sorted(tasks, key=lambda question: question["id"]),
    }
    return form, keybook


def _issue(folder, group, notes=None):
    field = "authors" if notes is None else "readers"
    folder.mkdir()
    (folder / "forms").mkdir()
    (folder / "returns").mkdir()
    for code in group[field]:
        form, _ = _form(group, code, notes)
        _write(folder / "forms" / (code + ".html"), render(form, digest([group, form])))


def init(out, language, authors=2, readers=2, holdout=1, practice=False):
    """Reserve one anonymous packet per participant. Never reuse a directory."""
    path = Path(out)
    _roster(path, language, authors, readers, holdout, practice)
    _issue(path / "authors", _study(path))


def _entries(folder, group, notes=None, *, partial=False):
    """Check complete, independently assigned packets before using any answer."""
    field = "authors" if notes is None else "readers"
    folder = folder / field
    required = {c + ".json" for c in group[field]}
    returned = {p.name for p in (folder / "returns").glob("*.json")}
    require(
        returned <= required if partial else returned == required,
        f"Need exactly one JSON file per code in {field}/returns",
    )
    issued = {p.name for p in (folder / "forms").glob("*.html")}
    require(issued == {c + ".html" for c in group[field]}, f"Check {field}/forms")
    for code in group[field]:
        form, keys = _form(group, code, notes)
        token = digest([group, form])
        page = folder / "forms" / (code + ".html")
        require(
            page.read_bytes() == render(form, token).encode(), f"Changed form for {code}"
        )
        if code + ".json" not in returned:
            continue
        record = _read(folder / "returns" / (code + ".json"))
        fieldwork = group["mode"] == "field"
        require(
            set(record) == {"packet", "code", "mode", "consent", "independent", "answers"}
            and record["packet"] == token
            and record["mode"] == group["mode"]
            and record["code"] == code
            and record["consent"] is fieldwork
            and record["independent"] is fieldwork,
            f"Missing consent, independence or wrong packet for {code}",
        )
        answers = record["answers"]
        require(
            type(answers) is dict and answers.keys() == keys.keys(),
            f"Missing or extra answers from {code}",
        )
        if notes is not None:
            require(
                all(v in RATINGS for v in answers.values()), f"Invalid rating from {code}"
            )
        yield {keys[q["id"]]: answers[q["id"]] for q in form["tasks"]}


def _writing(path, group, *, partial=False):
    signature = dict.fromkeys(PUBLISHED, "the public study")
    for d, i, s, v in KEYS:
        for lang in ("en", "zh"):
            signature[fingerprint(note(d, s, i, v, lang))] = "the public study"
    bank = {}
    for sheet in _entries(path, group, partial=partial):
        for position, ((author, key), text) in enumerate(sheet.items(), 1):
            place = f"{author} #{position}"
            require(
                type(text) is str
                and 1 <= len(text) <= 240
                and text == text.strip()
                and len(text.splitlines()) == 1
                and "<|" not in text
                and all(unicodedata.category(c)[0] != "C" for c in text)
                and any(ch.isalpha() for ch in text)
                and not re.search(r"@|https?://|www\.|\d{7}", text, re.I),
                f"Check wording and remove any contact details at {place}",
            )
            mark = fingerprint(text)
            require(
                mark not in signature,
                f"Repeated wording at {place}, also in {signature.get(mark)}",
            )
            signature[mark] = place
            bank[author, key] = text
    return bank


def status(study, expect_registration=None):
    """Check the forms and returns received so far, without issuing or scoring."""
    path = Path(study)
    group = _study(path)
    registration = digest(group)
    require(
        expect_registration is None or registration == expect_registration,
        "This study differs from the saved registration",
    )
    notes = _writing(path, group, partial=True)
    writers = len(notes) // len(KEYS)
    readers = 0
    stage = "authors" if writers < len(group["authors"]) else "review"
    if (path / "readers").exists():
        require(stage == "review", "An author return is missing after reader assignment")
        readers = sum(1 for _ in _entries(path, group, notes, partial=True))
        stage = "readers" if readers < len(group["readers"]) else "score"
    if (path / "private").exists():
        require(stage == "score", "Missing returns in a scored study")
        stage = "verify"
    return {
        "mode": group["mode"],
        "language": group["language"],
        "sha256": registration,
        "authors": writers,
        "authors_expected": len(group["authors"]),
        "holdout": group["holdout"],
        "readers": readers,
        "readers_expected": len(group["readers"]),
        "stage": stage,
    }


def blind(study):
    """Build independently shuffled reader forms without author IDs or intent labels."""
    path = Path(study)
    group = _study(path)
    bank = _writing(path, group)
    _issue(path / "readers", group, bank)


def _analyze(path, group):
    notes = _writing(path, group)
    judgments = list(_entries(path, group, notes))
    report = {
        "protocol": VERSION,
        "mode": group["mode"],
        "language": group["language"],
        "readers": len(judgments),
        "folds": {},
    }
    files = {}
    study_id = digest(group)
    disagreements = {"mode": group["mode"], "folds": {}}
    for fold, authors in _split(group).items():
        report["folds"][fold], eligible, disputes = analyze(authors, judgments)
        disagreements["folds"][fold] = disputes
        lines = []
        if group["mode"] == "field":
            for author in eligible:
                for key in KEYS:
                    d, item, seat, intent = key
                    # Keep each private line distinct from a freely splittable --bank
                    # entry. Only corpus() unwraps it, after checking the study lock.
                    entry = dict(
                        author=author,
                        domain=d,
                        item=item,
                        seat=seat,
                        value=intent,
                        language=group["language"],
                        text=notes[author, key],
                    )
                    lines.append(
                        _dump(
                            {
                                "panel": VERSION,
                                "study_sha256": study_id,
                                "fold": fold,
                                "entry": entry,
                            }
                        )
                    )
        files[fold + ".jsonl"] = "".join(lines)
    files["review.json"] = _dump(disagreements)
    # Keep individual keys and response hashes out of the shareable report.
    returns = [
        (c, _read(path / role / "returns" / (c + ".json")))
        for role in ("authors", "readers")
        for c in group[role]
    ]
    files["lock.json"] = _dump(
        {
            "study": study_id,
            "responses": digest(returns),
            "summary": digest(report),
            "outputs": {name: digest(text) for name, text in files.items()},
        }
    )
    return report, files


def _check(path, files):
    for name, body in files.items():
        require(
            (path / "private" / name).read_bytes() == body.encode(),
            "Changed study record or response bank",
        )


def score(study, out):
    """Seal the response banks and save counts without text or participant IDs."""
    path = Path(study)
    output = Path(out)
    for folder in ("private", "authors", "readers"):
        require(
            not output.resolve().is_relative_to((path / folder).resolve()),
            "Choose an output outside the participant folders",
        )
    require(not output.exists(), "Choose a new output path")
    report, files = _analyze(path, _study(path))
    private = path / "private"
    if private.exists():
        _check(path, files)
    else:
        private.mkdir()
        for name, text in files.items():
            _write(private / name, text)
    _write(output, json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    return report


def verify(study, report):
    """Recompute counts and check the original submissions against the private lock."""
    path = Path(study)
    observed, files = _analyze(path, _study(path))
    _check(path, files)
    require(digest(_read(Path(report))) == digest(observed), "Aggregate report changed")
    return observed


def corpus(study, fold):
    """Return a verified local bank with full independent agreement for every author."""
    path = Path(study)
    require(fold in FOLDS, "Choose dev or holdout")
    group = _study(path)
    require(group["mode"] == "field", "Practice forms cannot supply research data")
    _, files = _analyze(path, group)
    _check(path, files)
    lines = files[fold + ".jsonl"].splitlines()
    require(lines, "No complete author set with unanimous matching labels in this fold")
    return [json.loads(line)["entry"] for line in lines]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pactloop panel", description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    setup = modes.add_parser("init", help="Create a new private author packet directory")
    setup.add_argument("--out", type=Path, required=True)
    setup.add_argument("--language", choices=("en", "zh"), required=True)
    setup.add_argument("--authors", type=int, default=2)
    setup.add_argument("--readers", type=int, default=2)
    setup.add_argument("--holdout", type=int, default=1)
    setup.add_argument(
        "--practice",
        action="store_true",
        help="Keep rehearsal data out of research exports",
    )
    for name, help_text in (
        ("status", "Check forms and count valid returns without changing any files"),
        ("blind", "Check author returns and issue independent reader forms"),
        ("score", "Check all responses, seal the private banks and write aggregate counts"),
        ("verify", "Recompute the report from sealed participant responses"),
    ):
        sub = modes.add_parser(name, help=help_text)
        sub.add_argument("study", type=Path)
        if name == "status":
            sub.add_argument("--expect-registration", help="Previously saved study digest")
        elif name == "score":
            sub.add_argument("--out", type=Path, required=True)
        elif name == "verify":
            sub.add_argument("report", type=Path)
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    try:
        if command == "init":
            init(**args)
            print("Private author forms", args["out"] / "authors" / "forms")
        elif command == "status":
            state = status(**args)
            print(
                "{mode} {language} | authors {authors}/{authors_expected} | "
                "holdout {holdout} | readers {readers}/{readers_expected} | "
                "stage {stage}".format_map(state)
            )
            print(state["sha256"])
        elif command == "blind":
            blind(**args)
            print("Private reader forms", args["study"] / "readers" / "forms")
        else:
            result = score(**args) if command == "score" else verify(**args)
            print(result["mode"], result["language"], digest(result))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
