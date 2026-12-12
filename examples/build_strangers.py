"""Check the released cross-play results and build a standalone bilingual viewer."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results" / "strangers.json"
OUTPUT = ROOT / "strangers.html"
SEATS = ("opener", "responder")
DISPLAY = ("transfer", "refit", "identified", "recall", "bridge")
FIELDS = (
    "feasible",
    "efficient",
    "deals",
    "own_top",
    "peer_top",
    "actions",
    "avoidable_walk",
    "avoidable_timeout",
    "dominated",
    "gained_vs_recall",
    "lost_vs_recall",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def objective(row):
    return (
        row["efficient"],
        row["deals"],
        row["own_top"],
        row["peer_top"],
        -row["actions"],
    )


def validate_rows(rows, names, games, feasible):
    require(rows.keys() == names, "Unexpected policy set")
    for name, row in rows.items():
        require(
            all(type(row[k]) is int and row[k] >= 0 for k in (*FIELDS, "timeout")),
            f"Invalid counts for {name}",
        )
        require(
            row["feasible"] == feasible
            and row["efficient"] + row["dominated"] == row["deals"]
            and row["deals"] + row["avoidable_walk"] + row["avoidable_timeout"] == feasible
            and 0 <= row["timeout"] - row["avoidable_timeout"] <= games - feasible
            and max(row["own_top"], row["peer_top"]) <= row["deals"]
            and games <= row["actions"] <= 8 * games,
            f"Inconsistent game partition for {name}",
        )
        before = rows["recall"]["efficient"]
        won, lost = row["gained_vs_recall"], row["lost_vs_recall"]
        require(
            before + won - lost == row["efficient"]
            and won <= feasible - before
            and lost <= before
            and (name != "recall" or won == lost == 0),
            "Invalid paired comparison",
        )
        require(objective(row) <= objective(rows["identified"]), "Partner ceiling exceeded")
        require(
            re.fullmatch("[0-9a-f]{64}", row["histories_sha256"]), "Missing trace digest"
        )


def validate_pool(pool, group, games, feasible):
    peers = pool["by_peer"]
    size = 3 if group == "guests" else 4
    require(
        len(peers) == size and pool["ordered_games"] == size * 2 * games,
        "Unexpected game count",
    )
    require(peers.keys() == pool["known_peer_sha256"].keys(), "Missing partner")
    names = set(DISPLAY) | {"first_allowed", "resolve", "bargain"}
    if group == "development":
        names.remove("transfer")
    require(names == pool["scores"].keys(), "Missing strategy")
    for rows in peers.values():
        require(rows.keys() == set(SEATS), "Missing seat")
        for side in SEATS:
            validate_rows(rows[side], names, games, feasible)
    for name in names:
        for field in FIELDS:
            total = sum(p[s][name][field] for p in peers.values() for s in SEATS)
            require(
                pool["scores"][name][field] == total, f"Bad {name} aggregate for {field}"
            )

    # A shared plan is optimal across the mixture, not for each constituent.
    for side in SEATS:
        vectors = {
            name: tuple(
                map(
                    sum,
                    zip(*(objective(p[side][name]) for p in peers.values()), strict=True),
                )
            )
            for name in names
        }
        require(
            all(vectors[name] <= vectors["refit"] for name in names - {"identified"}),
            "Shared-plan ceiling exceeded",
        )
    return {
        key: {
            side: {
                name: {k: rows[side][name][k] for k in FIELDS}
                for name in DISPLAY
                if name in names
            }
            for side in SEATS
        }
        for key, rows in peers.items()
    }


def collect(report):
    require(report["protocol"] == "pactloop/strangers-1", "Unexpected report format")
    require(
        re.fullmatch("[0-9a-f]{64}", report["guest_code_sha256"]), "Missing guest digest"
    )
    return {
        group: validate_pool(report[group], group, 149**2, 21959)
        for group in ("guests", "development")
    }


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="source-sha256" content="{{HASH}}">
<link rel="icon" href="data:,">
<title>Unfamiliar partners · PactLoopBench</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0b6e60;--muted:#516764;--line:#cdd8d1;--light:#e3ebe5;--mint:#b4edcd;--orange:#ffb089;--rust:#a24126}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header,footer{width:min(92%,1080px);margin:auto}
header,.logo,.row,.tabs,.controls,.chartTitle,.value,.scope{display:flex;align-items:center;gap:9px}
header,.row,.chartTitle,.controls,.value,.scope{justify-content:space-between}
header{padding:14px 0;border-bottom:1px solid var(--line)}
.logo{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:6px}
button,select{border:1px solid #afc3b8;min-width:0;min-height:42px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:620;padding:6px 15px;cursor:pointer}
button:hover,select:hover{border-color:var(--teal)}
.tabs button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
:focus-visible{outline:3px solid #c2602b;outline-offset:3px}
#lang{min-height:36px}
h1,h2,h3,p,dl,dd{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.17;letter-spacing:-.035em;font-weight:500;text-wrap:balance}
h1{font-size:clamp(36px,5vw,60px);margin:27px 0 10px}
h2{font-size:clamp(25px,3vw,32px)}
:lang(zh) h1,:lang(zh) h2{font-weight:700;letter-spacing:.01em}
p,dd{color:var(--muted)}
#intro{max-width:850px;font-size:16px;line-height:1.65}
.controls{gap:22px;margin:22px 0 20px}
.label{display:block;font-size:13px;font-weight:720;color:var(--teal);margin-bottom:6px}
.controls>label{flex:1;min-width:0}
.tabs{gap:4px}
select{width:100%;background:var(--light)}
.board{display:grid;grid-template-columns:2fr 3fr;background:#113e3b;color:white;border-radius:14px;padding:26px 32px;gap:4%;align-items:center}
.board p{color:#d1e7df;font-size:14px}
#current{color:var(--mint);font-size:17px;font-weight:670}
#metric{display:block;font-size:15px}
#rate{font-size:clamp(52px,6.2vw,76px);line-height:1.15;font-weight:500;letter-spacing:-.06em;margin:5px 0}
#rate small{font-size:.57em;vertical-align:.25em;letter-spacing:-.03em;margin-left:2px}
#frac{color:white;font-size:15px;margin:6px 0 14px}
#context{border-top:1px solid #466961;padding-top:13px;min-height:4.2em}
#contrast{color:white;margin-top:8px;font-size:14px}
#contrast strong{white-space:nowrap}
#contrast .gain{color:var(--mint)}
#contrast .loss{color:var(--orange)}
.chartTitle{margin-bottom:7px;padding:0 8px;flex-wrap:wrap;gap:4px}
.chartTitle h3{font-size:15px;font-weight:620}
.chartTitle span{font-size:12px;color:#d1e7df}
#chart{display:grid;gap:2px}
#chart button{color:white;display:grid;grid-template-columns:88px 1fr 68px;align-items:center;gap:10px;background:none;border-color:transparent;padding:9px 8px;text-align:left}
#chart button[aria-pressed=true]{background:#255651;border-color:#63998a}
#chart button:hover{border-color:var(--mint)}
#chart b{text-align:right;font-weight:650}
#chart button[aria-pressed=true] .bar i{background:var(--mint)}
.bar{height:12px;background:#3c625c;overflow:hidden;border-radius:2px;display:block}
.bar i{display:block;height:100%;background:#93bcb4}
.scope{padding:13px 0;align-items:baseline}
#bound{font-size:14px}
#scopeN{color:var(--ink);font-weight:680;white-space:nowrap;font-size:14px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:6%;margin:20px 0 27px}
.pair section{border-top:2px solid var(--ink);padding-top:17px;min-width:0}
.pair h2{margin-bottom:9px}
.pair .label{font-weight:690}
.pair p{font-size:14px;line-height:1.65}
.totals{margin-top:14px}
.value{font-size:14px;gap:6px;margin:12px 0 5px}
.value b{font-weight:675;white-space:nowrap}
.value small{font-weight:450;color:var(--muted);font-size:13px}
.totals .bar{background:var(--light);height:8px}
.totals .bar i{background:var(--teal)}
#misses .bar i{background:var(--rust)}
#misses .value:nth-child(3)~.bar i{background:#c26936}
#misses .value:nth-child(5)~.bar i{background:#987645}
.note{margin-top:14px;font-size:13px!important}
#matched{background:#e5eee7;border-left:3px solid var(--teal);padding:14px 16px;margin-top:21px;line-height:1.55;color:var(--ink)}
details{border-top:1px solid var(--line);padding:16px 0}
summary{cursor:pointer;font-size:15px;font-weight:660}
dl{display:grid;grid-template-columns:130px 1fr;gap:8px 12px;margin:15px 0;font-size:14px}
dt{font-weight:670}
footer{border-top:1px solid var(--line);padding:17px 0 38px;font-size:14px}
@media(max-width:880px){
.controls{gap:12px}
.tabs button{padding:6px 9px}
.board{padding:22px;gap:3%}
.pair{gap:4%}
}
@media(max-width:760px){
.controls{display:grid;grid-template-columns:auto auto;grid-template-areas:"pool seat" "partner partner"}
.controls>label{grid-area:partner}
#group{grid-area:pool}
#side{grid-area:seat}
.board,.pair{grid-template-columns:minmax(0,1fr);gap:24px}
#context{min-height:0}
.scope{flex-wrap:wrap;gap:6px}
#scopeN{order:-1}
.rateGroup{display:flex;align-items:center;gap:20px;margin:10px 0}
#rate{line-height:1.03;margin:0}
#frac{margin:0}
}
@media(max-width:540px){
header{padding:10px 0}
h1{margin:17px 0 7px;font-size:clamp(30px,8.9vw,43px)}
#intro{font-size:14px}
.controls{margin:14px 0;gap:8px}
.label{font-size:12px;margin-bottom:3px}
.tabs button,select{font-size:13px;padding:5px 7px}
.board{padding:14px;gap:15px}
#chart button{font-size:13px;grid-template-columns:72px 1fr 59px;padding:6px;gap:6px}
.chartTitle{padding:0 6px}
.chartTitle h3{font-size:14px}
.chartTitle span{font-size:12px}
#current{font-size:15px}
#metric,#frac{font-size:13px}
#rate{font-size:clamp(40px,11.6vw,54px)}
.rateGroup{gap:14px}
#context{font-size:13px;padding-top:9px}
.bar{height:10px}
.pair{margin-top:10px}
.value small{font-size:12px}
dl{grid-template-columns:1fr;gap:3px}
dt{margin-top:8px}
}
@media(max-width:490px){
.controls{grid-template-columns:1fr;grid-template-areas:"pool" "partner" "seat"}
.controls>label,.controls>div{display:grid;grid-template-columns:75px 1fr;align-items:center;gap:3px}
.controls .label{margin-bottom:0}
.tabs button{flex:1}
.tabs button,select{min-height:39px;padding-inline:4px}
}
</style>
</head>
<body>
<header>
<div class="logo"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench</div>
<button id="lang" lang="zh-Hans">中文</button>
</header>
<main>
<h1 id="title"></h1><p id="intro"></p>
<div class="controls">
<div id="group" role="group" aria-labelledby="poolLabel"><span class="label" id="poolLabel"></span>
<div class="tabs"><button id="guests"></button><button id="development"></button></div></div>
<label><span class="label" id="peerLabel"></span><select id="peer"></select></label>
<div id="side" role="group" aria-labelledby="seatLabel"><span class="label" id="seatLabel"></span>
<div class="tabs"><button id="both"></button><button id="opener"></button><button id="responder"></button></div></div>
</div>
<noscript>Enable JavaScript to explore this offline data. 请启用 JavaScript 查看本地结果。</noscript>
<section class="board" aria-labelledby="chartTitle">
<div aria-live="polite" aria-atomic="true">
<div id="current"></div>
<div class="rateGroup"><div id="rate"></div><div><strong id="metric"></strong><p id="frac"></p></div></div>
<p id="context"></p><p id="contrast"></p>
</div>
<div>
<div class="chartTitle"><h3 id="chartTitle"></h3><span id="chartTip"></span></div>
<div id="chart" role="group" aria-labelledby="chartTitle"></div>
</div>
</section>
<div class="scope"><p id="bound"></p><p id="scopeN"></p></div>
<div class="pair">
<section><div class="label" id="missLabel"></div><h2 id="missTitle"></h2><p id="missIntro"></p>
<div id="misses" class="totals"></div><p class="note" id="missNote"></p></section>
<section><div class="label" id="topLabel"></div><h2 id="topTitle"></h2><p id="topIntro"></p>
<div id="tops" class="totals"></div><p id="matched"></p></section>
</div>
<details><summary id="guide"></summary><dl id="methods"></dl><p id="order"></p></details>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const el=id=>document.getElementById(id);
const data=JSON.parse(el("data").textContent);
const seats=["opener","responder"];
const fmt=n=>n.toLocaleString("en-US");
const ratio=(n,d)=>(100*n/d).toFixed(2);
const fraction=(n,d)=>fmt(n)+" / "+fmt(d);
let group="guests",peer="",seat="both",strategy="transfer",zh,rows;
const t=(en,cn)=>zh?cn:en;
const set=(id,en,cn)=>el(id).textContent=t(en,cn);
const pressed=(id,value)=>el(id).setAttribute("aria-pressed",String(value));
function guide(){
  return {
    transfer:t("A plan fitted to four development partners, then frozen for three new rules. Unseen offer histories fall back to recall.",
      "先针对四个开发搭档制定策略，再固定策略与三个新搭档谈判。遇到策略表外的报价记录时采用 recall。"),
    refit:t("One plan optimized for this entire pool after seeing its rules. The current partner’s identity stays hidden.",
      "看过本组所有规则后，针对全组重新求出一套最优策略。对局时不知道当前搭档是哪一个。"),
    identified:t("A separate optimal plan for each known partner rule. The partner’s private ranking stays hidden.",
      "已知当前搭档的决策规则，分别求最优策略。对方的私人偏好仍然不可见。"),
    recall:t("Reconsider earlier offers. When acceptable incoming options tie, prefer the one received first.",
      "重新考虑先前收到的报价。多个可接受的来价并列时，优先考虑较早收到的选项。"),
    bridge:t("A fixed rule that uses offer order, repetitions and remaining turns to decide when to accept or counter.",
      "一套固定规则，依据报价顺序、重复情况和剩余轮次，决定接受还是还价。")
  };
}
function aggregate(){
  const all=data[group], partners=peer?[peer]:Object.keys(all);
  const sides=seat==="both"?seats:[seat];
  const sums={};
  for(const key of partners)for(const side of sides){
    for(const [name,entry] of Object.entries(all[key][side])){
      const row=sums[name]||(sums[name]={});
      for(const [field,value] of Object.entries(entry))row[field]=(row[field]||0)+value;
    }
  }
  return sums;
}
const bar=(n,d)=>'<span class="bar" aria-hidden="true"><i style="width:'+(100*n/d)+'%"></i></span>';
function breakdown(row,metrics){
  return metrics.map(([key,label])=>'<div class="value"><span>'+label+'</span><b>'+
    fmt(row[key])+' <small> · '+ratio(row[key],row.feasible)+'%</small></b></div>'+
    bar(row[key],row.feasible)).join("");
}
function difference(value,positive){
  const tone=value===0?"":value*positive>0?"gain":"loss";
  return '<strong class="'+tone+'">'+(value>0?"+":"")+fmt(value)+'</strong>';
}
function focusStrategy(name){
  strategy=name;
  const row=rows[name], n=row.feasible;
  for(const k of Object.keys(rows))pressed("policy-"+k,k===name);
  el("current").textContent=name;
  el("rate").innerHTML=ratio(row.efficient,n)+"<small>%</small>";
  set("metric","Efficient deals","有效成交");
  el("frac").textContent=fraction(row.efficient,n);
  el("context").textContent=guide()[name];
  const delta=difference(row.efficient-rows.recall.efficient,1);
  const exits=difference(rows.recall.deals-row.deals,-1);
  el("contrast").innerHTML=name==="recall"?"":t(
    "vs recall · efficient deals "+delta+" · no deal "+exits,
    "与 recall 相比　有效成交 "+delta+"　未成交 "+exits);
  const failed=fmt(n-row.efficient), deals=fmt(row.deals);
  set("missLabel",name+" · "+failed+" missed",name+" · "+failed+" 局未达标");
  set("missTitle","Where did it fall short?","哪些局未能有效成交？");
  set("missIntro",deals+" deals were reached. These three outcomes account for every feasible game without an efficient deal.",
    "共成交 "+deals+" 局。可行局中，未达成有效交易的情况分为以下三类。");
  el("misses").innerHTML=breakdown(row,[
    ["avoidable_walk",t("Avoidable exit","可避免的退出")],
    ["avoidable_timeout",t("Timeout","超时")],
    ["dominated",t("Dominated deal","被支配的成交")]
  ]);
  set("missNote","Each rate uses all "+fmt(n)+" feasible games. A deal is dominated if another common option helps someone without hurting the other.",
    "比例均以 "+fmt(n)+" 个可行局为分母。若另一个共同选项能让一方更满意，同时不让另一方变差，这笔交易就被支配。");
  set("topLabel",name+" · Preferences",name+" · 偏好");
  set("topTitle","Who got a top choice?","谁拿到了最优选项？");
  set("topIntro","For each side, count deals with its best mutually acceptable option, including ties. Rates use all feasible games and may overlap.",
    "在所有可行局中，分别统计双方拿到自己最优共同选项的比例。并列最优也算，两项可能重叠。");
  el("tops").innerHTML=breakdown(row,[
    ["own_top",t("Focal agent","所选代理")],
    ["peer_top",t("Partner","搭档")]
  ]);
  const gains=fmt(row.gained_vs_recall), losses=fmt(row.lost_vs_recall);
  if(name==="recall"){
    set("matched","Recall is the reference. Select another strategy to count how many games switched between success and failure.",
      "recall 是对照策略。选择其他策略可查看同一批对局中有多少从失败转为成功，又有多少从成功转为失败。");
  }else{
    set("matched","Against recall on the same games, "+name+" gained "+gains+" efficient deals and lost "+losses+" previously efficient outcomes.",
      "与 recall 对照，"+name+" 在相同对局中新增 "+gains+" 局有效成交，也有 "+losses+" 局原本有效、改用该策略后未达标。");
  }
}
function plot(){
  rows=aggregate();
  const buttons=Object.entries(rows).map(([name,r])=>{
    const button=document.createElement("button");
    button.id="policy-"+name;
    const rate=ratio(r.efficient,r.feasible)+"%";
    button.innerHTML="<span>"+name+"</span>"+bar(r.efficient,r.feasible)+"<b>"+rate+"</b>";
    const text=name+" · "+rate+" · "+fraction(r.efficient,r.feasible);
    button.title=text;
    button.setAttribute("aria-label",text);
    button.onclick=()=>focusStrategy(name);
    return button;
  });
  el("chart").replaceChildren(...buttons);
  const total=fmt(rows[strategy].feasible);
  set("scopeN",total+" feasible games",total+" 个可行局");
  if(peer){
    set("bound","Refit optimizes the pool total. A different rule can beat it for this partner. Identified knows the partner’s rule, never its preferences.",
      "refit 只保证全组合计最优，单个搭档上可能被其他策略超过。identified 知道搭档规则，但看不到对方偏好。");
  }else{
    set("bound","Refit is the ceiling for a shared plan across the pool. Identified also knows which rule it faces. Both lack the partner’s private ranking.",
      "refit 是共用策略在全组的上限。identified 还知道当前搭档采用的规则。两者都看不到对方的私人偏好。");
  }
  focusStrategy(strategy);
}
function draw(){
  zh=location.hash.toLowerCase()==="#zh";
  document.documentElement.lang=t("en","zh-Hans");
  el("lang").lang=t("zh-Hans","en");
  set("lang","中文","English");
  set("title","Unfamiliar partners","陌生搭档");
  document.title=el("title").textContent+" · PactLoopBench";
  if(group==="guests"){
    set("intro","Can two agents reach a good deal on their first encounter? Try a frozen strategy against three unfamiliar partner rules. Success means a deal within eight turns that cannot help one side further without hurting the other.",
      "两个代理初次合作，能谈出好结果吗？让固定策略面对三种陌生的搭档规则。成功要求在八步内成交，且没有其他共同选项能让一方受益而不损害另一方。");
  }else{
    set("intro","These four partner rules shaped the plan tested as transfer in the guest pool. Here it appears as refit. Success means an efficient deal within eight turns.",
      "这四种搭档规则用来制定策略。它在开发组称为 refit，固定后进入陌生组称为 transfer。成功要求在八步内达成有效交易。");
  }
  set("poolLabel","Pool","搭档组");
  set("peerLabel","Partner","搭档");
  set("seatLabel","Your seat","所选代理席位");
  set("guests","Guests","陌生组");
  set("development","Development","开发组");
  set("both","Both","双方轮换");
  set("opener","Opener","先手");
  set("responder","Responder","后手");
  for(const id of Object.keys(data))pressed(id,group===id);
  for(const id of ["both",...seats])pressed(id,seat===id);
  const keys=Object.keys(data[group]);
  el("peer").replaceChildren(new Option(t("All partners","所有搭档"),""),...keys.map(k=>new Option(k,k)));
  el("peer").value=peer;
  set("chartTitle","Efficient deals","有效成交率");
  set("chartTip","Select a strategy","点击策略查看详情");
  set("guide","How strategies and ceilings work","策略与上限如何计算");
  el("methods").innerHTML=Object.entries(guide()).map(([key,description])=>"<dt>"+key+"</dt><dd>"+description+"</dd>").join("");
  set("order","The exact search maximizes efficient deals first. It breaks ties by more deals, more top choices for the focal agent, more for the partner, then fewer actions. Each partner and ranking pair carries equal weight.",
    "精确搜索首先最大化有效成交数。若相同，依次优先比较成交数、所选代理拿到最优的次数、搭档拿到最优的次数，最后选动作次数较少的策略。搭档和偏好配对均等权。");
  set("limits","Four options, 149 possible rankings per side. Of 22,201 ordered pairs per partner and seat, 21,959 have a common option. All rates use these feasible games. These are deterministic simulations of rules, with no people or language models.",
    "共有四个选项，每方 149 种偏好排序。每个搭档和席位有 22,201 对排序，其中 21,959 对有共同选项。所有比例以这些可行局为分母。这些是确定性规则模拟，没有真人或语言模型参与。");
  el("limits").textContent+=t(" Source file "," 数据文件 ")+"results/strangers.json";
  plot();
}
for(const id of Object.keys(data))el(id).onclick=()=>{
  if(group===id)return;
  group=id;
  peer="";
  strategy=id==="guests"?"transfer":"refit";
  draw();
};
for(const id of ["both",...seats])el(id).onclick=()=>{
  seat=id;
  for(const name of ["both",...seats])pressed(name,name===seat);
  plot();
};
el("peer").onchange=()=>{peer=el("peer").value;plot()};
el("lang").onclick=()=>{location.hash=t("zh","en")};
window.addEventListener("hashchange",draw);
draw();
</script>
</body>
</html>
"""


def render(report):
    data = json.dumps(collect(report), separators=(",", ":")).replace("<", r"\u003c")
    source = json.dumps(report, sort_keys=True, allow_nan=False).encode()
    return (
        PAGE.replace("{{HASH}}", sha256(source).hexdigest())
        .replace("{{DATA}}", data)
        .encode("utf-8")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Verify scores and compare the saved page"
    )
    args = parser.parse_args()
    page = render(json.loads(SOURCE.read_bytes()))
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error("Run python -m examples.build_strangers to refresh strangers.html")
        print("Verified strata, totals, ceilings and strangers.html.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote strangers.html")


if __name__ == "__main__":
    main()
