"""Build personal offline kits in a fresh folder. Never package existing returns."""

import argparse
import csv
import re
import shutil
from configparser import ConfigParser
from email.parser import BytesParser
from hashlib import sha256
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pactloop import __version__, bench, fieldwork
from pactloop.data import require

ROOT = Path(__file__).resolve().parents[1]
WHEEL = fieldwork.WHEEL
URL = "https://github.com/lamp-agent/PactLoopBench/blob/main/"
COMMON = (
    "teams",
    "teams.zh-CN",
    "quickstart",
    "quickstart.zh-CN",
    "wire",
    "chat",
    "pact",
    "timeline",
    "rapport",
    "council",
    "mcp",
    "openclaw",
    "frameworks",
    "a2a",
)
ORGANIZER = ("coordinator", "coordinator.zh-CN", "panel", "robustness")


def check_wheel(path):
    """Only distribute a wheel from this checkout. The builder must trust its source."""
    require(path.name == WHEEL, f"Use a clean build of {WHEEL}")
    package = ROOT / "pactloop"
    files = {
        f"pactloop/{p.name}": p for p in package.iterdir() if p.suffix in {".py", ".json"}
    }
    with ZipFile(path) as z:
        names = z.namelist()
        require(
            len(names) == len(set(names))
            and {n for n in names if n.startswith("pactloop/")} == files.keys()
            and all(
                n in files or n.startswith(f"pactloopbench-{__version__}.dist-info/")
                for n in names
            )
            and all(z.read(k) == p.read_bytes() for k, p in files.items()),
            "The bundled package differs from this checkout",
        )
        meta = f"pactloopbench-{__version__}.dist-info/"
        require(
            {meta + f for f in ("METADATA", "WHEEL", "RECORD", "entry_points.txt")}
            <= set(names),
            "Expected installable wheel metadata",
        )
        metadata = BytesParser().parsebytes(z.read(meta + "METADATA"), headersonly=True)
        tags = BytesParser().parsebytes(z.read(meta + "WHEEL"), headersonly=True)
        scripts = ConfigParser(interpolation=None)
        scripts.read_string(z.read(meta + "entry_points.txt").decode())
        listed = list(csv.reader(z.read(meta + "RECORD").decode().splitlines()))
        require(
            metadata["Name"] == "pactloopbench"
            and metadata["Version"] == __version__
            and "py3-none-any" in tags.get_all("Tag", [])
            and scripts.get("console_scripts", "pactloop", fallback=None)
            == "pactloop.cli:main"
            and len(listed) == len(names)
            and all(len(row) == 3 for row in listed)
            and {row[0] for row in listed} == set(names),
            "Use the matching Python wheel with its pactloop console command",
        )


def archive(folder, target):
    """Archive only the supplied fresh tree. Retain the empty inboxes on Windows."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x", ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(folder.rglob("*")):
            name = path.relative_to(folder).as_posix()
            if path.is_dir():
                slot = ZipInfo(name + "/")
                slot.external_attr = (0o40755 << 16) | 0x10
                z.writestr(slot, b"")
            else:
                z.writestr(ZipInfo(name), path.read_bytes(), compress_type=ZIP_DEFLATED)


def _page(body, lang, home):
    return f"""<!doctype html>
<html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<meta name="referrer" content="no-referrer">
<title>PactLoopBench · {__version__}</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f6f7f3;color:#1d2c30;font:16px/1.75 system-ui,sans-serif}}
main{{margin:auto;max-width:56rem;padding:2rem clamp(1rem,4vw,3rem) 6rem;overflow-wrap:anywhere}}
nav{{display:flex;justify-content:space-between;font:600 14px system-ui;color:#516261;
border-bottom:2px solid #1d7063;padding:0 0 1em;gap:1em;flex-wrap:wrap}}
a{{color:#08665f;text-decoration-thickness:1px;text-underline-offset:3px}}
h1,h2,h3{{line-height:1.28;letter-spacing:-.02em}}
h1{{font-size:clamp(1.8rem,5vw,2.7rem)}}h2{{margin-top:1.8em;font-size:1.4rem}}
code{{font-size:.9em;background:#e5ece5;padding:.15em .3em;border-radius:4px}}
blockquote,pre{{margin:1.2em 0;padding:1rem 1.2rem;border-radius:6px;background:white}}
blockquote{{border-left:4px solid #df9a40}}pre{{white-space:pre-wrap;background:#183739;color:#f5fff9}}
pre code{{background:transparent;padding:0;word-break:break-word}}
table{{border-collapse:collapse;display:block;overflow-x:auto}}
td,th{{padding:.48em .9em;border:1px solid #ced9d2;text-align:left}}
th{{background:#e3ede6}}li+li{{margin-top:.35em}}
@media print{{body{{background:white}}pre,blockquote{{border:1px solid #555;color:black}}}}
</style><main><nav><a href="{home}">PactLoopBench</a><span>{__version__}</span></nav>
{body}</main></html>
"""


def _manual(folder, *, organizer, html):
    docs = folder / "docs"
    docs.mkdir()
    included = {f"{name}.md" for name in COMMON + (ORGANIZER if organizer else ())}

    def link(match, web):
        address, _, anchor = match.group(1).partition("#")
        if address.startswith("https://") or not address:
            return match.group(0)
        if address in included:
            if web:
                return "](" + address[:-3] + ".html)"
            return match.group(0)
        repo = address[3:] if address.startswith("../") else "docs/" + address
        return f"]({URL}{repo}" + ("#" + anchor if anchor else "") + ")"

    if html:
        from markdown_it import MarkdownIt

        md = MarkdownIt("commonmark", {"html": False}).enable("table")
    for name in sorted(included):
        raw = (ROOT / "docs" / name).read_text(encoding="utf8")
        bench.write(docs / name, re.sub(r"\]\(([^)]+)\)", lambda m: link(m, False), raw))
        if html:
            page = md.render(re.sub(r"\]\(([^)]+)\)", lambda m: link(m, True), raw))
            lang = "zh-CN" if ".zh-CN." in name else "en"
            bench.write(docs / (name[:-3] + ".html"), _page(page, lang, "../START.html"))


def _attach(folder, wheel, organizer, html):
    if not organizer:
        shutil.copyfile(wheel, folder / WHEEL)
    shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE")
    _manual(folder, organizer=organizer, html=html)
    if not organizer:
        text = (folder / "START.txt").read_text(encoding="utf8")
        title = "团队接入试用 · Team trial"
        guide = "teams"
    else:
        reg = bench.read(folder / "registration.json")
        title = "组织者手册 · Organizer kit"
        guide = "coordinator"
        text = f"""PactLoopBench {__version__}    |    {reg["mode"].upper()}
Private organizer copy / 仅供组织者保管

保留原始压缩包并在独立位置记录登记指纹。请先阅读 docs/coordinator.zh-CN.md。
分发前落实联系方式、参与同意、撤回和清理安排。整包、登记文件和原始回执不得公开。
每种语言使用不同的 4 位作者和另外 3 位读者。每人只发自己的个人表单和参与说明。
读者表单在作者回收并完成检查后生成。请勿预填。团队只接收 packets 中自己的一份 ZIP。
团队回执放入 trial/returns，试用说明见 docs/teams.zh-CN.md。

Keep the original archive and registration digest separately. Read docs/coordinator.md.
Confirm consent, contact, retention and withdrawals before sharing any files.
Issue just one form per person. Use disjoint groups of four authors and three readers
per language. Issue reader forms only after collecting and screening all writing.
Give each independent team just its own ZIP in packets. Save receipts in trial/returns.
See docs/teams.md. Keep the full folder, registries and returns private.

Python 3.10+    |    From this folder after extraction / 解压后在此目录执行
python -m pip install --no-index --no-deps --find-links . pactloopbench=={__version__}
python -m pactloop.cli fieldwork . --expect-registration {reg["sha256"]}
"""
        bench.write(folder / "START.txt", text)
    if html:
        body = (
            f"<h1>{title}</h1>"
            f'<p><a href="docs/{guide}.zh-CN.html">中文指南</a>　'
            f'<a href="docs/{guide}.html">English guide</a>　'
            '<a href="START.txt">TXT</a></p>'
        )
        body += "<pre>" + escape(text) + "</pre>"
        if organizer:
            body += "<h2>独立团队 · Independent teams</h2><ul>"
            for path in sorted((folder / "packets").glob("*.zip")):
                body += f'<li><a href="packets/{path.name}">{path.name}</a></li>'
            body += '</ul><a href="docs/teams.zh-CN.html">团队说明</a>　'
            body += '<a href="docs/teams.html">Team instructions</a>'
        bench.write(folder / "START.html", _page(body, "zh-CN", "START.html"))


def build(out, wheel, *, practice=False, html=False):
    check_wheel(wheel)
    require(not out.exists(), "Use a new output path for each registration")
    with TemporaryDirectory(prefix="pactloop-") as tmp:
        root = Path(tmp) / "organizer"

        def distribute(folder):
            shutil.copyfile(wheel, folder / WHEEL)
            for issued in sorted((folder / "trial/teams").iterdir()):
                packet = Path(tmp) / issued.name
                shutil.copytree(issued, packet)
                _attach(packet, wheel, False, html)
                mode = "practice" if practice else "field"
                target = folder / "packets" / f"{mode}-team-{issued.name}.zip"
                archive(packet, target)
                with ZipFile(target) as z:
                    require(
                        all(z.read(f.name) == f.read_bytes() for f in issued.iterdir())
                        and z.read(WHEEL) == wheel.read_bytes(),
                        "The trial packet differs from the original assignment",
                    )

        registration = fieldwork.prepare(root, practice=practice, distribute=distribute)
        _attach(root, wheel, True, html)
        result = fieldwork.status(root, registration)
        require(result["teams"]["attempts"] == 0, "Expected blank registration")
        archive(root, out)
    return registration


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wheel", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--practice", action="store_true", help="For rehearsals only")
    p.add_argument(
        "--html", action="store_true", help="Also render guides with markdown-it-py"
    )
    a = p.parse_args()
    reg = build(a.out, a.wheel, practice=a.practice, html=a.html)
    print("Registration", reg)
    print("Archive SHA-256", sha256(a.out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
