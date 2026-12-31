"""Bilingual, self-contained introductions to the organizer and team packets."""

from html import escape

from pactloop import __version__, bench

STYLE = """
:root{font:16px/1.65 system-ui,"Microsoft YaHei UI",sans-serif;color:#152e2c;background:#f6f7f3}
*{box-sizing:border-box}
body{max-width:1080px;margin:0 auto;padding:0 clamp(1rem,4vw,3rem) 3rem}
body>input{position:absolute;opacity:0;width:1px;height:1px}
main{overflow-wrap:anywhere}
header,.brand,.links,.meta{display:flex;align-items:center;gap:.8rem;flex-wrap:wrap}
header{min-height:76px;gap:0}
.brand{font-size:1.1rem;font-weight:750;letter-spacing:-.02em;gap:.5rem;margin-right:auto}
svg{width:32px;height:32px}
label{display:inline-flex;align-items:center;justify-content:center;min-height:37px;min-width:68px;
 border:1px solid #b3c9bd;cursor:pointer;font-weight:600;font-size:.86rem;padding:.35em .9em}
label[for=zh]{border-radius:7px 0 0 7px}
label[for=en]{border-radius:0 7px 7px 0}
#zh:checked~header label[for=zh],#en:checked~header label[for=en]{background:#d8ebe3;color:#104b42}
#zh:focus-visible~header label[for=zh],#en:focus-visible~header label[for=en],a:focus-visible{
 outline:3px solid #bf6b28;outline-offset:3px}
#zh:checked~main[lang=en],#en:checked~main[lang=zh-CN]{display:none}
a{color:#0b655a;text-underline-offset:.22em;font-weight:600}
a:hover{color:#943c16}
.intro{color:white;background:#113f38;border-radius:18px;padding:clamp(1.25rem,4.2vw,2.35rem)}
.meta{font-weight:600;color:#c7e9dc;font-size:.84rem;line-height:1.4}
.badge{display:inline-block;padding:.28rem .66rem;background:#d8ede2;color:#174e43;border-radius:5px}
.practice{color:#71370b;background:#ffe2bf}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(1.75rem,4vw,2.6rem);line-height:1.2;letter-spacing:-.025em;margin:.45em 0 .35em}
h2{font-size:1.28rem;line-height:1.4;letter-spacing:-.02em}
h3{font-size:1rem;line-height:1.45}
.intro p{max-width:47rem;color:#edf8f3}
.intro a{color:white}
.links{margin-top:1.2rem;gap:1.1rem;font-size:.94rem}
.links a:first-child{background:white;color:#0d5048;text-decoration:none;padding:.55rem 1rem;border-radius:7px}
.links a:hover{text-decoration:underline}
.layout{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(0,1fr);gap:clamp(1rem,4vw,2.2rem);margin-top:1.55rem}
article{padding:.5rem 0 0}
ol{counter-reset:steps;list-style:none;margin:0;padding:0}
li{border-top:1px solid #cfddd7;position:relative;margin-top:1.05rem;padding:1rem 0 0 2.65rem}
li:before{counter-increment:steps;content:counter(steps);position:absolute;left:0;top:.95rem;
 width:1.95rem;height:1.95rem;display:grid;place-items:center;color:#125347;background:#dceee6;
 border-radius:50%;font-weight:700;font-variant-numeric:tabular-nums}
li p,aside p{color:#405553;font-size:.93rem;margin:.35rem 0 .55rem}
aside{align-self:start;padding:1.3rem;background:white;border:1px solid #d0ded7;border-radius:12px}
aside a{display:block;padding:.7rem 0;border-top:1px solid #dce5e0;font-size:.9rem}
aside a:last-child{padding-bottom:0}
aside .id{font:bold .93em/1.7 Consolas,monospace;color:#234c45;letter-spacing:.02em}
pre{padding:.9rem 1rem;border-radius:6px;background:#e4eeea;margin:.7rem 0 0;
 white-space:pre-wrap;font: .86rem/1.65 Consolas,monospace;word-break:break-word}
code{font:.95em Consolas,monospace;color:#0a5045}
footer{color:#415c57;font-size:.85rem;margin-top:1.8rem;border-top:1px solid #ccddd5;padding-top:1rem}
@media(max-width:740px){.layout{display:block}aside{margin-top:1.3rem}header{min-height:68px}
 label{font-size:.8rem;min-width:45px;padding:.33em .65em}.brand{font-size:1rem;gap:.3rem}
 .links{gap:.8rem}.links a{font-size:.88rem}li pre{margin-left:-2.65rem}}
@media print{body{background:white;color:black}label{display:none}.intro,.intro p,.intro a,.meta{background:white;color:black}
 .intro{padding:0}.layout{display:block}aside{margin-top:2rem}li,pre{break-inside:avoid}}
"""


def _language(folder, organizer, info, zh):
    def t(cn, en):
        return cn if zh else en

    ext = t(".zh-CN.html", ".html")
    author = "docs/coordinator" + ext
    teams = "docs/teams" + ext
    guide = author if organizer else teams
    quick = "docs/quickstart" + ext
    practice = info["mode"] == "practice"
    install = f"python -m pip install --no-index --no-deps --find-links . pactloopbench=={__version__}"
    install += "\npython -m pactloop.cli identity --check identity.json"
    badge = t("仅供练习", "Practice only") if practice else t("正式研究", "Field study")
    note = (
        t(
            "练习答卷和回执不会计入正式研究。",
            "Rehearsal responses stay out of field results.",
        )
        if practice
        else t(
            "请先确认研究用途、联系渠道、撤回期限和数据清理安排。",
            "Confirm the purpose, contact, withdrawal deadline and data retention before taking part.",
        )
    )
    if organizer:
        title = t("组织者手册", "Study organizer")
        intro = t(
            "整套资料仅由组织者保管。每位作者或读者只接收自己的表单，每个团队只接收一份独立压缩包。",
            "Keep this archive private. Give each writer or reader their own form and each team a single assigned ZIP.",
        )
        steps = [
            (
                t("安装并核对登记", "Check the registration"),
                t(
                    "用 Python 3.10 或更新版本，在解压后的目录中运行。登记文件和原始压缩包请另存一份。",
                    "Use Python 3.10+ in the extracted folder. Retain the original archive and a separate copy of the registration.",
                ),
                install
                + "\npython -m pactloop.cli fieldwork . --expect-registration "
                + info["sha256"],
            ),
            (
                t("分别发放写作和盲读表单", "Issue the writing and reading forms"),
                t(
                    "中英文各 4 位作者，每人写 24 句。回收并检查后再生成读者表单。每种语言另请 3 位读者，每人判断 96 句。",
                    "Each language uses four writers with 24 notes each. Screen their writing before creating reader forms for three other people per language, each rating 96 notes.",
                ),
                "python -m pactloop.cli panel status study-zh\npython -m pactloop.cli panel status study-en",
            ),
            (
                t("核对答卷与团队回执", "Verify the returns"),
                t(
                    "两份报告各留在对应研究目录，团队回执放在 trial/returns。数量达标后，仍需人工核实同意与独立性。",
                    "Keep each report in its study folder and put receipts in trial/returns. Review consent and independence separately.",
                ),
                "python -m pactloop.cli fieldwork . --require-counts",
            ),
        ]
        side_title = t("团队接入包", "Team packets")
        side_note = t(
            "每组只发下列一份副本。请把原件留在 packets 目录，保留所有编号。",
            "Send one copy per team. Keep all originals under packets for verification.",
        )
        items = "".join(
            f'<a download href="packets/{escape(p.name)}">{t("团队", "Team")} {n:02}　<span class="id">{p.stem.split("-")[-1]}</span></a>'
            for n, p in enumerate(sorted((folder / "packets").glob("*.zip")), 1)
        )
        items += f'<a href="{teams}">{t("查看团队说明", "Team instructions")} →</a>'
    else:
        title = t("独立团队接入", "Independent agent trial")
        intro = t(
            "先安装，再计时。用相同的示例核对评分，随后接入自己的代理。回执只在本机生成。",
            "Install before timing. Replay the shared example, then connect your own agent. The receipt is generated on this computer.",
        )
        start = "python -m pactloop.cli acceptance start ."
        confirm = "" if practice else " --confirm"
        steps = [
            (
                t("离线安装", "Install offline"),
                t(
                    "解压后使用新的 Python 3.10 或更新版本环境。若无法启动，请私下告诉组织者团队编号及阻碍类别。",
                    "Extract the ZIP and use a fresh Python 3.10+ environment. If setup fails, privately report your team code and the category to the organizer.",
                ),
                install,
            ),
            (
                t("开始计时并接入", "Start the clock and connect"),
                t(
                    "在接入前执行一次。按输出的 next 命令运行，保留分配的种子和 started.json。",
                    "Run once before adaptation. Follow the next command in the output. Keep the assigned seed and started.json.",
                ),
                start,
            ),
            (
                t("生成一份回执", "Create a single receipt"),
                t(
                    "成功时用实际结果文件名。若受阻，请看指南中的替代命令。自愿参加并同意交回编号回执后再确认。",
                    "On success use your actual filename. For a blocker see the alternate command in the guide. Confirm only if you agree to submit the receipt.",
                ),
                "python -m pactloop.cli acceptance finish . --record mine.json" + confirm,
            ),
        ]
        side_title = t("私下交回", "Private return")
        side_note = t(
            "只交回以下文件。原始运行记录、配置和日志留在本机。",
            "Return only this file. Keep raw runs, configuration and logs local.",
        )
        items = f'<p class="id">{escape(info["code"])}.json</p>'
        items += f'<a href="{quick}">{t("接入与修复示例", "Worked agent example")} →</a>'
        items += '<a href="docs/wire.html">Process / HTTP →</a>'
        if practice:
            items += f'<a href="START.txt">{t("练习回调代码", "Practice callback")} →</a>'
    process = "".join(
        f"<li><h3>{heading}</h3><p>{task}</p><pre>{escape(cmd)}</pre></li>"
        for heading, task, cmd in steps
    )
    return f"""<main lang="{t("zh-CN", "en")}"><section class="intro">
<div class="meta"><span class="badge {"practice" if practice else ""}">{badge}</span>
<span>{t("离线参与包", "Offline study kit")} · v{__version__}</span></div>
<h1>{title}</h1><p>{intro}</p><p>{note}</p>
<div class="links"><a href="{guide}">{t("阅读完整指南", "Read the guide")} →</a>
<a href="START.txt">{t("纯文本说明", "Text instructions")}</a></div></section>
<div class="layout"><article><h2>{t("操作顺序", "Steps")}</h2><ol>{process}</ol></article>
<aside><h2>{side_title}</h2><p>{side_note}</p>{items}</aside></div>
<footer>{t("本页提供操作说明。实际进度以命令输出为准。", "This page contains instructions. Check progress using the commands above.")}</footer></main>"""


def start_page(folder, organizer):
    info = bench.read(folder / ("registration.json" if organizer else "assignment.json"))
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<meta name="referrer" content="no-referrer">
<title>PactLoopBench · {__version__}</title><style>{STYLE}</style><body>
<input id="zh" name="language" type="radio" checked><input id="en" name="language" type="radio">
<header><div class="brand"><svg viewBox="0 0 38 34" fill="none" aria-hidden="true">
<path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/>
<path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/>
</svg>PactLoopBench</div><label for="zh">中文</label><label for="en" lang="en">English</label></header>
{_language(folder, organizer, info, True)}{_language(folder, organizer, info, False)}</body></html>
"""
