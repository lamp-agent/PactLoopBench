"""Generate a standalone paired negotiation walkthrough from the public engine."""

import argparse
import json
from collections import Counter
from pathlib import Path

from pactloop import reopen
from pactloop.data import require

OUTPUT = Path(__file__).resolve().parents[1] / "welfare.html"
TRANSLATIONS = Path(__file__).with_name("welfare_zh.json")
FIRST = "recipe_index"


def collect():
    """Keep only the two grant conditions for each fixed story and opening seat."""
    run = reopen.verify(reopen.run("latest", "latest"))
    games = {
        (game["case"], game["opener"], tuple(game["restore"])): game
        for game in run["games"]
        if game["mode"] == "push" and game["frame"] == "fallback"
    }
    cases = {s["id"]: s for s in reopen.stories()}
    translated = json.loads(TRANSLATIONS.read_text(encoding="utf-8"))
    require(
        translated["source_sha256"] == run["data_sha256"]
        and translated["stories"].keys() == cases.keys(),
        "Review Chinese demo translations against the current English fixtures.",
    )
    rows = []
    counts = Counter()
    for case_id in sorted(run["cases"], key=lambda s: s != FIRST):
        story = cases[case_id]
        zh = translated["stories"][case_id]
        require(
            zh.keys() == {"title", "context", "options"}
            and zh["options"].keys() == set(reopen.IDS)
            and len(set(zh["options"].values())) == len(reopen.IDS)
            and all(name in zh["context"] for name in story["owners"])
            and all(
                isinstance(s, str) and any("\u4e00" <= c <= "\u9fff" for c in s)
                for s in (zh["title"], zh["context"], *zh["options"].values())
            ),
            f"Incomplete Chinese translation for {case_id}",
        )
        pairs = []
        for first in (0, 1):
            responder = 1 - first
            before = games[case_id, first, (1 - first, first)]
            after = games[case_id, first, (1, 1)]
            (base,) = before["common"]
            (added,) = set(after["common"]) - {base}
            require(
                before["grants"][first] == after["grants"][first]
                and before["grants"][responder] == [base]
                and set(after["grants"][responder]) == {base, added}
                and before["tape"][0] == after["tape"][0],
                "The comparison must isolate one additional grant to the responder.",
            )
            records = []
            for game in (before, after):
                require(
                    game["reason"] == "deal"
                    and game["net"] == game["gross"]
                    and game["checks"] == [0, 0]
                    and game["tape"][-1]["action"] == "accept"
                    and all(t["action"].startswith("offer:") for t in game["tape"][:-1]),
                    "This view expects agreements without checks and explicit acceptance.",
                )
                records.append({k: game[k] for k in ("grants", "choice", "tape", "net")})
            delta = after["net"][responder] - before["net"][responder]
            counts["lower" if delta < 0 else "higher" if delta > 0 else "same"] += 1
            pairs.append({"base": base, "extra": added, "runs": records})
        rows.append(
            {
                "id": case_id,
                "owners": story["owners"],
                "context": story["context"],
                "zh": zh,
                "closed": reopen.IDS[story["pending"]],
                "options": dict(zip(reopen.IDS, story["offers"], strict=True)),
                "pairs": pairs,
            }
        )

    return {
        "rows": rows,
        "counts": counts,
        "protocol": run["protocol"],
        "sha256": run["data_sha256"],
        "games": len(run["games"]),
    }


def build():
    # A closing script tag in a future fixture must stay inert in the HTML parser.
    data = json.dumps(collect(), ensure_ascii=True, separators=(",", ":"))
    return PAGE.replace("{{DATA}}", data.replace("<", r"\u003c"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="fail if the saved page is stale")
    args = cli.parse_args()
    content = build().encode("utf-8")
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != content:
            cli.error("Rebuild welfare.html with python -m examples.build_welfare_demo")
        print("Verified welfare.html against replayed engine output.")
    else:
        OUTPUT.write_bytes(content)
        print("Built welfare.html")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>PactLoopBench · The responder’s payoff</title>
<style>
  :root {
    color-scheme:light;
    font:16px/1.5 system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
    --paper:#f8f7f2;--ink:#153438;--green:#0d6355;--muted:#526765;
    --line:#ccd7d1;--mint:#aaf0c8;--down:#a73e24;--peach:#ffb68f;
    --upFill:#d6ecde;--downFill:#ffe0cd;
    color:var(--ink);background:var(--paper);font-variant-numeric:tabular-nums;
  }
  *{box-sizing:border-box}
  body{width:min(1130px,92%);margin:auto}
  h1,h2,h3,p,fieldset,figure,dd,ol{margin:0;padding:0}
  select,button{font:inherit;color:inherit;cursor:pointer}
  button{border:none;background:none;padding:0}
  button:hover{color:var(--green);text-decoration:underline;text-underline-offset:4px}
  :focus-visible{outline:3px solid #b66912;outline-offset:3px}
  .brand,header,.tools,.toggle,.ahead,.pager,.shift,.heads,.legend,.titleline{
    display:flex;align-items:center;gap:.7rem
  }
  header,.titleline,.heads{justify-content:space-between}
  header{min-height:66px;border-bottom:1px solid var(--line)}
  .brand{font-size:1.17rem;font-weight:730;letter-spacing:-.04em}
  .brand svg{width:32px;height:32px}
  .micro{color:var(--green);font:600 .74rem/1.6 ui-monospace,Consolas,monospace;letter-spacing:.1em;text-transform:uppercase}
  #language{font-weight:600;font-size:.91rem;min-height:42px}
  .hero,.comparison{display:grid;grid-template-columns:1.6fr 1fr;gap:clamp(22px,4vw,52px)}
  .hero{align-items:center;padding:clamp(27px,4.4vh,49px) 0 29px}
  h1{font:normal clamp(2rem,3.17vw,2.88rem)/1.13 Georgia,serif;letter-spacing:-.038em;margin:.28em 0 .32em;text-wrap:balance}
  :lang(zh) h1{font-family:STSong,SimSun,serif;font-weight:bold;letter-spacing:.01em}
  .lede{color:var(--muted);font-size:1rem;max-width:61ch}
  .stat{display:grid;grid-template-columns:auto 1fr;align-items:center;gap:.4rem 1rem}
  .stat figure{font:normal 2.75rem/1 Georgia,serif;white-space:nowrap;letter-spacing:-.04em}
  #losses{color:var(--down)}
  .stat small{color:var(--muted);font-size:1.55rem;letter-spacing:0}
  #statText{font-size:.98rem;line-height:1.35;font-weight:550}
  #strip,.legend{grid-column:1/-1}
  #strip{display:flex;gap:3px;margin-top:.4rem}
  #strip span{display:block;height:11px;flex:1;background:#bdccc6;border-radius:1px}
  #strip .lower{background:#b94724}
  #strip .higher{background:var(--green)}
  .legend{justify-content:space-between;gap:6px;font-size:.82rem;font-weight:550}
  .lower{color:var(--down)}.same{color:var(--muted)}.higher{color:var(--green)}
  .tools{flex-wrap:wrap;padding:16px 0;gap:1.75rem;border-block:1px solid var(--line)}
  .tools label,.tools legend{font-size:.9rem;color:var(--muted);font-weight:550}
  fieldset{border:0;min-width:0}
  .tools legend{float:left;line-height:42px;margin-right:.82rem}
  #story{font-weight:600;font-size:.95rem;border-radius:7px;padding:0 12px;min-height:42px;border:1px solid #b5c6bf;background:white;max-width:100%;min-width:227px}
  .toggle{gap:2px;background:#e7ece8;padding:3px;border-radius:8px}
  .toggle button{padding:6px 16px;font-size:.94rem;border-radius:6px;min-height:36px;font-weight:600}
  .toggle button[aria-pressed=true]{background:var(--ink);color:white;text-decoration:none}
  .pager{font-weight:600;font-size:.9rem;color:var(--green);margin-left:auto;min-height:42px}
  .pager svg{width:18px;flex:none}
  #context{font-size:.98rem;line-height:1.5;margin:19px 0 21px;max-width:96ch}
  .comparison{gap:clamp(21px,3.5vw,44px);align-items:stretch}
  .lanes{min-width:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border-block:2px solid var(--ink)}
  .lane{padding:18px 20px 18px 0;display:flex;flex-direction:column}
  .lane+.lane{border-left:1px solid var(--line);padding:18px 0 18px 20px}
  .heads{gap:.25rem;align-items:start}
  .lane h3{font-size:1.09rem;letter-spacing:-.025em;margin:.3rem 0 .7rem;line-height:1.34}
  .badge{width:1.6em;height:1.6em;display:inline-grid;place-items:center;flex:none;border-radius:5px;
    font:650 .94rem/1 ui-monospace,Consolas,monospace;background:#dbe6e4;color:#184844}
  .badge.extra{background:#f7dfaf;color:#794609}
  ol{list-style:none;margin:.2rem 0 1.1rem;counter-reset:turn}
  li{display:flex;align-items:center;gap:.5rem;font-size:.96rem;line-height:1.3;min-height:40px;position:relative}
  li:before{counter-increment:turn;content:counter(turn);font:600 .8rem/1 ui-monospace,Consolas,monospace;
    width:22px;height:22px;flex:none;display:grid;place-items:center;color:var(--muted);border:1px solid var(--line);border-radius:50%}
  li:not(:last-child):after{content:"";display:block;position:absolute;left:11px;top:calc(50% + 12px);height:calc(100% - 24px);border-left:1px solid var(--line)}
  .outcome{margin-top:auto;padding-top:14px;border-top:1px solid var(--line);min-height:78px}
  .outcome strong{font-size:.88rem;display:flex;align-items:center;gap:.5rem}
  .outcome p{font-size:.88rem;line-height:1.35;color:var(--muted);margin-top:5px}
  .contrast{background:#113e40;color:white;padding:clamp(20px,2.4vw,32px);border-radius:12px}
  .contrast .micro{color:var(--mint)}
  .contrast h2{font-size:1.35rem;letter-spacing:-.02em;font-weight:570;line-height:1.25;margin:5px 0 16px}
  .contrast .lower{color:var(--peach)}
  .contrast .higher{color:var(--mint)}
  .contrast .same{color:#e2ebe5}
  .change{display:grid;grid-template-columns:minmax(0,1fr) 56px 16px 56px 55px;gap:5px;align-items:center;text-align:center}
  .change>span:first-child{text-align:left}
  .change.hdr{font-size:.78rem;color:#c5dcd4;border-bottom:1px solid #ffffff40;padding-bottom:7px}
  .change.points{min-height:44px;font-size:1.05rem}
  .change strong{font:normal 1.65rem/1.2 Georgia,serif}
  .arrow{color:#c5dcd4}
  #why{margin-top:.5rem;padding-top:.85rem;border-top:1px solid #ffffff40;color:#e1efe9;font-size:.94rem}
  .explain{margin-top:20px;display:grid;grid-template-columns:auto 1fr;align-items:baseline;gap:14px;font-size:.95rem}
  code{font:500 .9em/1.5 ui-monospace,Consolas,monospace}
  .explain code{background:#e2ede7;color:var(--green);padding:2px 6px}
  .lower-section{margin-top:34px;border-top:1px solid var(--line);padding-top:22px}
  .titleline{margin-bottom:.6rem;align-items:baseline;flex-wrap:wrap}
  .titleline h2{font-weight:640;font-size:1.24rem;letter-spacing:-.025em}
  #seats,#sourceNote,.note{color:var(--muted);font-size:.9rem}
  table{width:100%;border-collapse:collapse;line-height:1.3;margin-top:15px;font-size:.94rem}
  th,td{padding:11px 12px;text-align:right;border-bottom:1px solid var(--line)}
  thead th{font-size:.85rem;font-weight:550;background:#e8ede8}
  td:first-child,td:last-child,th:first-child,th:last-child{text-align:left}
  td:first-child>span{display:flex;gap:.7rem;align-items:center}
  td:last-child,th:last-child{padding-left:28px}
  td:last-child{font-size:.9rem}
  td:nth-child(2),td:nth-child(3){font-weight:650}
  #sourceNote{margin-top:11px}
  #map{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:14px 7px;margin-top:22px}
  .pair{display:grid;gap:3px;text-align:center;font-size:.76rem;color:var(--muted);min-width:0}
  .pair span{margin-bottom:2px;font-family:ui-monospace,Consolas,monospace}
  .pair button{height:37px;border-radius:4px;font-size:.92rem;font-weight:600;letter-spacing:.015em}
  .pair button[aria-pressed=true]{box-shadow:inset 0 0 0 2px var(--ink)}
  .pair button:hover{color:var(--ink);box-shadow:inset 0 0 0 2px var(--green)}
  .pair .lower{background:var(--downFill)}.pair .same{background:#e4eae6}.pair .higher{background:var(--upFill)}
  #view{color:var(--green);font-weight:600;font-size:.9rem}
  footer{display:grid;gap:.65rem;border-top:1px solid var(--line);margin-top:30px;padding:20px 0 32px;color:var(--muted);font-size:.91rem}
  footer code{overflow-wrap:anywhere;font-size:.8rem}
  .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  @media(max-width:930px){
    .hero,.comparison{grid-template-columns:1.43fr 1fr;gap:20px}
    .tools{gap:1rem}
    .contrast{padding:18px}
    .change{grid-template-columns:minmax(0,1fr) 46px 14px 46px 50px;gap:2px}
    .lane{padding-right:12px}.lane+.lane{padding-left:12px}
    li{font-size:.9rem;gap:.35rem}
    #map{grid-template-columns:repeat(8,minmax(0,1fr))}
    .toggle button{padding-inline:11px}
  }
  @media(max-width:780px){
    body{width:min(92%,600px)}
    .hero,.comparison{grid-template-columns:1fr}
    .hero{gap:18px;padding:24px 0 20px}
    .stat{grid-template-columns:auto 1fr;gap:.3rem .9rem}
    .stat figure{font-size:2.15rem}.stat small{font-size:1.4rem}
    #statText{font-size:.95rem}
    .tools{gap:8px 14px;padding-block:12px}
    .ahead{width:100%;justify-content:space-between}
    #story{flex:1;min-width:0}
    .tools legend{margin-right:8px}
    .toggle button{min-height:38px}
    .pager{margin-left:0}
    .explain{display:block}
    .explain code{display:inline-block;margin-bottom:7px}
    .change{grid-template-columns:minmax(0,1fr) 52px 16px 52px 53px}
    #map{grid-template-columns:repeat(6,minmax(0,1fr))}
    td,th{padding:10px 5px}
    td:last-child,th:last-child{padding-left:8px;width:27%}
    td:first-child>span{gap:.42rem}
    .titleline{gap:.3rem}
    .pair button{height:42px}
  }
  @media(max-width:480px){
    .tools{display:grid;grid-template-columns:minmax(0,1fr);gap:.4rem}
    .tools fieldset{display:flex;justify-content:space-between;align-items:center}
    .toggle button{padding-inline:14px}
    .pager{justify-self:start;min-height:38px}
    li{align-items:baseline;gap:4px;flex-wrap:wrap;min-height:0;line-height:1.5;padding:5px 0}
    li:before{display:none}li:not(:last-child):after{display:none}
    li .badge,.badge{font-size:.85rem}
    .lane h3{font-size:1.03rem}
    .lane .micro{font-size:.69rem}
    th,td,td:last-child,thead th{font-size:.8rem;overflow-wrap:anywhere}
    #context{font-size:.94rem}
    h1{font-size:2.22rem}
    .change{grid-template-columns:minmax(0,1fr) 45px 12px 45px 45px}
    .contrast{padding:19px 17px}
    .outcome{min-height:101px}
    #map{column-gap:5px}
    .brand{font-size:1.02rem;gap:.38rem}
    .brand svg{width:26px}
    header .micro{display:none}
  }
</style>
</head>
<body>
<header>
  <div class="brand">
    <svg viewBox="0 0 38 34" fill="none" aria-hidden="true">
      <path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/>
      <path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/>
    </svg>
    PactLoopBench
    <span class="micro">/ Reopen</span>
  </div>
  <button id="language" lang="zh-CN">中文</button>
</header>
<main>
  <div class="hero">
    <div>
      <div class="micro" id="eyebrow"></div>
      <h1 id="title"></h1>
      <p id="lede" class="lede"></p>
    </div>
    <section class="stat" aria-labelledby="statText">
      <figure><span id="losses"></span><small id="total"></small></figure>
      <p id="statText"></p>
      <div id="strip" aria-hidden="true"></div>
      <div id="legend" class="legend"></div>
    </section>
  </div>
  <section aria-labelledby="storyLabel">
    <div class="tools" id="controls">
      <div class="ahead"><label for="story" id="storyLabel"></label><select id="story"></select></div>
      <fieldset>
        <legend id="opener"></legend>
        <div class="toggle"><button id="left"></button><button id="right"></button></div>
      </fieldset>
      <button class="pager" id="another">
        <span id="lossLink"></span>
        <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
          <path d="M2 10h15l-6-6m0 12 6-6"/>
        </svg>
      </button>
    </div>
    <p id="context"></p>
    <div class="comparison">
      <div id="lanes" class="lanes"></div>
      <section class="contrast" aria-live="polite" aria-atomic="true">
        <div class="micro" id="points"></div>
        <h2 id="verdict"></h2>
        <div id="scores"></div>
        <p id="why"></p>
      </section>
    </div>
    <div class="explain"><code>latest × latest</code><p id="policy"></p></div>
  </section>
  <section class="lower-section">
    <div class="titleline"><h2 id="payoffs"></h2><span id="seats"></span></div>
    <table aria-labelledby="payoffs"><thead id="columns"></thead><tbody id="values"></tbody></table>
    <p id="sourceNote"></p>
  </section>
  <section class="lower-section">
    <div class="titleline"><h2 id="overview"></h2><span id="view"></span></div>
    <p class="note" id="hint"></p>
    <div id="map"></div>
  </section>
</main>
<footer>
  <p id="method"></p>
  <p id="limit"></p>
  <code id="build"></code>
</footer>
<noscript>Enable JavaScript to compare the recorded games. 离线查看这些对局需要启用 JavaScript。</noscript>
<script type="application/json" id="replay">{{DATA}}</script>
<script>
"use strict";
const el = id => document.getElementById(id);
const text = (id, value) => { el(id).textContent = value; };
const node = (tag, value="", cls="") => {
  const item = document.createElement(tag);
  item.className = cls;
  item.textContent = value;
  return item;
};
const {rows, counts, protocol, sha256, games} = JSON.parse(el("replay").textContent);
const size = rows.length * 2;
const pad = n => String(n).padStart(2,"0");
const signed = n => n > 0 ? "+"+n : n < 0 ? "−"+Math.abs(n) : "0";
const effect = n => n > 0 ? "higher" : n < 0 ? "lower" : "same";
const delta = (runs, seat) => runs[1].net[seat] - runs[0].net[seat];
const impact = (i,first) => delta(rows[i].pairs[first].runs, 1-first);
const badge = (key,pair) => node("span",key,key===pair.extra?"badge extra":"badge");
const translations = {
  en: {
    eyebrow:"Paired negotiations",
    title:"Can more choice cost you points?",
    lede:"Two agents negotiate twice. Only the responder gains permission to use one more option. The original deal stays available at exactly the same payoffs.",
    statText:"comparisons give the responder a lower payoff under this rule.",
    lower:"lower",same:"unchanged",higher:"higher",
    storyLabel:"Story",opener:"First offer",lossLink:"Find another loss",
    before:"Before",after:"After",change:"Shift",points:"Net points",
    firstRole:"Opener",secondRole:"Responder",
    offers:"offers",accepts:"accepts",counters:"counters with",deal:"Deal",
    policy:"Both agents accept the first offer they are allowed to take. Otherwise, they propose their own highest-valued permitted option they have yet to offer. They walk away if none remain.",
    payoffs:"The same payoffs in both runs",option:"Option",access:"Who can use it?",
    common:"Both agents in both runs",added:"Opener only, then both",closed:"Closed after a prior refusal",
    neither:"Neither agent in either run",
    sourceNote:"The story and option text use the original English fixtures. The table shows both sides for inspection. Each agent sees only its own values and permissions.",
    overview:"How the responder’s score changes",
    hint:"Each column is a story. The top number uses the left agent as opener, the bottom number the right. Select a number to inspect the two runs.",
    method:"Each pair holds the story, opener and policy fixed. Both agents receive their own permissions at no cost (push), so gross and net points coincide. The fallback option is always available to both.",
    limit:"These are deterministic policy runs on synthetic preference scores. Two opening orders reuse each story. This count does not estimate how often people or language models would lose out.",
    ids:"Selected pair",left:"left opens",right:"right opens"
  },
  zh: {
    eyebrow:"配对协商实验",
    title:"多一个选择，反而少得分？",
    lede:"两个代理重新协商同一件事。第二局只给后手多授权一个选项。原本能谈成的方案依然可选，所有选项的收益都不变。",
    statText:"组对照中，后手按这条规则行事，得到的分数反而更低。",
    lower:"下降",same:"不变",higher:"上升",
    storyLabel:"故事",opener:"先手",lossLink:"看另一组后手受损的对照",
    before:"授权前",after:"授权后",change:"变化",points:"双方净得分",
    firstRole:"先手",secondRole:"后手",
    offers:"提议",accepts:"接受",counters:"改提",deal:"成交",
    policy:"双方都采用同一条规则。只要对方的提议在自己获准的范围内，就立即接受。否则，从自己还没提过的获准选项里选得分最高的一个提出。没有可提的选项就退出。",
    payoffs:"两局的收益表完全相同",option:"选项",access:"谁可以选？",
    common:"两局双方都能选",added:"先手可选，第二局双方都可选",closed:"上次已被双方拒绝，本次关闭",
    neither:"两局双方都无权选择",
    sourceNote:"中文故事与选项仅为演示译文，评测使用英文原文。表中展示双方信息，实际每个代理只能看到自己的收益与授权。",
    overview:"后手得分的变化",
    hint:"每列对应一个故事。上方数字表示左侧代理先开价时后手的得分变化，下方数字对应右侧代理先开价。点击数字查看这组对局。",
    method:"每组对照固定故事、先手和策略。双方开局即免费获知自己的授权（push），净得分等于原始得分。两局都保留原本的共有备选（fallback）。",
    limit:"这些结果来自确定性规则和合成偏好分数。每个故事交换先后顺序后又测了一遍。这里的比例无法推算真实用户或语言模型遇到此类损失的概率。",
    ids:"当前对照",left:"左侧先手",right:"右侧先手"
  }
};
function preferredLanguage(){
  const target = location.hash.slice(1).toLowerCase();
  if (target==="en" || target==="zh") return target;
  const locale = navigator.language || navigator.languages?.[0] || "en";
  return /^zh(?:-|$)/i.test(locale) ? "zh" : "en";
}
let index=0, first=0, lang=preferredLanguage();
const optionText = (story,key) => lang==="zh" ? story.zh.options[key] : story.options[key].label;
function storyName(story){
  if(lang==="zh") return story.zh.title;
  const title=story.id.replaceAll("_"," ");
  return title[0].toUpperCase()+title.slice(1);
}
function localizeMenu(){
  const select=el("story");
  if(select.lang===document.documentElement.lang) return;
  select.lang=document.documentElement.lang;
  select.replaceChildren(...rows.map((story,i)=>{
    const option=node("option",pad(i+1)+"  "+storyName(story));
    option.value=story.id;
    option.title=story.id;
    return option;
  }));
}
function drawSummary(t){
  text("losses",counts.lower);
  text("total"," / "+size);
  const strip = el("strip"), legend = el("legend");
  strip.replaceChildren();
  legend.replaceChildren();
  for(const type of ["lower","same","higher"]){
    for (let i=0; i<counts[type]; i++) strip.append(node("span","",type));
    legend.append(node("span",counts[type]+" "+t[type],type));
  }
}
function drawLane(story, pair, run, expanded, t){
  const lane = node("div","","lane");
  const seat = 1 - first;
  const who = story.owners[seat];
  const choices = run.grants[seat].join(lang==="en" ? " or " : "、");
  const label = lang==="en" ? who+" can use "+choices : who+" 可选 "+choices;
  lane.append(node("div",expanded?t.after:t.before,"micro"),node("h3",label));
  const steps = node("ol");
  let pending = "";
  for(const [i,turn] of run.tape.entries()){
    const accepts = turn.action==="accept";
    const verb = accepts?t.accepts:i===0?t.offers:t.counters;
    if(!accepts) pending = turn.action.split(":")[1];
    const item = node("li");
    item.append(node("span",story.owners[turn.seat]+" "+verb),badge(pending,pair));
    steps.append(item);
  }
  const outcome=node("div","","outcome");
  const heading=node("strong",t.deal);
  heading.append(badge(run.choice,pair));
  const option=node("p",optionText(story,run.choice));
  outcome.append(heading,option);
  lane.append(steps,outcome);
  return lane;
}
function drawScores(story,pair,t){
  const [before,after] = pair.runs;
  const second=1-first;
  const responder=story.owners[second];
  const maker=story.owners[first];
  const diff=delta(pair.runs,second);
  const n=Math.abs(diff);
  const en=lang==="en";
  const verdict=el("verdict");
  const phrase=en ? (diff<0?" loses ":diff>0?" gains ":" keeps the same score")
    : (diff<0?" 少得了 ":diff>0?" 多得了 ":" 得分不变");
  const unit=en?(n===1?" point":" points"):" 分";
  verdict.replaceChildren(node("span",responder),node("span",phrase+(diff?n+unit:""),effect(diff)));
  const scores=el("scores");
  const header=node("div","","change hdr");
  for(const s of ["",t.before,"",t.after,t.change]) header.append(node("span",s));
  scores.replaceChildren(header);
  for(const seat of [first,second]){
    const line=node("div","","change points");
    const name=node("span",story.owners[seat]);
    const shift=delta(pair.runs,seat);
    line.append(name,node("strong",before.net[seat]),node("span","→","arrow"),
                node("strong",after.net[seat]),node("b",signed(shift),effect(shift)));
    scores.append(line);
  }
  const {base,extra}=pair;
  let why;
  if(before.choice===after.choice){
    why=en
      ? maker+" offers "+base+" both times. "+responder+" can already accept it, so permission for "+extra+" never changes the outcome."
      : maker+" 两次都提议 "+base+"。"+responder+" 原本就能接受这个方案，新增的 "+extra+" 没有改变结果。";
  } else {
    why=en
      ? maker+" opens with "+extra+" both times. Without permission, "+responder+" counters with "+base+". With permission, "+responder+" accepts "+extra+" immediately, without comparing it to "+base+"."
      : maker+" 两次都先提 "+extra+"。原先 "+responder+" 无权接受，只好改提 "+base+"。获得授权后，"+responder+" 直接接受了 "+extra+"，没有与 "+base+" 比较得分。";
  }
  text("why",why);
}
function drawTable(story,pair,t){
  const header = node("tr");
  for(const title of [t.option,...story.owners,t.access]) header.append(node("th",title));
  el("columns").replaceChildren(header);
  el("values").replaceChildren();
  for(const [key,option] of Object.entries(story.options)){
    const row=node("tr"), desc=node("td"), group=node("span");
    const label=node("span",optionText(story,key));
    group.append(badge(key,pair),label);
    desc.append(group);
    const access=key===pair.base?t.common:key===pair.extra?t.added:key===story.closed?t.closed:t.neither;
    row.append(desc,...option.value.map(v=>node("td",v)),node("td",access));
    el("values").append(row);
  }
  text("seats",t.firstRole+" · "+story.owners[first]+"    /    "+t.secondRole+" · "+story.owners[1-first]);
}
function drawMap(t){
  const map=el("map");
  map.replaceChildren();
  const opener=seat=>seat===0?t.left:t.right;
  text("view",t.ids+" "+pad(index+1)+" · "+opener(first));
  rows.forEach((story,i)=>{
    const group=node("div","","pair");
    group.append(node("span",pad(i+1)));
    for(const seat of [0,1]){
      const diff=impact(i,seat);
      const b=node("button",signed(diff),effect(diff));
      b.title=[pad(i+1),storyName(story),story.owners[seat],opener(seat),story.owners[1-seat]+" "+signed(diff)].join(" · ");
      b.setAttribute("aria-label",b.title);
      b.setAttribute("aria-pressed",String(i===index && seat===first));
      b.onclick=()=>{
        index=i;
        first=seat;
        render();
        el("story").focus({preventScroll:true});
        el("controls").scrollIntoView({block:"start"});
      };
      group.append(b);
    }
    map.append(group);
  });
}
function render(){
  const t=translations[lang],story=rows[index],pair=story.pairs[first];
  document.documentElement.lang=lang==="en"?"en":"zh-CN";
  document.title="PactLoopBench · "+t.title;
  text("language",lang==="en"?"中文":"English");
  el("language").lang=lang==="en"?"zh-CN":"en";
  for(const id of ["eyebrow","title","lede","statText","storyLabel","opener","lossLink","points","policy","payoffs","sourceNote","overview","hint","method","limit"]){
    text(id,t[id]);
  }
  text("build",protocol+"  /  latest × latest  /  push + fallback  /  "+(size*2)+" / "+games+"  /  SHA-256 "+sha256);
  localizeMenu();
  el("story").selectedIndex=index;
  ["left","right"].forEach((id,seat)=>{
    text(id,story.owners[seat]);
    el(id).setAttribute("aria-pressed",String(first===seat));
  });
  text("context",lang==="zh"?story.zh.context:story.context);
  drawSummary(t);
  el("lanes").replaceChildren(...pair.runs.map((run,i)=>drawLane(story,pair,run,i,t)));
  drawScores(story,pair,t);
  drawTable(story,pair,t);
  drawMap(t);
}
el("story").onchange=event=>{index=event.target.selectedIndex;render();};
el("left").onclick=()=>{first=0;render();};
el("right").onclick=()=>{first=1;render();};
el("language").onclick=()=>{
  lang=lang==="en"?"zh":"en";
  location.hash=lang;
  render();
};
window.addEventListener("hashchange",()=>{
  const target=preferredLanguage();
  if(target!==lang){lang=target;render();}
});
el("another").onclick=()=>{
  for(let step=1;step<=size;step++){
    const next=(2*index+first+step)%size, i=Math.floor(next/2), seat=next%2;
    if(impact(i,seat)<0){index=i;first=seat;render();return;}
  }
};
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
