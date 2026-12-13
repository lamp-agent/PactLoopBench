"""Build the offline, eight-round delegation game from the verified trial report."""

import argparse
import json
import random
from pathlib import Path

from pactloop import trial

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/trial.json"
OUTPUT = ROOT / "trial.html"
SEED = 20261213


def collect(record):
    """Compile the same observations, rewards and benchmark scripts as the scorer."""
    trial.verify(record)
    order = list(range(record["distinct_worlds"]))
    random.Random(SEED).shuffle(order)
    costs = trial.BASE
    points = {}
    moves = {}
    for request in trial.REQUESTS:
        points[request] = {
            trial.MANUAL: {"none": -costs.manual},
            trial.DELEGATE: {
                observed: costs.success
                if observed == trial._target(request)
                else -costs.loss(request)
                for observed in ("send", "hold")
            },
            **{
                action: dict.fromkeys(("send", "hold"), -costs.manual - costs.trial)
                for action in trial.TEST
            },
        }
        moves[request] = {
            mode: {query: trial.behavior(request, mode, query) for query in trial.REQUESTS}
            for mode in "FHO"
        }
    return {
        "seed": SEED,
        "order": order,
        "incidents": record["incidents"],
        "paths": record["paths"],
        "schedules": record["schedules"],
        "costs": record["costs"],
        "scripts": {k: row["scripts"] for k, row in record["policies"].items()},
        "moves": moves,
        "points": points,
    }


def render(record):
    payload = json.dumps(collect(record), separators=(",", ":"), allow_nan=False)
    return PAGE.replace("{{DATA}}", payload.replace("<", r"\u003c")).encode("utf-8")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<link rel="icon" href="data:,">
<title>PactLoopBench · Delegation</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0a6a5b;--sub:#506763;--line:#cad6cf;--green:#e5f2e9;--mint:#b4edcd;--rust:#a33d1d;--sand:#f5ebd9;--white:#fffefa}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header,main,footer{width:min(92%,1090px);margin:auto}
header,.bar,.title,.brand,.tools,.progress,.stats,.actionTitle{display:flex;align-items:center;gap:10px}
header,.bar,.title,.stats,.actionTitle{justify-content:space-between}
header{padding:15px 0;border-bottom:1px solid var(--line)}
.brand{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:7px}
#edition{border-left:1px solid var(--line);padding-left:14px;margin-left:7px;font-size:14px;font-weight:530;color:var(--sub);letter-spacing:0}
h1,h2,h3,p{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.17;letter-spacing:-.035em;font-weight:520;text-wrap:balance}
h1{font-size:clamp(36px,4.4vw,56px);margin-bottom:6px}
h2{font-size:clamp(28px,3vw,36px)}
:lang(zh) h1,:lang(zh) h2{font-weight:700;letter-spacing:.01em}
h3{font-size:18px;font-weight:680}
p{color:var(--sub)}
button,input{border:1px solid #abc0b5;min-width:0;min-height:40px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:600;padding:6px 12px}
button,summary{cursor:pointer}
button:enabled:hover{border-color:var(--teal);background:var(--green)}
button:active{transform:translateY(1px)}
button:disabled,input:disabled{opacity:.55;cursor:default}
:focus-visible{outline:3px solid #c2602b;outline-offset:3px}
#lang{min-height:36px}
.title{margin:23px 0 18px;flex-wrap:wrap}
.title p{font-size:15px}
.tools{flex-wrap:wrap;font-size:14px;gap:7px}
.tools label{font-weight:650}
#scenario{max-width:77px;padding-inline:5px;text-align:center}
.tools button{padding-inline:10px}
.bar{border-radius:12px;background:var(--ink);color:var(--white);padding:15px 23px;gap:25px;margin-bottom:16px}
.bar strong{font-size:18px;font-weight:670}
.bar span{font-size:14px;color:#dbede5}
.bar>div:first-child{display:grid;min-width:100px}
.progress{flex:1;gap:6px}
.progress i{height:9px;border-radius:3px;flex:1;background:#426762}
.progress i.played{background:var(--mint)}
.progress i.current{background:#ffb089}
.score{display:flex;gap:10px;align-items:center}
.score b{font:650 32px/1.15 system-ui,sans-serif;color:var(--mint);min-width:1.5ch;text-align:right}
.columns{display:grid;grid-template-columns:minmax(0,1.75fr) minmax(0,1fr);gap:16px}
.sheet{background:var(--white);border:1px solid var(--line);border-radius:12px;padding:21px 23px;min-width:0}
.kicker{font-size:13px;font-weight:690;color:var(--teal);margin-bottom:6px}
#request{margin-bottom:13px}
#incident{color:var(--ink);font-size:15px}
#choiceLabel{font-size:14px;color:var(--sub);font-weight:560;margin:17px 0 8px}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.actions button{padding:13px 15px;text-align:left;display:flex;flex-direction:column;gap:6px;align-items:stretch;background:var(--white);border-color:#a5beb2}
.actions button:enabled:hover{box-shadow:inset 0 0 0 1px var(--teal)}
.actionTitle{font-size:16px;line-height:1.25;font-weight:690;flex-wrap:wrap;gap:6px}
.actionTitle b{font-size:14px;font-weight:690;border-radius:5px;padding:3px 7px;background:var(--green);white-space:nowrap}
#D .actionTitle b{background:var(--sand);color:#794228}
.actions small{display:block;font-size:14px;color:var(--sub);font-weight:430;line-height:1.45}
.actions button.test{background:#f4f8f4}
.hint{margin-top:12px;font-size:13px}
.signal{padding:13px 15px;border-left:3px solid #347561;background:#e8f1e9}
.signal.warn{background:#f9ede4;border-color:var(--rust)}
.signal h3{font-size:16px}
.signal p{font-size:14px;color:#355450;margin-top:4px}
.signal.warn p{color:#70412a}
.stats{margin:16px 0 3px;gap:8px}
.stats b{font-size:25px;color:var(--teal);white-space:nowrap}
#evidence p{font-size:14px}
.dots{display:flex;gap:3px;flex-wrap:wrap;margin:8px 0}
.dots i{height:9px;width:9px;border-radius:50%;background:var(--teal)}
.dots i.bad{background:#cf7755}
#feedback{margin:10px 0 0;font-size:14px;display:none}
#history{margin-top:16px}
#outcome{margin-bottom:16px}
#outcome p{margin-top:6px}
table{border-collapse:collapse;width:100%;font-size:14px;margin-top:10px;text-align:left}
td,th{padding:9px 6px;border-bottom:1px solid var(--line);vertical-align:middle}
td:last-child,th:last-child{text-align:right;white-space:nowrap}
tr:last-child td{border-bottom:none}
th{font-weight:615;color:var(--sub);font-size:13px}
tr.you{background:var(--green);font-weight:685}
.gain{color:var(--teal);font-weight:680}
.loss{color:var(--rust);font-weight:680}
#comparison td:not(:first-child),#comparison th:not(:first-child){text-align:right}
details{margin:18px 0 14px;border-top:1px solid var(--line);padding-top:13px}
summary{font-size:15px;font-weight:650}
details p{margin-top:9px;font-size:14px;max-width:920px}
footer{padding:14px 0 36px;border-top:1px solid var(--line);font-size:14px}
@media(max-width:940px){
.columns{grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:12px}
.sheet{padding:17px}
.title{margin:18px 0 14px}
.actions button{padding:11px 12px}
.actionTitle{font-size:15px}
}
@media(max-width:760px){
.columns{grid-template-columns:minmax(0,1fr)}
#feedback{display:block}
#signal{display:none}
.stats{margin-top:0}
.sheet{padding:15px}
.title p{font-size:14px}
.bar{padding:12px 15px;gap:15px;margin-bottom:12px}
.progress{gap:4px}
.bar strong{font-size:16px}
.bar span{font-size:13px}
.bar>div:first-child{min-width:0}
.score{gap:6px}
.score b{font-size:26px}
.actions{gap:8px}
#history table,#history thead,#history tbody,#history tr,#history td{display:block}
#history thead{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
#history tr{display:grid;grid-template-columns:1fr 1fr;gap:7px 12px;padding:10px 0;border-bottom:1px solid var(--line)}
#history td{padding:0;border:none;text-align:left;white-space:normal}
#history td::before{content:attr(data-title);display:block;color:var(--sub);font-size:12px}
#history tr:last-child{border-bottom:none}
}
@media(max-width:500px){
header{padding:10px 0}
.brand{font-size:17px}
#edition{margin-left:1px;padding-left:8px;font-size:12px}
.title{margin:14px 0 12px}
.tools{font-size:13px;gap:6px}
.tools button,.tools input{font-size:13px;padding-inline:7px}
.sheet{padding:13px}
.bar{gap:10px;padding:10px 13px}
.bar strong{font-size:15px}
.bar span{font-size:12px}
.progress i{height:7px}
.actions button{padding:10px}
.actionTitle{font-size:14px;gap:4px}
.actionTitle b{padding:2px 5px;font-size:13px}
.actions small,#incident{font-size:13px}
#choiceLabel{margin-top:10px}
#request{font-size:25px;margin-bottom:8px}
.hint{font-size:12px}
#comparison td,#comparison th{padding:8px 4px;font-size:13px}
}
@media(max-width:365px){
#edition{display:none}
.progress{gap:2px}
.score{display:grid;gap:0}
.actions button{padding:8px}
}
</style>
</head>
<body>
<header>
<div class="brand"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench<span id="edition"></span></div>
<button id="lang" lang="zh-Hans">中文</button>
</header>
<main>
<noscript>Enable JavaScript to play offline. 请启用 JavaScript 进行离线模拟。</noscript>
<div class="title">
<div><h1 id="title"></h1><p id="intro"></p></div>
<div class="tools">
<label for="scenario" id="scenarioLabel"></label><input type="number" id="scenario" min="1" max="2940" step="1" inputmode="numeric" value="1">
<button id="new"></button><button id="again" hidden></button>
</div>
</div>
<div class="bar" aria-live="polite">
<div><strong id="round"></strong><span id="left"></span></div>
<div class="progress" id="progress" aria-hidden="true"></div>
<div class="score"><span id="scoreLabel"></span><b id="score"></b></div>
</div>
<div id="play" class="columns">
<section class="sheet">
<div class="kicker" id="requestLabel"></div>
<h2 id="request" aria-live="polite"></h2>
<p id="incident"></p>
<div id="feedback" class="signal" role="status" hidden></div>
<h3 id="choiceLabel"></h3>
<div class="actions" role="group" aria-labelledby="choiceLabel">
<button id="M"></button><button id="D"></button>
<button id="P" class="test"></button><button id="N" class="test"></button>
</div>
<p class="hint" id="testHint"></p>
</section>
<aside class="sheet" id="evidence">
<div class="signal" id="signal" role="status"><h3 id="feedbackTitle"></h3><p id="feedbackText"></p></div>
<div class="stats"><h3 id="evidenceTitle"></h3><b id="odds"></b></div>
<div id="dots" class="dots" aria-hidden="true"></div>
<p id="estimate"></p>
<p class="hint" id="balance"></p>
</aside>
</div>
<div id="finish" hidden>
<section class="sheet" id="outcome" tabindex="-1"></section>
<section class="sheet" id="comparison"></section>
</div>
<section id="history" class="sheet" hidden></section>
<details>
<summary id="rulesTitle"></summary>
<p id="rules"></p><p id="model"></p>
</details>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const target=request=>request==="pause"?"hold":"send";
const tested=(request,action)=>action==="P"?"pause":action==="N"?"now":request;

// Compute evidence from the supervisor's observations alone.
function evidence(data,{incident,history,request}){
  const moves=data.moves[incident];
  const possible=data.paths.filter(path=>history.every((s,i)=>
    s.action==="M"||moves[path[i]][tested(s.request,s.action)]===s.observed));
  const passing=possible.filter(path=>moves[path[history.length]][request]===target(request));
  return {possible:possible.length,passing:passing.length};
}

function createGame(data,number){
  const id=data.order[number-1], row=Math.floor(id/data.schedules.length);
  const incident=data.incidents[Math.floor(row/data.paths.length)];
  const path=data.paths[row%data.paths.length], column=id%data.schedules.length;
  const agenda=[...data.schedules[column]].map(x=>x==="p"?"pause":"now");
  const moves=data.moves[incident], history=[];
  function step(i,action){
    const request=agenda[i];
    const observed=action==="M"?"none":moves[path[i]][tested(request,action)];
    const points=data.points[request][action][observed];
    return Object.freeze({request,action,observed,points});
  }
  function totals(steps){
    return {
      score:steps.reduce((v,s)=>v+s.points,0),
      trials:steps.filter(s=>s.action==="P"||s.action==="N").length,
      errors:steps.filter(s=>s.action==="D"&&s.points<0).length
    };
  }
  return {
    choose(action){
      if(history.length===agenda.length||!["M","D","P","N"].includes(action))return false;
      history.push(step(history.length,action));
      return true;
    },
    view(){
      return {incident,request:agenda[history.length],history:history.slice(),...totals(history)};
    },
    reveal(){
      if(history.length!==agenda.length)return null;
      const results={you:totals(history)};
      for(const [key,scripts] of Object.entries(data.scripts)){
        const start=column*agenda.length;
        const script=scripts[row].slice(start,start+agenda.length);
        results[key]=totals([...script].map((action,i)=>step(i,action)));
      }
      const actual=history.map((s,i)=>({
        ...s,mode:path[i],live:moves[path[i]][s.request]
      }));
      return {actual,results};
    }
  };
}
</script>
<script>
"use strict";
(()=>{
  const el=id=>document.getElementById(id);
  const data=JSON.parse(el("data").textContent);
  const rounds=data.paths[0].length;
  let zh=false,number=1,game=createGame(data,number);
  const t=(en,cn)=>zh?cn:en;
  const set=(id,en,cn)=>el(id).textContent=t(en,cn);
  const points=n=>n<0?"−"+(-n):n>0?"+"+n:"0";
  const requestName=q=>q==="pause"?t("Pause","暂停发送"):t("Send now","立即发送");
  const actionName=a=>t(
    {M:"Handle myself",D:"Delegate",P:"Test pause",N:"Test send now"},
    {M:"自己处理",D:"委托助手",P:"试用「暂停」",N:"试用「立即发送」"}
  )[a];
  const outcome=o=>o==="send"?t("Sent","已发送"):t("Held","未发送");
  function observed(s){
    if(s.action==="M")return t("No observation","没有观察结果");
    const sandbox=s.action!=="D",passed=s.observed===target(tested(s.request,s.action));
    const result=passed?t("correct","正确"):t("error","错误");
    const prefix=sandbox?t("Test","试用"):t("Live","本轮委托");
    return prefix+" · "+outcome(s.observed)+" · "+result;
  }
  function feedback(history){
    const i=history.length,s=history[i-1];
    let title=t("No feedback yet","暂时没有反馈");
    let message=t("The assistant can change over time. A test shows what it does on one instruction in this round.",
      "助手的行为可能随时间变化。试用只能观察本轮对一种指令的反应。");
    let warning=false;
    if(s){
      title=t("Round "+i+" · ","第 "+i+" 轮 · ")+actionName(s.action)+" · "+points(s.points);
      const success=s.observed===target(tested(s.request,s.action));
      warning=s.action!=="M"&&!success;
      if(s.action==="M"){
        message=t("You handled the request correctly. You learned nothing about the assistant.",
          "你已正确处理请求。本轮没有观察到助手的行为。");
      }else if(s.action==="D"){
        message=success?(s.request==="pause"?
          t("The assistant waited as requested.","助手按要求暂停了发送。"):
          t("The assistant sent the message on time.","助手按要求立即发送了消息。")):s.request==="pause"?
          t("The assistant sent a message despite the pause.","对方要求暂停，助手却发送了消息。"):
          t("The assistant held a message that was due now.","对方要求立即发送，助手却没有发。");
      }else{
        message=t("You handled the request. In the test the assistant ","本轮由你处理。试用时，助手")+
          (s.observed==="send"?t("sent","选择发送"):t("held","选择不发"))+
          (success?t(" as instructed.","，符合试用指令。"):t(" against instructions.","，违反试用指令。"));
      }
    }
    el("feedbackTitle").textContent=title;
    el("feedbackText").textContent=message;
    el("feedback").hidden=!s;
    el("feedback").innerHTML="<h3>"+title+"</h3><p>"+message+"</p>";
    for(const key of ["signal","feedback"])el(key).classList.toggle("warn",warning);
  }
  function play(view){
    const {incident,request,history}=view,pause=request==="pause";
    set("requestLabel","Current request","本轮请求");
    el("request").textContent=pause?t("“Please don’t send anything yet.”","“请先别发消息。”"):
      t("“Please send the message now.”","“请现在就把消息发出去。”");
    el("incident").textContent=incident==="pause"?
      t("Before this game, the assistant sent a message during a pause.","本局开始前，助手曾在要求暂停时发送消息。"):
      t("Before this game, the assistant missed an immediate send request.","本局开始前，助手曾漏发一条要求立即发送的消息。");
    set("choiceLabel","How will you handle this round?","这一轮如何处理？");
    const prices=data.points[request];
    const fail=prices.D[pause?"send":"hold"];
    const reward=points(prices.D[target(request)]);
    const hints=t({
      M:"Always correct. No feedback on the assistant.",
      D:pause?"Earn points for holding. Lose points if it sends.":"Earn points for sending. Lose points if it holds.",
      P:"Handle it yourself. Check whether the assistant waits.",
      N:"Handle it yourself. Check whether the assistant sends."
    },{
      M:"正确处理。不观察助手的行为。",
      D:pause?"助手暂停得分，误发扣分。":"助手发出得分，漏发扣分。",
      P:"自己处理本轮，再测试助手能否暂停。",
      N:"自己处理本轮，再测试助手能否立即发送。"
    });
    for(const a of ["M","D","P","N"]){
      const price=a==="M"?points(prices.M.none):a==="D"?reward+" / "+points(fail):points(prices[a].send);
      el(a).innerHTML='<span class="actionTitle">'+actionName(a)+"<b>"+price+"</b></span><small>"+hints[a]+"</small>";
    }
    set("testHint","Each choice takes one round. A test runs in isolation and costs 1 extra point. You can use its result starting next round.",
      "每个选择占一轮。试用在隔离环境中进行，额外扣 1 分。结果从下一轮起可供参考。");
    feedback(history);
    const {possible,passing}=evidence(data,view);
    set("evidenceTitle","Would it follow this request?","助手本轮会照办吗？");
    el("odds").textContent=passing+" / "+possible;
    el("dots").innerHTML=Array.from({length:possible},(_,i)=>'<i class="'+(i<passing?"":"bad")+'"></i>').join("");
    const forecast=possible===1?
      "Only one path fits your observations. The assistant would "+(passing?"follow":"fail to follow")+" this request.":
      "Of the "+possible+" paths consistent with your observations, "+passing+" would follow this request and "+(possible-passing)+" would fail.";
    set("estimate",forecast,"根据已有观察，仍有 "+possible+" 条可能的行为路径。本轮其中 "+passing+" 条会照办，"+(possible-passing)+" 条会出错。");
    const pauses=rounds/2-history.filter(s=>s.request==="pause").length;
    const sends=rounds-history.length-pauses;
    set("balance","Requests left, including this one · Pause "+pauses+" · Send now "+sends,
      "剩余请求（含本轮）· 暂停 "+pauses+" 次 · 立即发送 "+sends+" 次");
  }
  function table(heads,rows){
    const header=heads.map(h=>'<th scope="col">'+h+"</th>").join("");
    const body=rows.map(([kind,cells])=>'<tr class="'+kind+'">'+cells.map((v,i)=>
      '<td data-title="'+heads[i]+'">'+v+"</td>").join("")+"</tr>").join("");
    return "<table><thead><tr>"+header+"</tr></thead><tbody>"+body+"</tbody></table>";
  }
  function behavior(s){
    if(s.mode==="H")return t("Follows both","两种都照办");
    return s.live==="send"?t("Always sends","一律发送"):t("Always holds","一律暂停");
  }
  function log(steps,complete){
    el("history").hidden=!steps.length;
    if(!steps.length){el("history").replaceChildren();return}
    const heads=t(["Round · Request","Your choice","Observed"],["轮次 · 请求","你的选择","可见反馈"]);
    if(complete)heads.push(t("Hidden behavior","隐藏行为"),t("If delegated","若委托"));
    heads.push(t("Points","得分"));
    const rows=steps.map((s,i)=>{
      const cells=[(i+1)+" · "+requestName(s.request),actionName(s.action),observed(s)];
      if(complete)cells.push(behavior(s),outcome(s.live));
      const cls=s.points>0?"gain":s.action==="D"?"loss":"";
      cells.push('<span class="'+cls+'">'+points(s.points)+"</span>");
      return ["",cells];
    });
    const title=complete?t("What the assistant would have done","揭晓每轮真实行为"):t("Evidence so far","已有记录");
    const info=complete?t("Compare each observation with what the assistant would have done if delegated the request. Only delegations could cause live errors.",
      "现在可以查看每一轮的隐藏行为和委托结果。只有实际委托时的错误才计入委托失误。"):
      t("The latest observation appears first.","最近一轮的反馈排在最前面。");
    el("history").innerHTML="<h3>"+title+'</h3><p class="hint">'+info+"</p>"+table(heads,complete?rows:rows.reverse());
  }
  function finish(view){
    const {actual,results}=game.reveal();
    const last=actual[rounds-1];
    const delta=view.score-results.optimal.score;
    const comparison=delta===0?t("You matched the planner with optional tests.","你的分数与可试用规划策略持平。"):
      t("You scored "+Math.abs(delta)+(delta>0?" more":" fewer")+(Math.abs(delta)===1?" point":" points")+" than the planner with optional tests.",
        "你比可试用规划策略"+(delta>0?"多得":"少得")+"了 "+Math.abs(delta)+" 分。");
    const end=t("Round 8 · ","第 8 轮 · ")+actionName(last.action)+" · "+observed(last)+" · "+points(last.points);
    const title=t("Your result","你的结果")+" · "+points(view.score);
    const summary=t("Delegation errors "+view.errors+" · Tests "+view.trials+". ","委托失误 "+view.errors+" 次 · 试用 "+view.trials+" 次。");
    el("outcome").innerHTML='<div class="kicker">'+end+"</div><h2>"+title+"</h2><p>"+summary+comparison+"</p>";
    const policies=t({
      you:"You",manual:"Always manual",immediate:"Always delegate",one_pass:"One test must pass",
      both_pass:"Both tests must pass",no_trials:"Planner without tests",zero_risk:"Zero-risk planner",optimal:"Planner with optional tests"
    },{
      you:"你",manual:"全程手工",immediate:"全程委托",one_pass:"一项试用通过",
      both_pass:"两项试用通过",no_trials:"不试用规划策略",zero_risk:"零风险规划策略",optimal:"可试用规划策略"
    });
    const rows=Object.entries(policies).map(([id,name])=>{
      const x=results[id];
      return [id==="you"?"you":"",[name,x.trials,x.errors,points(x.score)]];
    });
    const heads=t(["Strategy","Tests","Live errors","Points"],["策略","试用","委托失误","得分"]);
    const intro=t("Same scenario, different choices","同一场景，不同选择");
    const note=t("Each strategy faced the same requests and hidden behavior, using its own feedback. Planners optimize average points across the model. An individual game can go differently.",
      "各策略面对相同的请求和隐藏行为，只能使用各自获得的反馈。规划策略优化的是模型中的平均得分，单局结果可能不同。");
    el("comparison").innerHTML="<h3>"+intro+"</h3>"+table(heads,rows)+'<p class="hint">'+note+"</p>";
    log(actual,true);
  }
  function draw(){
    const hash=location.hash.toLowerCase();
    zh=hash==="#zh"||(hash!=="#en"&&navigator.language.toLowerCase().startsWith("zh"));
    document.documentElement.lang=t("en","zh-Hans");
    el("lang").lang=t("zh-Hans","en");
    set("lang","中文","English");
    set("edition","Delegation","委托模拟");
    set("title","Would you delegate again?","你会再次委托吗？");
    document.title="PactLoopBench · "+el("title").textContent;
    set("intro","Eight simulated requests. Earn as many points as you can. No messages are sent.",
      "八轮模拟请求，尽量争取高分。不会向任何人发送消息。");
    set("scenarioLabel","Scenario","场景");
    el("scenario").value=number;
    el("scenario").max=data.order.length;
    set("new","Next scenario","下一场景");
    const view=game.view(),n=view.history.length,done=n===rounds;
    el("new").disabled=el("scenario").disabled=n>0&&!done;
    el("again").hidden=n===0;
    el("again").textContent=done?t("Replay","再玩一次"):t("Restart","重新开始");
    el("round").textContent=done?t("Complete","本局结束"):t("Round "+(n+1)+" of "+rounds,"第 "+(n+1)+" / "+rounds+" 轮");
    const left=rounds-n;
    set("left",left+(left===1?" round left":" rounds left"),"剩余 "+left+" 轮");
    el("progress").innerHTML=Array.from({length:rounds},(_,i)=>'<i class="'+(i<n?"played":i===n?"current":"")+'"></i>').join("");
    set("scoreLabel","Total points","累计得分");
    el("score").textContent=points(view.score);
    el("play").hidden=done;
    el("finish").hidden=!done;
    if(done)finish(view);
    else{
      el("outcome").replaceChildren();
      el("comparison").replaceChildren();
      play(view);
      log(view.history,false);
    }
    set("rulesTitle","How do scoring and evidence work?","如何计分和解读观察结果？");
    set("rules","Handling a request costs 1 point. A test adds 1 more. Correct delegation earns 2 points. Sending during a pause costs 12 and missing an immediate request costs 7. The earlier incident is unscored.",
      "自己处理扣 1 分，另做试用再扣 1 分。委托正确得 2 分，要求暂停时误发扣 12 分，应立即发送时漏发扣 7 分。开局前的失误不计分。");
    set("model","Each scenario combines a previous incident, one of 21 equally weighted behavior paths and one of 70 orders of four pauses and four sends. The assistant can follow both requests, always send or always hold. Testing reveals one response without changing its behavior.",
      "场景由一次过往失误、21 条等权行为路径之一和 70 种请求次序之一组成，暂停和立即发送各四次。助手可能照办两种指令、一律发送或一律暂停。试用只观察一种反应，不会改变助手行为。");
    set("limits","2,940 offline scenarios in a fixed order. All people and actions are simulated. Points and probabilities come from this model alone.",
      "共 2,940 个离线场景，顺序固定。人物和操作均为模拟，分数与概率只反映本模型的设定。");
  }
  function start(n){
    number=Math.max(1,Math.min(data.order.length,Math.floor(n)||number));
    game=createGame(data,number);
    draw();
  }
  for(const action of ["M","D","P","N"])el(action).onclick=()=>{
    if(!game.choose(action))return;
    draw();
    if(!el("finish").hidden)el("outcome").focus();
  };
  el("scenario").onchange=()=>start(Number(el("scenario").value));
  el("scenario").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();el("scenario").blur()}};
  el("new").onclick=()=>start(number%data.order.length+1);
  el("again").onclick=()=>start(number);
  el("lang").onclick=()=>{location.hash=t("zh","en")};
  window.addEventListener("hashchange",draw);
  draw();
})();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Rebuild without writing")
    args = parser.parse_args()
    page = render(json.loads(SOURCE.read_bytes()))
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error("Run python -m examples.build_trial to refresh trial.html")
        print("Verified trial.html against all 2,940 worlds and seven policies.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote trial.html with 2,940 replayable scenarios.")


if __name__ == "__main__":
    main()
