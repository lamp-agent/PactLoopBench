"""Rebuild the public loss casebook from the three guest cross-play replays."""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path

from pactloop import ordinal, response
from pactloop.data import IDS, digest, require

from . import guarantees as promises
from . import strangers as trial
from .duel import checksum

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "casebook.html"
PARTNERS = ("aspiration", "early_settlement", "balanced_concessions")
POLICIES = ("recall", "transfer", "both")
TRANSFER_OWNER, BOTH_OWNER, BOTH_PEER, LOST = 1, 2, 4, 8


def strategies(types, audit, cross):
    """Fit on the development population before loading any guest callback."""
    plans, predictions = promises.fit(trial.KNOWN.values(), types)
    plans["transfer"], _ = response.compile_response(trial.KNOWN.values(), types)
    hashes = {key: trial.fingerprint(plan) for key, plan in plans.items()}
    require(hashes == audit["policy_sha256"], "Unexpected fitted policy")
    require(
        hashes["transfer"] == cross["development"]["refit_sha256"]
        and list(predictions["both"]) == audit["development"]["both"]["vector"]
        and audit["development"]["both"]["totals"]["either_worse"] == 0,
        "Unexpected development results",
    )
    return (
        ordinal.recall,
        response.response(plans["transfer"]),
        response.response(plans["both"]),
    )


def payoffs(own, peer, trace):
    choice = promises.outcome(trace)
    return promises.value(own, choice), promises.value(peer, choice)


def flags(before, transfer, both):
    """Overlapping sets. All losses use Recall as the reference."""
    return (
        TRANSFER_OWNER * (transfer[0] < before[0])
        | BOTH_OWNER * (both[0] < before[0])
        | BOTH_PEER * (both[1] < before[1])
        | LOST * (transfer[0] == 0 < before[0])
    )


def digits(profile):
    return "".join(map(str, profile))


def checked_trace(actor, peer, seat, own, other):
    fast = promises.replay(actor, seat, own, other, peer)
    players = (peer, actor) if seat else (actor, peer)
    types = (other, own) if seat else (own, other)
    trace = trial._engine_game(players, types)
    require(trace == fast, "Cached and engine transcripts differ")
    return trace


def tally(counts, old, new, old_ok, new_ok):
    a, b = new[0] - old[0], new[1] - old[1]
    counts["owner_better"] += a > 0
    counts["owner_worse"] += a < 0
    counts["peer_better"] += b > 0
    counts["peer_worse"] += b < 0
    counts["either_worse"] += min(a, b) < 0
    counts["lost_deal"] += old[0] > 0 and new[0] == 0
    counts["recovered_deal"] += old[0] == 0 < new[0]
    counts["gained_efficient"] += new_ok and not old_ok
    counts["lost_efficient"] += old_ok and not new_ok


def panel(types, actors, label, peer, seat, audit, cross):
    """Check one partner and seat against both public reports, including exits."""
    role = trial.NAMES[seat]
    histories = {k: [] for k in POLICIES}
    counts = {k: Counter() for k in POLICIES[1:]}
    scores = {k: [0] * 5 for k in POLICIES}
    lost = dict.fromkeys(POLICIES[1:])
    cases = []
    feasible = 0
    for own, other in product(types, repeat=2):
        traces = [checked_trace(a, peer, seat, own, other) for a in actors]
        ranks = [payoffs(own, other, h) for h in traces]
        prizes = trial._prizes(own, other)
        feasible += bool(prizes)
        require(bool(ranks[0][0]) == bool(prizes), "Expected Recall to close if feasible")
        efficient = []
        for k, h in zip(POLICIES, traces, strict=True):
            histories[k].append(h)
            choice = promises.outcome(h)
            efficient_hit, owner_top, peer_top = prizes.get(choice, (False,) * 3)
            efficient.append(efficient_hit)
            scores[k][0] += efficient_hit
            scores[k][1] += choice in prizes
            scores[k][2] += owner_top
            scores[k][3] += peer_top
            scores[k][4] -= len(h)
        for i, key in enumerate(POLICIES[1:], 1):
            tally(counts[key], ranks[0], ranks[i], efficient[0], efficient[i])
            if ranks[0][0] and not ranks[i][0] and lost[key] is None:
                lost[key] = dict(
                    own=list(own), other=list(other), recall=traces[0], candidate=traces[i]
                )
        mask = flags(*ranks)
        if mask:
            frontier = "".join(k for k in IDS if k in prizes and prizes[k][0])
            cases.append([label, seat, digits(own), digits(other), *traces, frontier, mask])

    for key in POLICIES[:2]:
        cell = cross["guests"]["by_peer"][label][role][key]
        require(
            feasible == cell["feasible"] == 21959
            and digest(histories[key]) == cell["histories_sha256"]
            and tuple(scores[key]) == trial.vector(cell),
            f"Cross-play mismatch for {label} / {role} / {key}",
        )
    for key in POLICIES[1:]:
        expected = audit["guests"][key]["by_partner"][label][role]
        actual = dict(counts[key], efficient=scores[key][0], lost_example=lost[key])
        require(actual == expected, f"Rank changes differ for {label} / {role} / {key}")
    return cases, feasible, scores, counts


def check_selection(cases):
    """Check overlaps and the specific rank and offer claims shown to readers."""
    keys = {tuple(row[:4]) for row in cases}
    require(len(keys) == len(cases) == 13117, "Unexpected casebook size")
    require(
        Counter(row[8] for row in cases) == {1: 12596, 3: 36, 4: 425, 9: 60},
        "Loss group membership changed",
    )
    extra = Counter()
    lost = Counter()
    for label, seat, a, b, old, transfer, both, frontier, mask in cases:
        x, y = tuple(map(int, a)), tuple(map(int, b))
        u, v, w = (payoffs(x, y, h) for h in (old, transfer, both))
        require(mask == flags(u, v, w), "Loss flag differs from ranks")
        if mask & BOTH_OWNER:
            require(
                label == "balanced_concessions"
                and seat == 0
                and transfer == both
                and (u[0], w[0]) == (2, 1)
                and w[1] > u[1]
                and old[:2] == both[:2]
                and old[2] != both[2]
                and old[-2] in frontier
                and both[-2] in frontier,
                "Unexpected residual loss for the principal",
            )
        if mask & BOTH_PEER and v[1] >= u[1]:
            require(
                u[0] == v[0] == w[0] and both[-2] not in frontier,
                "Unexpected new loss for the partner",
            )
            extra[label, seat] += 1
        if mask & LOST:
            require(
                transfer.endswith("-")
                and len(transfer) == 8
                and promises.outcome(both) == promises.outcome(old)
                and w == u
                and w[0] > 0,
                "Unexpected exit or restored agreement",
            )
            lost[label, seat] += 1
    require(
        extra == {("early_settlement", 0): 12, ("early_settlement", 1): 8},
        "Unexpected new partner losses",
    )
    require(lost == {(name, 0): 20 for name in PARTNERS}, "Lost deals changed")


def collect():
    audit = json.loads((ROOT / "results/guarantees.json").read_bytes())
    cross = json.loads((ROOT / "results/strangers.json").read_bytes())
    types = ordinal.profiles()
    require(len(types) == 149, "Unexpected ordinal population")
    actors = strategies(types, audit, cross)
    require(
        checksum(Path(__file__).with_name("guests.py"))
        == trial.SEALED
        == cross["guest_code_sha256"],
        "Guest code differs from the commitment",
    )
    from .guests import GUESTS

    require(set(GUESTS) == set(PARTNERS), "Unexpected guest pool")
    cases = []
    feasible = 0
    totals = {key: Counter() for key in POLICIES[1:]}
    vectors = {key: [] for key in POLICIES[1:]}
    for name, seat in product(PARTNERS, range(2)):
        rows, n, scores, counts = panel(
            types, actors, name, GUESTS[name], seat, audit, cross
        )
        cases.extend(rows)
        feasible += n
        for key in totals:
            totals[key].update(counts[key])
            vectors[key].append(scores[key])
    for key, counts in totals.items():
        expected = audit["guests"][key]
        require(
            dict(counts) == expected["totals"]
            and list(response.add(vectors[key])) == expected["vector"],
            f"Aggregate mismatch for {key}",
        )
    require(feasible == 131754, "Wrong number of feasible games")
    check_selection(cases)
    return cases


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<link rel="icon" href="data:,">
<title>PactLoopBench · Casebook</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0a6a5b;--sub:#506763;--line:#cad6cf;--light:#e1eee5;--mint:#b4edcd;--orange:#ffb089;--rust:#a33d1d;--sand:#f5ebd9}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header,main,footer{width:min(92%,1110px);margin:auto}
header,.brand,.row,.legend,.stepper,.summary,.bar,.outcomes,.trace,.tools,.compare{display:flex;align-items:center;gap:10px}
header,.row,.summary,.tools,.bar{justify-content:space-between}
header{padding:15px 0;border-bottom:1px solid var(--line)}
.brand{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:7px}
#edition{border-left:1px solid var(--line);padding-left:14px;margin-left:7px;font-size:14px;font-weight:530;color:var(--sub);letter-spacing:0}
h1,h2,h3,p,dl,dd{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.18;letter-spacing:-.03em;font-weight:520;text-wrap:balance}
h1{font-size:clamp(36px,4.7vw,58px);margin:23px 0 8px}
h2{font-size:clamp(25px,3vw,32px)}
:lang(zh) h1,:lang(zh) h2{font-weight:700;letter-spacing:.01em}
h3{font-size:18px;line-height:1.35}
p,dd{color:var(--sub)}
button,select,input{border:1px solid #abc0b5;min-width:0;min-height:42px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:600;padding:6px 12px}
button,select,summary{cursor:pointer}
button:enabled:hover,select:hover{border-color:var(--teal)}
button:disabled{opacity:.46;cursor:default}
:focus-visible{outline:3px solid #c2602b;outline-offset:3px}
#lang{min-height:36px}
#intro{max-width:930px;line-height:1.65}
#tabs{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:19px}
#tabs button{text-align:left;font-size:15px;line-height:1.3;padding:13px 17px}
#tabs small{display:block;font-size:13px;font-weight:580}
#tabs b{display:block;font-size:32px;font-weight:650;letter-spacing:-.045em;margin:1px 0 3px}
#tabs [aria-pressed=true],.compare [aria-pressed=true],#all[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:white}
#tabs [aria-pressed=true] b{color:var(--mint)}
.scope{font-size:13px;padding:9px 0 14px;gap:16px}
.scope button{flex:none;font-size:13px;min-height:35px}
#insight{color:var(--ink);font-size:15px;font-weight:560;margin-bottom:15px}
#subsetWrap{display:block;margin-bottom:14px}
#subset{max-width:100%}
.sheet{padding:19px 23px;border:1px solid var(--line);border-radius:12px;background:#fffefa}
.tools,.stepper,.legend,.trace,.summary{flex-wrap:wrap}
.filters{display:flex;flex-wrap:wrap;gap:10px}
select{max-width:100%;background:#fffefa}
.stepper{gap:7px}
.stepper input{width:73px;text-align:center;padding-inline:4px}
.stepper output{font-size:14px;color:var(--sub)}
.kicker{color:var(--teal);font-size:13px;font-weight:680}
.summary{margin:17px 0 15px;padding-top:17px;border-top:1px solid var(--line);gap:12px}
.compare{gap:5px}
.compare button{font-size:13px;min-height:35px;padding:5px 11px}
.compare span{font-size:13px;color:var(--sub);margin-right:2px}
#meaning{background:#e8f1e9;border-left:3px solid #347561;padding:11px 16px;margin-bottom:20px}
#meaning strong{font-size:17px;font-weight:680}
#meaning p{color:#355450;margin-top:3px;font-size:14px;line-height:1.65}
.layout{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,5fr);gap:4%}
.note,.legend{font-size:13px;color:var(--sub);line-height:1.65}
.legend{gap:6px 15px;margin:7px 0 12px}
.legend span{display:inline-flex;align-items:center;gap:5px}
.legend i{display:inline-block;height:13px;width:13px;border-radius:3px;border:1px solid transparent}
table{border-collapse:collapse;width:100%;text-align:center;font-size:15px;margin:8px 0 13px}
td,th{padding:7px 2px;border-bottom:1px solid var(--line)}
th{font-weight:610}
thead th{font-size:13px;color:var(--sub)}
th:first-child{text-align:left}
td:last-child{font-size:14px;color:var(--teal);font-weight:720}
.arrow{color:var(--sub)}
.trace{gap:5px;margin-top:5px}
.path{padding:10px 0;border-top:1px solid var(--line)}
.path:last-child{padding-bottom:0}
.bar{gap:10px;font-size:14px;flex-wrap:wrap}
.bar b{font-size:15px}
.outcomes{gap:14px;font-size:14px}
.own{color:#13574c;background:#d8efe4;border-color:#b0d8c5}
.theirs{background:var(--sand);color:#624f34;border-color:#e6d4b7}
.token{display:inline-flex;min-width:32px;height:32px;align-items:center;justify-content:center;border-radius:5px;border-width:1px;border-style:solid;font-size:15px;font-weight:680;padding:0 7px}
.token.mine{border-bottom:3px solid #499584}
.legend i.mark,.token.mark{box-shadow:0 0 0 2px #bd572c}
.outcome{font-weight:740;font-size:15px;white-space:nowrap;margin-left:4px}
.lower{color:var(--rust);font-weight:730}
.higher{color:var(--teal);font-weight:730}
#none{padding:32px 12px;text-align:center}
#none button{margin-top:12px}
#rankInfo{margin-top:5px}
#method{padding:24px 0 12px}
#scope{margin-bottom:13px;font-size:14px}
details{border-top:1px solid var(--line);padding:13px 0}
summary{font-size:15px;font-weight:660}
dl{display:grid;grid-template-columns:115px 1fr;gap:9px 14px;margin:15px 0;font-size:14px}
dt{font-weight:670}
footer{padding:14px 0 36px;border-top:1px solid var(--line)}
footer p{font-size:14px}
@media(max-width:910px){
#tabs button{padding:12px}
.sheet{padding:15px}
.tools button,select{padding-inline:8px}
.layout{grid-template-columns:minmax(0,4fr) minmax(0,6fr);gap:3%}
.stepper{gap:5px}
.stepper input{width:61px}
}
@media(max-width:760px){
.layout{grid-template-columns:minmax(0,1fr);gap:18px}
.tools{display:grid;grid-template-columns:minmax(0,1fr)}
.filters{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr)}
.stepper{justify-content:space-between;gap:6px}
.stepper input{width:78px}
.stepper button{flex:1;max-width:145px}
.tools select{width:100%}
#tabs{grid-template-columns:1fr 1fr;gap:8px}
#tabs button{padding:10px 12px;font-size:14px}
#tabs b{font-size:26px}
.scope{gap:6px}
.scope button{padding-inline:7px}
#intro,#insight{font-size:14px}
#meaning{padding:11px}
}
@media(max-width:500px){
header{padding:10px 0}
.brand{font-size:17px}
#edition{margin-left:1px;padding-left:8px;font-size:12px}
h1{margin:17px 0 7px}
#tabs{margin-top:13px}
#tabs button{font-size:13px}
#tabs small{font-size:12px}
.sheet{padding:12px}
.scope{align-items:flex-start;flex-wrap:wrap;font-size:12px}
.scope button{font-size:12px}
.filters{gap:5px}
.filters select,.stepper button,.stepper output{font-size:13px}
.filters select{padding-inline:4px}
.stepper input{width:57px;font-size:14px}
.summary{margin-top:13px;padding-top:13px}
.compare button{font-size:13px;min-height:39px}
#meaning strong{font-size:15px}
.bar{gap:4px 9px}
.outcomes{font-size:13px;gap:10px}
.token{min-width:26px;height:30px;font-size:13px;padding-inline:5px}
.trace{gap:5px}
dl{grid-template-columns:1fr;gap:3px}
dt{margin-top:7px}
}
@media(max-width:365px){
#edition{display:none}
.filters{grid-template-columns:minmax(0,1fr)}
.stepper button{padding-inline:4px}
.stepper input{width:50px}
}
</style>
</head>
<body>
<header>
<div class="brand"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench<span id="edition"></span></div>
<button id="lang" lang="zh-Hans">中文</button>
</header>
<main>
<h1 id="title"></h1><p id="intro"></p>
<noscript>Enable JavaScript for the offline casebook. 请启用 JavaScript 查看本地案例册。</noscript>
<div id="tabs" role="group"><button id="g0"></button><button id="g1"></button><button id="g2"></button><button id="g3"></button></div>
<div class="row scope"><p id="overlap"></p><button id="all"></button></div>
<p id="insight" aria-live="polite"></p>
<label id="subsetWrap" hidden><select id="subset"></select></label>
<article class="sheet">
<div class="tools">
<div class="filters"><select id="partner"></select><select id="seat"></select></div>
<div class="stepper"><button id="prev"></button><input id="index" type="number" inputmode="numeric" min="1" step="1" value="1"><output id="count" for="index"></output><button id="next"></button></div>
</div>
<div id="none" hidden><p id="empty" role="status"></p><button id="reset"></button></div>
<div id="body">
<div class="summary">
<div><div id="number" class="kicker"></div><h2 id="meta"></h2></div>
<div class="compare" role="group" aria-labelledby="versus"><span id="versus"></span><button id="raw">Transfer</button><button id="guard">Both</button></div>
</div>
<div id="meaning" aria-live="polite" aria-atomic="true"></div>
<div class="layout">
<section>
<h3 id="prefs"></h3>
<table aria-labelledby="prefs"><thead id="head"></thead><tbody id="rank"></tbody></table>
<p id="rankInfo" class="note"></p>
</section>
<section>
<h3 id="history"></h3>
<div id="legend" class="legend"></div>
<div id="paths"></div>
</section>
</div>
</div>
</article>
<div id="method"><p id="scope"></p><details><summary id="how"></summary><dl id="policies"></dl><p class="note" id="origin"></p></details></div>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const el=id=>document.getElementById(id);
const records=JSON.parse(el("data").textContent);
const fmt=x=>x.toLocaleString("en-US");
const t=(en,cn)=>zh?cn:en;
const set=(id,en,cn)=>el(id).textContent=t(en,cn);
const attr=(id,name,v)=>el(id).setAttribute(name,String(v));
const label=(id,en,cn)=>attr(id,"aria-label",t(en,cn));
const press=(id,v)=>attr(id,"aria-pressed",v);
const strategies=["Recall","Transfer","Both"];
const partners={
  aspiration:["Aspiration","争取首选"],
  early_settlement:["Early settlement","尽快成交"],
  balanced_concessions:["Balanced concessions","权衡让步"]
};
const nameOf=id=>partners[id][zh?1:0];
const result=h=>h.endsWith("+")?h[h.length-2]:"";
const value=(h,ranks)=>result(h)?Number(ranks["abcd".indexOf(result(h))]):0;
const newLoss=r=>Boolean(r[8]&4)&&value(r[5],r[3])>=value(r[4],r[3]);
const categories=[1,2,4,8];
const counts=categories.map(bit=>records.filter(r=>r[8]&bit).length);
let zh,group=1,focus=2,subset="",partner="",seat="",items=[],pos=0,automatic=true;
function titles(){
  return t(
    ["Principal worse off","Principal worse off","Partner worse off","Agreement lost"],
    ["委托人受损","委托人受损","对方受损","失去协议"]);
}
function groupNote(){
  if(group===2&&subset==="new")return t(
    "All 20 new partner losses involve Early settlement. Our agent opened 12 times and responded 8 times. The principal’s rank stayed the same under all three strategies. Another feasible option could improve the partner’s result without hurting the principal.",
    "新增的 20 局都遇到尽快成交，我方先手 12 局、后手 8 局。委托人在三种策略下的等级始终相同。每局都有其他可行选项能让对方变好，同时不让委托人变差。");
  if(group===2&&subset==="prior")return t(
    "In these 405 games the partner received a lower rank than under Recall with both Transfer and Both. The two strategies need not produce the same sequence of offers.",
    "在这 405 局中，与 Recall 相比，Transfer 和 Both 都让对方拿到更低的等级。两种策略的报价过程不一定相同。");
  return t([
    "Transfer lowered the principal’s rank in 12,692 games, including 60 in which a deal fell through. Both avoided all but 36 of these rank losses.",
    "All 36 losses also occurred under Transfer. Both strategies took the same actions. The principal opened against Balanced concessions and fell from rank 2 to 1, even though both deals were efficient.",
    "Of the 425 partner losses under Both, 405 also occurred under Transfer. The other 20 arose only under Both, all against Early settlement. None overlap the 36 principal losses under Both.",
    "Transfer lost 20 deals per guest. Our agent opened and the partner exited on turn 8 in all 60 games. Both restored the original agreement every time.",
    "This view combines all four groups. A game appears once even when it belongs to several groups. Switch the comparison inside any case."
  ],[
    "Transfer 让委托人在 12,692 局中拿到更低等级，其中 60 局失去了原来的协议。改用 Both 后，委托人仍有 36 局受损。",
    "这 36 局在 Transfer 下也受损。两种策略的动作完全相同，都是我方先手，搭档采用权衡让步。委托人从第 2 级降到第 1 级，改动前后的协议却都有效。",
    "Both 下对方受损的 425 局中，405 局在 Transfer 下也受损，另有 20 局只在 Both 下受损，搭档均为尽快成交。这 425 局与 Both 下委托人受损的 36 局没有重叠。",
    "Transfer 面对每种搭档都失去了 20 笔协议。这 60 局均由我方先手，对方在第 8 步退出。改用 Both 后，每局都重新达成了 Recall 下的原协议。",
    "这里合并了四组案例，即使一局属于多组也只出现一次。可以在任一案例内切换对照策略。"
  ])[group];
}
function displayOptions(id,entries,selected){
  el(id).replaceChildren(...entries.map(([key,text])=>new Option(text,key)));
  el(id).value=selected;
}
function action(c){
  if(c==="+")return t("Accept","接受");
  if(c==="-")return t("Exit","退出");
  return c.toUpperCase();
}
function describeMove(c){
  if(c==="+")return t("accepts","接受当前报价");
  if(c==="-")return t("exits","退出");
  return t("offers ","提议 ")+c.toUpperCase();
}
function outcome(h){
  return result(h).toUpperCase()||t("No deal","未成交");
}
function marked(rank,old){
  const cls=rank<old?"lower":rank>old?"higher":"";
  const arrow=rank<old?"↓":rank>old?"↑":"";
  return '<span class="'+cls+'">'+rank+arrow+'</span>';
}
function rankLine(row){
  const [, ,a,b, , , ,efficient]=row;
  el("rank").innerHTML=[..."abcd"].map((k,i)=>
    '<tr><th scope="row">'+k.toUpperCase()+'</th><td>'+(Number(a[i])||"—")+'</td><td>'+(Number(b[i])||"—")+
    '</td><td>'+(efficient.includes(k)?t("Yes","是"):"—")+'</td></tr>').join("");
}
function paths(row,first){
  const [,side,a,b,ref]=row;
  el("paths").innerHTML=row.slice(4,7).map((h,i)=>{
    const values=t(["Principal","Partner"],["委托人","对方"]);
    const ranks=[a,b].map((r,j)=>'<span>'+values[j]+' '+marked(value(h,r),value(ref,r))+'</span>').join("");
    const trace=[...h].map((c,k)=>{
      const own=k%2===side, outline=k===first&&(i===focus||i===0);
      const speaker=own?t("Our agent","我方"):t("Partner","对方");
      const title=(k+1)+" · "+speaker+" "+describeMove(c);
      return '<span role="img" aria-label="'+title+'" title="'+title+'" class="token '+(own?"own mine":"theirs")+
        (outline?" mark":"")+'">'+action(c)+'</span>';
    }).join("");
    return '<div class="path"><div class="bar"><b>'+strategies[i]+'</b><span class="outcomes">'+ranks+'</span></div>'+
      '<div class="trace">'+trace+'<span class="outcome">→ '+outcome(h)+'</span></div></div>';
  }).join("");
}
function explain(row,first){
  const [, ,a,b,old, ,both,frontier]=row;
  const h=row[4+focus], strategy=strategies[focus];
  const x=value(old,a), y=value(old,b), u=value(h,a), v=value(h,b);
  const ranks=t("Principal ","委托人 ")+x+" → "+u+"　·　"+t("Partner ","对方 ")+y+" → "+v;
  let text="";
  if(first<0){
    text=t(strategy+" follows the same path as Recall. ",strategy+" 与 Recall 的动作完全相同。");
  }else{
    text=t("On turn "+(first+1)+", Recall "+describeMove(old[first])+" and "+strategy+" "+describeMove(h[first])+". ",
      "第 "+(first+1)+" 步，Recall "+describeMove(old[first])+"，"+strategy+" "+describeMove(h[first])+"。");
  }
  if(!result(h)){
    const end=h.endsWith("-")?t("One side exits","一方退出"):t("Time runs out","谈判超时");
    text+=t(end+" on turn "+h.length+". Recall reached "+outcome(old)+" and Both restored "+outcome(both)+".",
      "第 "+h.length+" 步"+end+"。Recall 达成了 "+outcome(old)+"，Both 则让双方重新就 "+outcome(both)+" 成交。");
  }else if(frontier.includes(result(h))){
    if(result(old)!==result(h)){
      text+=t("The deal changes from "+outcome(old)+" to "+outcome(h)+". ","成交从 "+outcome(old)+" 改为 "+outcome(h)+"。");
    }
    if((x-u)*(y-v)<0&&frontier.includes(result(old))){
      text+=t("Each side prefers a different deal. Both deals are Pareto efficient.",
        "双方各自偏爱不同的方案。两笔协议都具有帕累托效率。");
    }else{
      text+=t(outcome(h)+" is Pareto efficient.",outcome(h)+" 是帕累托有效方案。");
    }
  }else{
    const better=[...frontier].find(c=>{
      const i="abcd".indexOf(c);
      return +a[i]>=u&&+b[i]>=v&&(+a[i]>u||+b[i]>v);
    });
    const i="abcd".indexOf(better);
    text+=t("The deal "+outcome(h)+" is dominated. "+better.toUpperCase()+" would give the principal rank "+a[i]+" and the partner rank "+b[i]+", improving at least one rank without lowering the other.",
      "成交方案 "+outcome(h)+" 被 "+better.toUpperCase()+" 支配。选后者，委托人可得第 "+a[i]+" 级，对方可得第 "+b[i]+" 级，至少一方变好，另一方不会变差。");
  }
  if(focus===2&&newLoss(row)){
    text+=t(" Transfer did not lower the partner’s rank here.","本局 Transfer 并未降低对方等级。");
  }
  el("meaning").innerHTML="<strong>"+ranks+"</strong><p>"+text+"</p>";
}
function display(index){
  const n=items.length;
  pos=Math.max(0,Math.min(n-1,Number.isFinite(index)?Math.floor(index):0));
  el("prev").disabled=pos===0;
  el("next").disabled=pos>=n-1;
  el("index").disabled=!n;
  el("index").value=n?pos+1:"";
  el("index").max=Math.max(n,1);
  el("count").textContent="/ "+fmt(n);
  el("body").hidden=!n;
  el("none").hidden=!!n;
  if(!n)return;
  const key=items[pos], row=records[key];
  const [guest,side,,,old]=row;
  if(group===4&&automatic)focus=row[8]&6?2:1;
  press("raw",focus===1);
  press("guard",focus===2);
  set("number","Case ID "+(key+1)+" · "+nameOf(guest),"案例编号 "+(key+1)+" · "+nameOf(guest));
  const who=side?t("Partner opens","对方先手"):t("Our agent opens","我方先手");
  el("meta").textContent=who;
  const current=row[4+focus];
  const first=[...old].findIndex((c,i)=>current[i]!==c);
  rankLine(row);
  paths(row,first);
  explain(row,first);
}
function matches(record){
  if(group!==4&&!(record[8]&categories[group]))return false;
  if(partner&&record[0]!==partner)return false;
  if(seat!==""&&Number(seat)!==record[1])return false;
  if(group===2&&subset)return newLoss(record)===(subset==="new");
  return true;
}
function selectGroup(keepPosition=false){
  categories.forEach((_,i)=>press("g"+i,i===group));
  press("all",group===4);
  el("subsetWrap").hidden=group!==2;
  el("insight").textContent=groupNote();
  items=[];
  records.forEach((r,i)=>{if(matches(r))items.push(i)});
  if(!keepPosition){
    automatic=true;
    focus=group===1||group===2?2:1;
  }
  display(keepPosition?pos:0);
}
function reset(){
  partner=seat=subset="";
  for(const key of ["partner","seat","subset"])el(key).value="";
  selectGroup();
}
function draw(){
  const hash=location.hash.toLowerCase();
  zh=hash==="#zh"||(hash!=="#en"&&navigator.language.toLowerCase().startsWith("zh"));
  document.documentElement.lang=t("en","zh-Hans");
  el("lang").lang=t("zh-Hans","en");
  set("lang","中文","English");
  set("edition","Casebook","案例册");
  set("title","Who gave ground?","谁让了一步？");
  document.title="PactLoopBench · "+el("title").textContent;
  set("intro","Keep both people’s preferences, the partner rule and the opening seat fixed. Change only our agent’s strategy. Which deals change, and who ends up worse off?",
    "两个人的偏好、搭档规则和先手都不变。只换我方代理的谈判策略，哪些协议会变，谁拿到了更差的结果？");
  label("tabs","Loss compared with Recall","选择相对 Recall 受损的案例");
  categories.forEach((_,i)=>{
    const policy=i===1||i===2?"Both":"Transfer";
    el("g"+i).innerHTML="<small>"+policy+"</small><b>"+fmt(counts[i])+"</b>"+titles()[i];
  });
  set("overlap","Four overlapping groups from 131,754 feasible games. All losses are measured against Recall.",
    "以 131,754 局可成交的谈判为分母。四组都与 Recall 比较，部分案例重叠。");
  set("all","All "+fmt(records.length)+" cases","全部 "+fmt(records.length)+" 局");
  label("partner","Partner rule","搭档规则");
  label("seat","Opening role","先手");
  label("index","Game within selection","跳转到筛选结果中的第几局");
  label("subset","Partner losses under Both","Both 下对方受损的子集");
  displayOptions("partner",[["",t("All partners","全部搭档")],...Object.keys(partners).map(k=>[k,nameOf(k)])],partner);
  displayOptions("seat",[["",t("Both seats","两个席位")],["0",t("We open","我方先手")],["1",t("They open","对方先手")]],seat);
  displayOptions("subset",[["",t("All 425 partner losses","全部 425 局对方受损")],["new",t("Only under Both · 20","仅 Both 下受损 · 20 局")],["prior",t("Also under Transfer · 405","Transfer 下也受损 · 405 局")]],subset);
  set("prev","Previous","上一局");
  set("next","Next","下一局");
  set("empty","No cases match these filters. Clear the partner, seat and subset to return to this group.",
    "没有符合当前条件的案例。清除搭档、席位和子集筛选，即可查看本组所有案例。");
  set("reset","Clear filters","清除筛选");
  set("versus","Compare with Recall","与 Recall 比较");
  set("prefs","Private preferences","双方的真实偏好");
  const heads=t(["Option","Principal","Partner","Efficient"],["选项","委托人","对方","有效协议"]);
  el("head").innerHTML="<tr>"+heads.map(v=>'<th scope="col">'+v+'</th>').join("")+"</tr>";
  set("rankInfo","Higher ranks are better within each column. A dash in a ranking means the option is forbidden. An efficient agreement cannot improve one side’s rank without lowering the other’s. No deal scores 0 for both.",
    "同一列中，等级越高越好。偏好列的横线表示未授权。若没有其他共同选项能让一方变好而另一方不变差，协议就是有效的。未成交时双方都记为 0。");
  set("history","Public actions and final ranks","公开动作与最终等级");
  el("legend").innerHTML=["own","theirs","mark"].map((cls,i)=>'<span><i class="'+cls+'"></i>'+
    t(["Our agent","Partner","First difference"],["我方","对方","首处分歧"])[i]+'</span>').join("");
  set("scope","The 13,117 cases are the union of the four groups above. They exclude games where only the partner lost rank under Transfer and no other filter applies. Arrows compare each person’s rank with Recall.",
    "案例册收录上面四组的并集，共 13,117 局。若只有对方在 Transfer 下受损且不满足其他筛选条件，该局不收录。箭头表示与 Recall 相比，同一人的等级如何变化。");
  set("how","What was fixed before the experiment?","哪些策略在盲测前就已确定？");
  const notesByPolicy=t([
    "The reference strategy can revisit earlier public offers.",
    "A plan fitted to four development partners and frozen before the guest rules were revealed. Unseen offer histories fall back to Recall.",
    "An exploratory change designed after seeing guest results. On every development game, each side gets at least its Recall rank. That promise need not hold for a new partner."
  ],[
    "对照策略，可以重新考虑对方先前的提案。",
    "针对四种开发搭档求出的策略，在揭晓盲测搭档之前固定。遇到策略表之外的报价记录时采用 Recall。",
    "看到盲测结果后设计的探索性策略。它只要求在开发搭档的每一局中，双方等级都不低于 Recall。遇到新搭档时，这项约束可能失效。"
  ]);
  el("policies").innerHTML=strategies.map((v,i)=>"<dt>"+v+"</dt><dd>"+notesByPolicy[i]+"</dd>").join("");
  set("origin","All three guest rules came from one AI author. The original test used an internal separation procedure. Both has no fresh blind test here. The simulator uses fixed rules and hidden rankings, with at most eight actions per game.",
    "三种盲测搭档规则由同一位 AI 作者编写。原测试采用内部隔离流程，Both 没有在这里接受新一轮独立盲测。模拟使用固定规则和私有排序，每局最多八个动作。");
  set("limits","Each of the 149 × 149 ranking pairs is replayed for three partners and both seats. We exclude 1,452 games with no common option. Ranks describe simulated preferences. They do not measure real people’s satisfaction.",
    "每方有 149 种偏好类型。每对排序都在三种搭档和两个席位下重放，排除没有共同选项的 1,452 局。等级只反映模拟偏好，不能用来衡量真人满意度。");
  selectGroup(true);
}
[...categories,0].forEach((_,i)=>{
  el(i===4?"all":"g"+i).onclick=()=>{group=i;reset()};
});
el("partner").onchange=()=>{partner=el("partner").value;selectGroup()};
el("seat").onchange=()=>{seat=el("seat").value;selectGroup()};
el("subset").onchange=()=>{subset=el("subset").value;selectGroup()};
el("reset").onclick=()=>{reset();el("partner").focus()};
el("prev").onclick=()=>display(pos-1);
el("next").onclick=()=>display(pos+1);
el("index").onchange=()=>display(el("index").value===""?pos:Number(el("index").value)-1);
el("index").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();el("index").onchange()}};
el("raw").onclick=()=>{automatic=false;focus=1;display(pos)};
el("guard").onclick=()=>{automatic=false;focus=2;display(pos)};
el("lang").onclick=()=>{location.hash=t("zh","en")};
window.addEventListener("hashchange",draw);
draw();
</script>
</body>
</html>
"""


def render(cases):
    payload = json.dumps(cases, separators=(",", ":"), allow_nan=False).replace(
        "<", r"\u003c"
    )
    return PAGE.replace("{{DATA}}", payload).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Replay and compare without writing"
    )
    args = parser.parse_args()
    page = render(collect())
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error("Run python -m examples.build_casebook to refresh casebook.html")
        print("Verified casebook.html against all 399,618 traces.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote casebook.html with 13,117 distinct cases.")


if __name__ == "__main__":
    main()
