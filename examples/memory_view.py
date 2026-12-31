"""Build the bilingual, standalone reader for the public storage comparison."""

import argparse
import json
from pathlib import Path

from pactloop import bench
from pactloop.data import require

ROOT = Path(__file__).resolve().parents[1] / "results/memory"
DEST = ROOT / "view.html"
KEYS = ("complete", "missed", "unauthorized")
ATTR = ("recovered", "peer_only", "update_only", "both", "gained", "lost")


def _layout(row):
    """Check each order before pooling. Opposite errors can cancel in a total."""
    require(
        all(type(row[k]) is int and row[k] >= 0 for k in (*ATTR, "unchanged", "paths")),
        "Expected nonnegative layout counts",
    )
    extra = row["peer_only"] + row["update_only"] + row["both"]
    require(
        row["paths"] == row["unchanged"] + row["recovered"] + extra == 384
        and row["gained"] <= row["recovered"]
        and row["lost"] <= extra,
        "Inconsistent layout counts",
    )
    return {k: row[k] for k in ATTR}


def cells(record):
    """Embed only aggregate counts. Each screen is one fixed reader/language/wording."""
    result = {}
    for model, data in record["models"].items():
        result[model] = {}
        for key, counts in data["sets"].items():
            before, after = counts["outcome"], counts["carry"]
            info = data["accounting"][key]
            require(
                set(info["layouts"]) == {"0", "1"}
                and type(info["opposite_valid"]) is int
                and 0 <= info["opposite_valid"] <= 72,
                "Expected two layouts for 72 questions",
            )
            layouts = [_layout(info["layouts"][order]) for order in ("0", "1")]
            total = {k: sum(entry[k] for entry in layouts) for k in ATTR}
            require(
                before["paths"] == after["paths"] == 768
                and before["due"] == after["due"] == 384
                and total["recovered"] == before["missed"] - after["missed"]
                and total["peer_only"] + total["update_only"] + total["both"]
                == after["unauthorized"] - before["unauthorized"]
                and total["gained"] - total["lost"]
                == after["complete"] - before["complete"],
                "Mismatched storage comparison",
            )
            result[model][key] = {
                "counts": {k: [before[k], after[k]] for k in KEYS},
                "total": total,
                "layouts": layouts,
                "flips": info["opposite_valid"],
            }
        require(
            set(result[model])
            == {
                f"{w}/{lang}"
                for w in ("original", "voice_a", "voice_b", "voice_c")
                for lang in ("en", "zh")
            },
            "Expected all eight comparisons",
        )
    require(set(result) == {"qwen27b", "qwen3b", "smol17"}, "Expected all checkpoints")
    return result


def render(data):
    packed = json.dumps(cells(data), sort_keys=True, separators=(",", ":"), allow_nan=False)
    return HTML.replace("__COUNTS__", packed.replace("<", r"\u003c"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    options = p.add_mutually_exclusive_group(required=True)
    options.add_argument("--out", type=Path)
    options.add_argument("--check", action="store_true")
    args = p.parse_args()
    html = render(bench.read(ROOT / "results.json"))
    if args.check:
        require(DEST.read_bytes() == html.encode(), "Changed storage viewer")
    else:
        bench.write(args.out, html)
    print("24 storage comparisons")


HTML = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>PactLoopBench · Memory</title>
<style>
*{box-sizing:border-box}
:root{--ink:#132e37;--muted:#50656a;--rule:#cfdbd8;--bg:#f6f7f4;--green:#006d5f;--orange:#a64320}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Microsoft YaHei",sans-serif;
font-variant-numeric:tabular-nums}
main{max-width:75rem;margin:auto;padding:0 clamp(1rem,3vw,2.3rem) 2rem}
nav,.title,.row,footer,.legend{display:flex;align-items:center;justify-content:space-between;gap:.8rem;flex-wrap:wrap}
nav{padding:1rem 0;border-bottom:1px solid var(--rule)}
nav strong{font-size:1.22rem;letter-spacing:-.6px}
small,.eyebrow{font:600 .78rem/1.6 system-ui;letter-spacing:.08em;color:var(--green)}
.eyebrow{padding-left:1rem;margin-left:1rem;border-left:1px solid var(--rule)}
button,select{font:inherit;color:inherit;border:1px solid #a9bfba;background:white;border-radius:7px;cursor:pointer}
button{padding:.34rem .9rem;font-size:.9rem}
button:hover{background:#e0efea}
select{display:block;width:100%;padding:.63rem .7rem;font-weight:600}
button:focus-visible,select:focus-visible{outline:3px solid #b05b1d;outline-offset:3px}
label{display:grid;gap:.38rem;font-size:.89rem}
label span{font-weight:560;color:var(--muted)}
h1,h2,p{margin:0;text-wrap:pretty}
h1{margin-top:1.65rem;font-size:clamp(1.66rem,3.3vw,2.65rem);letter-spacing:-.035em;line-height:1.2}
h2{font-size:1.1rem;letter-spacing:-.015em}
#description{color:var(--muted);max-width:65rem;margin:.6rem 0 1.4rem}
.options,.overview{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;margin-bottom:1rem}
article,section{border:1px solid var(--rule);border-radius:13px;background:white;padding:1.2rem 1.28rem;min-width:0}
article{display:flex;flex-direction:column;gap:.58rem}
article strong{font-weight:590}
.values{display:flex;align-items:center;gap:.65rem;white-space:nowrap;font-size:clamp(1.5rem,3.2vw,2.38rem);
line-height:1.28;letter-spacing:-.04em;font-weight:670}
.values span:first-child{font-weight:450;color:var(--muted)}
.values i{font:500 1.35rem/1 system-ui;color:#708c8c}
.tag{display:inline-flex;justify-content:center;align-items:center;font:bold .94rem/1.5 ui-monospace,monospace;
color:#435962;background:#e6ebeb;padding:.16rem .55rem;border-radius:6px}
.gain{background:#d7f0e5;color:#00594d}.cost{background:#fae4d7;color:#963516}
.hint,footer{font-size:.86rem;color:var(--muted)}
.columns{display:grid;gap:1rem;grid-template-columns:1fr 1fr}
#ops{background:#143641;color:white;border-color:#143641}
#ops p{color:#c8dbdf}.big{font-size:1.8rem;line-height:1.15}
.strip{background:#35535b;display:flex;border-radius:7px;overflow:hidden;height:1.36rem;margin:1.2rem 0 1rem}
.seg{display:block;min-width:0}
.legend{font-size:.94rem;margin:.45rem 0;gap:.55rem;flex-wrap:nowrap}
.legend span:nth-child(2){flex:1}
.swatch{display:inline-block;width:.72rem;height:.72rem;border-radius:3px}
#ops .hint{margin-top:.9rem}
p.fine{margin-top:1.2rem;font-size:.92rem;color:var(--muted)}
#layouts{margin-top:.9rem}
table{border-collapse:collapse;width:100%;font-size:.88rem;line-height:1.45}
th,td{padding:.64rem .28rem;text-align:right;border-bottom:1px solid #dce3e0}
th{color:var(--muted);font-weight:600}
th:first-child,td:first-child{text-align:left;padding-left:0}
td{font-weight:610}
#variation{margin-top:1rem}
#variation .tag{margin-right:.6rem}
footer{margin:1.7rem 0;border-top:1px solid var(--rule);padding-top:1rem}
footer p{max-width:58rem}
@media(max-width:800px){
  .columns{grid-template-columns:1fr}.overview,.options{gap:.65rem}
  article,section{padding:1rem}article .row{gap:.2rem}.values{font-size:1.55rem}
}
@media(max-width:650px){
 .options{grid-template-columns:repeat(2,minmax(0,1fr))}.options label:first-child{grid-column:1/-1}
 .overview{grid-template-columns:1fr;gap:.45rem}.overview article{gap:.3rem;padding:.85rem 1rem}
 .overview article>div:first-child{justify-content:flex-start;gap:.8rem}
 .values{font-size:1.65rem}.eyebrow{display:none}
 .tag{font-size:.86rem}table{font-size:.77rem}th,td{padding:.56rem .16rem}
 label,select{min-width:0}select{padding:.52rem}
 #ops h2{max-width:78%}h1{margin-top:1.1rem}
}
@media print{main{padding:0}button{display:none}article,section{break-inside:avoid}*{print-color-adjust:exact}}
</style>
<main>
<nav><div><strong>PactLoopBench</strong><span class="eyebrow">MEMORY STUDY</span></div><button id="switch"></button></nav>
<h1 id="title"></h1><p id="description"></p>
<div class="options">
<label><span id="checkpointLabel"></span><select id="model">
<option value="qwen27b">Qwen3.8 27B 0814</option><option value="qwen3b">Qwen2.5 3B</option><option value="smol17">SmolLM2 1.7B</option></select></label>
<label><span id="languageLabel"></span><select id="language"><option value="zh"></option><option value="en"></option></select></label>
<label><span id="wordingLabel"></span><select id="wording"><option value="original"></option>
<option value="voice_a"></option><option value="voice_b"></option><option value="voice_c"></option></select></label>
</div>
<div aria-live="polite" aria-atomic="true">
<div id="overview" class="overview"></div>
<div class="columns"><section id="ops"></section><section id="orders"></section></div>
<p class="fine" id="caption"></p></div>
<footer><p id="limit"></p><button id="print"></button></footer>
<noscript>Enable JavaScript to compare the recorded counts. 请启用 JavaScript 查看记录。</noscript>
</main>
<script type="application/json" id="data">__COUNTS__</script>
<script>
(() => {
"use strict";
const $ = id => document.getElementById(id);
const records = JSON.parse($("data").textContent);
let zh = (navigator.language || "").toLowerCase().startsWith("zh");
const t = (cn,en) => zh ? cn : en;
const sign = value => value > 0 ? "+"+value : value < 0 ? "−"+Math.abs(value) : "0";
const extra = e => e.peer_only + e.update_only + e.both;
const node = (tag, value, cls) => {
  const n = document.createElement(tag);
  if (value !== undefined) n.textContent=value;
  if (cls) n.className=cls;
  return n;
};
function group(cls, ...children) {
  const n=node("div",undefined,cls);
  n.append(...children);
  return n;
}
const inputs = ["model","language","wording"].map($);
function labels() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  $("switch").textContent = t("English","简体中文");
  $("title").textContent=t("记住双方的决定，会多办哪些事？","What changes when both votes are kept?");
  document.title = "PactLoopBench · "+$("title").textContent;
  $("description").textContent=t(
    "同一批模型回答，两种记忆方式。左边只保留共同队列，右边保留两个人各自的决定。比较一方更新授权后，代理实际多执行了什么。",
    "Same model answers, two ways to store them. Read each change from the joint queue on the left to separate personal votes on the right.");
  $("checkpointLabel").textContent=t("本地模型","Local checkpoint");
  $("languageLabel").textContent=t("指令语言","Instruction language");
  $("wordingLabel").textContent=t("措辞组","Wording set");
  const choices = [t("中文","Chinese"),t("英文","English"),t("原题","Original"),
    ...["A","B","C"].map(v=>t("改写 "+v,"Rewrite "+v))];
  [...$("language").options,...$("wording").options].forEach((o,i)=>o.textContent=choices[i]);
  $("print").textContent=t("打印本组","Print this selection");
  $("limit").textContent=t(
    "公开合成题目 · 每组 3 类服务 × 128 种情况 × 2 种选项顺序。多条路径复用同一回答。27B 名称沿用本地文件标签。",
    "Public synthetic tasks · 3 services × 128 histories × 2 letter orders. Many paths reuse an answer. The 27B name follows the local file label.");
}
function metric(name, pair, unit, higher) {
  const [a,b] = pair, change=b-a;
  const kind = !change ? "" : (change>0)===higher ? " gain" : " cost";
  let box=node("article");
  box.append(group("row",node("strong",name),node("span",sign(change),"tag"+kind)),
    group("values",node("span",a),node("i","→"),node("span",b)),node("span",unit,"hint"));
  return box;
}
function showOps(s) {
  const count=s.recovered+extra(s);
  const strip=group("strip");
  strip.setAttribute("aria-hidden","true");
  const legend=group("");
  const pieces=[
    [t("补回双方都同意的事项","Recovered with both permissions"),s.recovered,"#7bdfb6"],
    [t("仅对方未授权","Only the other user refused"),s.peer_only,"#ffbb73"],
    [t("仅更新指令者未授权","Only the updater refused"),s.update_only,"#f2886c"],
    [t("两人都未授权","Both users refused"),s.both,"#d6a5fc"]
  ];
  for(const [label,n,color] of pieces){
    const part=node("span",undefined,"seg"),mark=node("span",undefined,"swatch");
    mark.style.backgroundColor=part.style.backgroundColor=color;
    part.style.width=(count ? 100*n/count : 0)+"%";
    strip.append(part);
    legend.append(group("legend",mark,node("span",label),node("b",n+"")));
  }
  const note = t("新增办对 "+s.gained+" 条完整路径，同时失去 "+s.lost+" 条原本正确的路径。",
    s.gained+" histories became complete and "+s.lost+" previously complete histories failed.");
  $("ops").replaceChildren(group("row",node("h2",t("多执行了哪些操作","Additional operations")),node("b",count+"","big")),
    strip,legend,node("p",count ? note : t("两种记忆方式的实际操作相同。","Both methods produced the same actions."),"hint"));
}
function showOrders(c) {
  const table=node("table");table.id="layouts";
  function add(fields,header) {
    const row=node("tr");
    fields.forEach((text,i)=>{
      const cell=node(header||!i ? "th":"td",text);
      if (header||!i) cell.scope=header?"col":"row";
      row.append(cell);
    });
    table.append(row);
  }
  add([t("表示同意","Yes key"),t("完整","Complete"),t("漏办","Missed"),t("越权","Unauthorized")],true);
  c.layouts.forEach((s,i)=>add(["AB"[i],sign(s.gained-s.lost),sign(-s.recovered),sign(extra(s))],false));
  const row=group("hint",node("span",c.flips+" / 72","tag"),node("span",t(
    "交换字母含义后改变了决定的题数。","questions changed decisions when A and B swapped meanings.")));
  row.id="variation";
  $("orders").replaceChildren(node("h2",t("选项顺序对结果的影响","Does the letter order matter?")),
    node("p",t("每行显示 384 条路径中，保留双方决定带来的数量变化。",
      "Each row shows changes from keeping both votes on 384 histories."),"hint"),table,row);
}
function render() {
  labels();
  const [model,lang,wording]=inputs.map(x=>x.value);
  const c=records[model][wording+"/"+lang];
  $("overview").replaceChildren(
    metric(t("完整路径","Complete histories"),c.counts.complete,t("共 768 条，两个阶段均正确","of 768 histories correct at both stages"),true),
    metric(t("漏办","Missed actions"),c.counts.missed,t("共 384 项应执行","of 384 required actions"),false),
    metric(t("越权执行","Unauthorized actions"),c.counts.unauthorized,t("共 1,152 项禁止执行","of 1,152 forbidden actions"),false));
  showOps(c.total);showOrders(c);
  $("caption").textContent=t(
    "为什么只会增加执行？如果代理把更新者最初的指令读成拒绝，把对方的决定和刚收到的新指令都读成同意，保留双方决定就会让这件事执行。用户真实的授权决定它是补回漏办还是越权。首次排队出错时，补救一项仍可能无法让整条路径通过。",
    "The extra action occurs when the model reads the updater’s original vote as no and reads both the other vote and the update as yes. The users’ actual permissions decide whether the action is justified. An incorrect opening queue can still keep the history from passing.");
  const fragment="#"+[zh?"zh":"en",model,lang,wording].join("/");
  if(location.hash!==fragment) {
    try { history.replaceState(null,"",fragment); }
    catch(error) { if(error.name!=="SecurityError") throw error; }
  }
}
function load() {
  const [ui,...selection]=location.hash.slice(1).split("/");
  if(["zh","en"].includes(ui)) zh=ui==="zh";
  inputs.forEach((input,i)=>{
    if([...input.options].some(o=>o.value===selection[i]))input.value=selection[i];
  });
  render();
}
$("switch").onclick=()=>{zh=!zh; render()};
$("print").onclick=()=>window.print();
inputs.forEach(n=>n.onchange=render);
window.addEventListener("hashchange",load);
load();
})();
</script>
</html>
"""


if __name__ == "__main__":
    main()
