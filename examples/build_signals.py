"""Rebuild the bilingual, offline public-offer replay."""

import argparse
import json
from pathlib import Path

from examples import seven
from pactloop import disclosure, ordinal
from pactloop.data import digest, require
from pactloop.resolve import resolve

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (
    ("2120", "1000", 1, "seven", "同样成交，剩一种或五十一种", "One ranking or fifty-one"),
    ("3210", "1032", 0, "resolve", "重复报价也传递信息", "Repeating an offer"),
    ("3132", "1332", 1, "seven", "轮次更少，透露更多", "Shorter yet more revealing"),
    ("1011", "2331", 0, "seven", "两步达成协议", "A two-turn agreement"),
    ("3121", "0100", 0, "seven", "过程没有增加信息", "No extra information"),
    ("3211", "1132", 1, "seven", "三条不同路径", "Three distinct paths"),
)


def read(path):
    return json.loads((ROOT / "results" / path).read_bytes())


def collect():
    report = read("protocols.json")
    rows = read("optimal/choices.json")
    require(digest(rows) == report["reference"]["choice_sha256"], "Reference mismatch")
    types = ordinal.profiles()
    require(len(types) == 149, "Unexpected domain")
    codes = ["".join(map(str, v)) for v in types]
    examples = []
    for a, b, seat, name, zh, en in EXAMPLES:
        i, j = codes.index(a), codes.index(b)
        examples.append(
            {
                "pair": [i, j],
                "target": rows[i][j],
                "seat": seat,
                "protocol": name,
                "title": [zh, en],
                "paths": {},
            }
        )

    protocols = {}
    for name, players in (
        ("recall", (ordinal.recall, ordinal.recall)),
        ("resolve", (resolve, resolve)),
        ("seven", seven.build(rows)),
    ):
        matrix = disclosure.table(players)
        # The joint report adds incentive metadata outside the disclosure schema.
        record = report["protocols"][name].copy()
        gap = record.pop("gap")
        record.pop("certificate", None)
        audit = disclosure.verify_table(record, matrix)
        require(
            audit["upper"]["upper_bound"] - report["reference"]["lower_bound"] == gap,
            "Inconsistent omission gap",
        )
        matched = sum(
            disclosure._result(trace) == rows[i][j]
            for i, row in enumerate(matrix)
            for j, trace in enumerate(row)
        )
        require(name != "seven" or matched == len(types) ** 2, "Expected exact agreement")
        protocols[name] = {
            "matched": matched,
            "n": audit["ordered_pairs"],
            "narrowed": [
                audit[role]["narrowed"]["hits"] for role in ("opener", "responder")
            ],
            "unique": [
                audit[role]["newly_identified"]["hits"] for role in ("opener", "responder")
            ],
        }
        for example in examples:
            i, j = example["pair"]
            trace = matrix[i][j]
            require(
                disclosure._result(trace) == example["target"] != "-",
                "Selected protocols must agree with the central target here",
            )
            # Each candidate row holds the observer's own type fixed. No
            # restriction on the other seat's outcome or transcript length.
            example["paths"][name] = [matrix[i], [row[j] for row in matrix]]

    return {"types": types, "examples": examples, "protocols": protocols}


PAGE = r"""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<link rel="icon" href="data:,">
<title>PactLoopBench · 公开报价</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0b6e60;--muted:#536866;--line:#cdd8d1;--light:#e0eae2;--mint:#b4edcd;--orange:#ffb089}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header,footer{width:min(92%,1070px);margin:auto}
header,.logo,.row,.nav,.tabs,.headline,.controls,.trail{display:flex;align-items:center;gap:9px}
header,.row,.headline,.controls{justify-content:space-between}
header{padding:14px 0;border-bottom:1px solid var(--line)}
.logo{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:6px}
button,select{border:1px solid #afc3b8;min-width:0;min-height:42px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:620;padding:6px 13px;cursor:pointer}
button:hover,select:hover{border-color:var(--teal)}
button:disabled{opacity:.48;cursor:default}
button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
:focus-visible{outline:3px solid #cf743b;outline-offset:3px}
#lang{min-height:36px}
h1,h2,h3,p{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.17;letter-spacing:-.035em;font-weight:500;text-wrap:balance}
h1{font-size:clamp(32px,4.25vw,53px);margin:29px 0 11px}
h2{font-size:clamp(25px,3vw,33px)}
:lang(zh) h1,:lang(zh) h2{font-weight:700;letter-spacing:.01em}
p{color:var(--muted)}
.controls{gap:18px;margin:22px 0 18px}
.label{display:block;font-size:13px;font-weight:740;color:var(--teal);margin-bottom:6px}
.controls>label{flex:1;min-width:0}
.tabs{gap:4px}
select{width:100%;background:var(--light)}
.board{background:#113e3b;color:white;border-radius:14px;padding:27px 33px;display:grid;grid-template-columns:1.22fr 1fr;gap:5%}
.board p{color:#d2e6de;font-size:14px}
.board .label{color:var(--mint);margin-bottom:0}
#ranking{font-size:16px}
#event{font-size:25px;font-weight:630;margin:19px 0 4px;line-height:1.35}
#why{min-height:3.2em}
.trail{flex-wrap:wrap;gap:4px;margin:13px 0 20px}
.board button{border-color:#6a8d85;color:white}
.board button:enabled:hover{border-color:var(--mint)}
.trail button{border-radius:5px;padding:3px 9px;min-height:34px;font-size:14px}
.trail button[aria-current=step]{background:var(--orange);border-color:transparent;color:#432919}
.nav{gap:6px;flex-wrap:wrap}
.nav button{padding:6px 11px}
#next{background:var(--mint);color:#123b39;border-color:transparent}
#finish{margin-left:auto}
.counter{padding-left:9%;border-left:1px solid #486a61}
.headline{align-items:baseline;gap:7px}
.headline strong{font-size:52px;line-height:1.2;font-weight:540;letter-spacing:-.045em;color:var(--mint)}
.headline small{font-size:17px;letter-spacing:normal;color:#d2e6de}
#drops{color:#e2ede9;font-size:13px;text-align:right}
#grid{display:grid;grid-template-columns:repeat(25,minmax(0,1fr));gap:4px;margin:11px 0 16px}
#grid i{display:block;aspect-ratio:1;background:#426660;border-radius:2px}
#grid .live{background:var(--mint)}
#baseline{border-top:1px solid #486a61;padding-top:11px}
#baseline strong{font-size:16px;color:var(--orange)}
details{margin:14px 0 25px}
summary{cursor:pointer;font-size:14px;font-weight:660}
#list{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:5px;padding-top:10px;max-height:170px;overflow:auto}
#list span{padding:6px 7px;background:var(--light);font-size:13px;text-align:center;border-radius:4px}
.compare{border-top:2px solid var(--ink);padding:24px 0}
.compare p{margin-top:10px;font-size:15px}
table{border-collapse:collapse;width:100%;margin:15px 0;font-size:16px;text-align:right;table-layout:fixed}
td,th{border-bottom:1px solid var(--line);padding:10px 12px}
thead th{font-size:13px;font-weight:580;color:var(--muted)}
th:first-child{text-align:left;width:19%}
th:nth-child(2){width:14%}
tbody .chosen{background:var(--light)}
td:last-child{font-weight:740;color:var(--teal)}
#summary,footer p,#hint{font-size:14px;line-height:1.7}
footer{border-top:1px solid var(--line);padding:17px 0 40px}
@media(max-width:930px){
.controls{gap:10px}
.tabs button{padding:6px 9px}
.board{gap:3%;padding:20px}
.counter{padding-left:6%}
.nav button{padding:5px 8px}
}
@media(max-width:800px){
.controls{display:grid;grid-template-columns:auto auto}
.controls>label{grid-column:1/-1}
.board{grid-template-columns:1fr;gap:16px}
.counter{border-left:none;border-top:1px solid #486a61;padding:14px 0 0}
#grid{max-width:380px;gap:3px}
#why{min-height:0}
}
@media(max-width:560px){
header{padding:10px 0}
h1{margin:20px 0 9px;font-size:clamp(26px,7vw,34px)}
h1:lang(zh) span{display:block}
#intro,.compare p,.board p{font-size:14px}
.controls{margin:16px 0;gap:9px}
.label{font-size:12px;margin-bottom:3px}
.tabs button{font-size:13px;padding:5px 6px}
.board{padding:15px 16px}
#event{font-size:20px;margin-top:12px}
#ranking{font-size:14px}
.trail{margin:9px 0 13px}
.trail button{padding:3px 8px}
.nav button{font-size:13px;padding:6px 8px}
.headline strong{font-size:40px}
#grid{margin:7px 0 13px}
table{font-size:14px}
td,th{padding:9px 4px}
thead th{font-size:12px;overflow-wrap:anywhere}
th:first-child{width:20%}
th:nth-child(2){width:14%}
}
@media(max-width:460px){
.controls{grid-template-columns:1fr}
.tabs button{flex:1}
.tabs{gap:5px}
.tabs button,select{min-height:38px}
#finish{margin-left:0}
.nav{gap:4px}
.nav button{flex:1;padding-inline:3px}
}
</style>
</head>
<body>
<header>
<div class="logo"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench</div>
<button id="lang" lang="en">English</button>
</header>
<main>
<h1 id="title"></h1><p id="intro"></p>
<div class="controls">
<label><span class="label" id="exampleLabel"></span><select id="example"></select></label>
<div role="group" aria-labelledby="policy"><div class="label" id="policy"></div><div class="tabs">
<button id="recall">recall</button><button id="resolve">resolve</button><button id="seven">seven</button>
</div></div>
<div role="group" aria-labelledby="view"><div class="label" id="view"></div><div class="tabs">
<button id="opener"></button><button id="responder"></button>
</div></div>
</div>
<noscript>请启用 JavaScript 查看本地演示。 Enable JavaScript for the offline replay.</noscript>
<section class="board">
<div>
<div class="row"><span class="label" id="turn"></span><strong id="ranking"></strong></div>
<div aria-live="polite"><h3 id="event"></h3><p id="why"></p></div>
<div class="trail" id="trail"></div>
<div class="nav"><button id="prev"></button><button id="next"></button><button id="finish"></button></div>
</div>
<div class="counter">
<div class="label" id="countTitle"></div>
<div class="headline"><strong id="remaining" aria-live="polite"></strong><span id="drops"></span></div>
<div id="grid" aria-hidden="true"></div><p id="baseline"></p>
</div>
</section>
<details><summary id="show"></summary><p id="hint"></p><div id="list"></div></details>
<section class="compare">
<h2 id="question"></h2>
<p id="result"></p>
<table aria-labelledby="question"><thead id="head"></thead><tbody id="rows"></tbody></table>
<p id="summary"></p>
</section>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const el=id=>document.getElementById(id);
const {types,examples,protocols}=JSON.parse(el("data").textContent);
const policies=Object.keys(protocols), roles=["opener","responder"];
let zh, sample=examples[0], policy=sample.protocol, seat=sample.seat, step=0;
const t=(cn,en)=>zh?cn:en;
const set=(id,cn,en)=>el(id).textContent=t(cn,en);
const who=i=>t(["先手","后手"],["Opener","Responder"])[i];
const press=(id,value)=>el(id).setAttribute("aria-pressed",String(value));
const paths=name=>sample.paths[name][seat];
const actual=name=>paths(name)[sample.pair[1-seat]];
const result=path=>path.endsWith("+")?path[path.length-2]:"-";
const countResult=name=>paths(name).filter(path=>result(path)===result(actual(name))).length;
const fmt=n=>n.toLocaleString("en-US");
function ranking(i){
  const v=types[i], levels=[];
  for(let k=Math.max(...v);k>0;k--){
    levels.push([..."ABCD"].filter((_,j)=>v[j]===k).join(" = "));
  }
  return levels.join(" > ");
}
function advance(n){
  const trace=actual(policy);
  step=Math.max(0,Math.min(n,trace.length));
  const seen=trace.slice(0,step);
  // Match only public actions so far. Neither the actual outcome nor
  // the total number of turns enters this calculation.
  const live=paths(policy).map(path=>path.startsWith(seen));
  const remaining=live.filter(Boolean).length;
  const prior=paths(policy).filter(path=>path.startsWith(seen.slice(0,-1))).length;
  const drop=prior-remaining, outcomeOnly=countResult(policy);
  const done=seen.endsWith("+"), actor=(step-1)%2, move=seen.slice(-1).toUpperCase();
  set("turn",step?"第 "+step+" 步":"开始前",step?"Turn "+step:"Before play");
  set("ranking","你的排序　"+ranking(sample.pair[seat]),"Your ranking　"+ranking(sample.pair[seat]));
  if(!step){
    set("event","你是"+who(seat)+"，尚未有人报价","You are the "+who(seat).toLowerCase());
    set("why","每个亮格代表一种仍可能的对方偏好。先看下一步，观察哪些排序被排除。",
      "Each bright square marks a possible ranking for the other side. Step forward to see which ones survive.");
  }else{
    const option=done?result(seen).toUpperCase():move;
    const verb=done?t("接受 "," accepts "):t("提出 "," offers ");
    el("event").textContent=who(actor)+verb+option+(actor===seat?t("（你）"," (you)"):"");
    if(done){
      set("why","达成协议。比只知道结果多排除 "+(outcomeOnly-remaining)+" 种排序。对方的真实排序为 "+ranking(sample.pair[1-seat])+"。",
        "Deal. The trace rules out "+(outcomeOnly-remaining)+" more than the result alone. The other side’s true ranking is "+ranking(sample.pair[1-seat])+".");
    }else if(actor===seat){
      set("why","你知道自己的排序和决策规则。自己的动作没有排除新的候选。",
        "You know your ranking and decision rule. Your own move rules out no further candidates.");
    }else{
      set("why","在前一步的 "+prior+" 种可能中，有 "+remaining+" 种会让对方此时报出 "+option+"。",
        "Of the "+prior+" previous candidates, "+remaining+" would lead the other side to offer "+option+" now.");
    }
  }
  el("remaining").innerHTML=remaining+' <small>/ '+types.length+'</small>';
  set("drops","本步排除 "+drop+" 种",drop+" ruled out this turn");
  el("grid").innerHTML=live.map(v=>v?'<i class="live"></i>':"<i></i>").join("");
  el("list").innerHTML=live.map((v,i)=>v?"<span>"+ranking(i)+"</span>":"").join("");
  el("baseline").innerHTML=t("独立对照　仅知道成交 ","Separate comparison · Knowing only the deal ")+
    '<strong>'+sample.target.toUpperCase()+'</strong>'+t("，剩 "," leaves ")+'<strong>'+outcomeOnly+'</strong>'+t(" 种排序。"," rankings.");
  const buttons=[null,...seen].map((key,i)=>{
    const b=document.createElement("button");
    b.textContent=i?(key==="+"?t("接受","Accept"):key.toUpperCase()):t("起点","Start");
    b.setAttribute("aria-label",i?who((i-1)%2)+" · "+i+" · "+b.textContent:b.textContent);
    if(i===step)b.setAttribute("aria-current","step");
    b.onclick=()=>advance(i);
    return b;
  });
  el("trail").replaceChildren(...buttons);
  el("prev").disabled=step===0;
  el("next").disabled=done;
  set("finish",done?"重新开始":"看完整局",done?"Restart":"Finish");
}
function compare(){
  const target=sample.target.toUpperCase();
  set("question","同一笔交易，过程多透露了多少？","Same deal. How much more did the offers reveal?");
  set("result","本例中央选择表的目标为 "+target+"，三个协议都选中它。固定"+who(seat)+"的排序，只看结果和看到完整报价会留下不同数量的候选。末列是两者之差。",
    "All three protocols reach the central table’s target "+target+" in this example. For the same "+who(seat).toLowerCase()+", compare the rankings left by the result alone and by the full transcript. The last column gives the difference.");
  el("head").innerHTML='<tr>'+t(["协议","成交","只看结果","完整过程","多排除"],
    ["Protocol","Deal","Result only","Full trace","Extra ruled out"]).map(h=>'<th scope="col">'+h+'</th>').join("")+'</tr>';
  el("rows").innerHTML=policies.map(name=>{
    const path=actual(name);
    const only=countResult(name);
    const full=paths(name).filter(x=>x===path).length;
    return '<tr class="'+(name===policy?"chosen":"")+'"><th scope="row">'+name+'</th><td>'+
      result(path).toUpperCase()+'</td><td>'+only+'</td><td>'+full+'</td><td>'+(only-full)+'</td></tr>';
  }).join("");
  const p=protocols[policy], n=fmt(p.n), hit=fmt(p.matched);
  const narrower=fmt(p.narrowed[seat]), unique=fmt(p.unique[seat]);
  set("summary","完整枚举含未成交局。在 "+n+" 个有序配对中，"+policy+" 有 "+hit+" 个与中央表结果一致。站在"+who(seat)+"一侧，完整过程比终局多排除候选的有 "+narrower+" 个，其中 "+unique+" 个从多种可能缩到唯一一种。",
    "Across "+n+" ordered pairs including exits, "+policy+" matches the central table in "+hit+". For the "+who(seat).toLowerCase()+", the full trace narrows the result-only set in "+narrower+" pairs, leaving a unique ranking where several had been possible in "+unique+".");
}
function draw(){
  zh=location.hash.toLowerCase()!=="#en";
  document.documentElement.lang=t("zh-Hans","en");
  el("lang").lang=t("en","zh-Hans");
  set("lang","English","中文");
  set("title","成交结果相同，报价透露了什么？","Same deal, different clues");
  if(document.documentElement.lang==="zh-Hans"){
    const tail=document.createElement("span");
    tail.textContent="报价透露了什么？";
    el("title").replaceChildren("成交结果相同，",tail);
  }
  document.title="PactLoopBench · "+el("title").textContent;
  set("intro","双方遵循同一个已知协议。你知道自己的偏好，对方有 149 种可能的排序。逐步查看公开报价，看看还能剩下几种。",
    "Both sides follow a known protocol. You know your own ranking. Start with 149 possible rankings for the other side and narrow them down one public action at a time.");
  set("exampleLabel","精选案例","Example");
  el("example").replaceChildren(...examples.map((ex,i)=>new Option("0"+(i+1)+"　"+ex.title[zh?0:1],i)));
  el("example").value=examples.indexOf(sample);
  set("policy","双方使用的协议","Shared protocol");
  set("view","你的视角","Your seat");
  roles.forEach((id,i)=>{el(id).textContent=who(i);press(id,i===seat)});
  policies.forEach(id=>press(id,id===policy));
  set("prev","上一步","Back");
  set("next","下一步","Next");
  set("countTitle","对方仍可能的排序","Possible rankings for the other side");
  set("show","查看当前仍可能的排序","Inspect remaining rankings");
  set("hint","从左到右偏好递减，等号表示并列。未列出的选项不可接受。每步只用当前已看到的动作筛选，未使用终局或之后的步骤。",
    "Best comes first. Equal signs mark ties. Unlisted options are unacceptable. We filter using only the actions seen so far, without using the outcome or later moves.");
  set("limits","这是四个选项上的确定性模拟。每种排序包含可接受的选项及其先后关系。候选数只描述哪些排序与观察相容，不代表授权、同意或真人隐私泄露的概率。案例经过挑选，未使用语言模型或真人数据。",
    "This deterministic simulation uses four options. Each ranking specifies acceptable options and their order. Counts describe which rankings fit the observations. They do not measure authorization, consent or the likelihood of real privacy loss. These selected examples use no language models or human data.");
  compare();
  advance(step);
}
el("example").onchange=()=>{
  sample=examples[Number(el("example").value)];
  policy=sample.protocol;seat=sample.seat;step=0;draw();
};
policies.forEach(id=>el(id).onclick=()=>{
  if(policy===id)return;
  const complete=step===actual(policy).length;
  policy=id;step=complete?actual(policy).length:0;draw();
});
roles.forEach((id,i)=>el(id).onclick=()=>{seat=i;draw()});
el("prev").onclick=()=>advance(step-1);
el("next").onclick=()=>advance(step+1);
el("finish").onclick=()=>advance(step===actual(policy).length?0:actual(policy).length);
el("lang").onclick=()=>{location.hash=t("en","zh")};
window.addEventListener("hashchange",draw);
draw();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if signals.html is stale"
    )
    args = parser.parse_args()
    payload = json.dumps(collect(), separators=(",", ":")).replace("<", r"\u003c")
    page = PAGE.replace("{{DATA}}", payload).encode("utf-8")
    output = ROOT / "signals.html"
    if args.check:
        if not output.is_file() or output.read_bytes() != page:
            parser.error("Run python -m examples.build_signals to refresh signals.html")
        print("signals.html matches the replay and protocol audits.")
    else:
        output.write_bytes(page)
        print("Wrote signals.html")


if __name__ == "__main__":
    main()
