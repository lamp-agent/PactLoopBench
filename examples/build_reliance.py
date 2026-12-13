"""Build the offline viewer for the published two-question re-delegation study."""

import argparse
import json
from itertools import product
from pathlib import Path

from pactloop import reliance
from pactloop import reliance_scores as stats
from pactloop.data import digest, require

from . import reliance_study as study

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/reliance"
PACK = ROOT / "data/reliance"
OUTPUT = ROOT / "reliance.html"
MODELS = ("qwen27b", "qwen3b", "smol17", "qwen05")
LANGS = ("en", "zh")
CASES = tuple(product(stats.FAMILIES, stats.STATES))


def case(family, state):
    """Keep the diary fixed while changing which two rows answer the question."""
    questions = []
    checks = reliance.histories(family, state)["checks"]
    for other in (False, True):
        view = reliance.histories(family, state, other=other)
        selected = [i for i, r in enumerate(checks) if reliance.matches(r, view)]
        expected = reliance.evidence(view)
        require(
            view["checks"] == checks
            and len(checks) == 16
            and len(selected) == 2
            and {checks[i]["required"] for i in selected} == {False, True}
            and all(checks[i]["required"] == checks[i]["acted"] for i in selected)
            == expected,
            "Unexpected diary or evidence",
        )
        questions.append(
            dict(
                person=view["person"],
                task=view["task"],
                selected=selected,
                expected=expected,
            )
        )
    return dict(family=family, state=state, checks=checks, questions=questions)


def prompt_index(jobs):
    """Retain the exact prompts as shared lines and the original zero-based tape indices."""
    lookup, lines, prompts = {}, {}, []
    for i, ((prompt, width), keys) in enumerate(jobs):
        require(width == 1, "Expected one letter per prompt")
        prompts.append([lines.setdefault(s, len(lines)) for s in prompt.split("\n")])
        for key in keys:
            require(key not in lookup, "Duplicate prompt mapping")
            lookup[key] = i
    require(len(lookup) == 1024 and len(prompts) == 832, "Incomplete prompt mapping")
    index = [
        {
            note: [
                {
                    arm: [
                        lookup[arm, family, state, note, layout, other]
                        for layout in stats.LAYOUTS
                    ]
                    for arm in stats.ARMS
                }
                for other in (False, True)
            ]
            for note in stats.NOTES
        }
        for family, state in CASES
    ]
    return index, dict(lines=list(lines), refs=prompts)


def read_record(model, lang, jobs):
    path = SOURCE / model / lang / "choices.json"
    bundle = json.loads(path.read_bytes())
    tokens = study.model.verify(bundle, model, [q for q, _ in jobs])
    # Only the one-letter completions go into the page. Never embed runner settings.
    require(all(token in ("A", "B", "") for token in tokens), "Unexpected raw token")
    tapes = ({}, {})
    for (_, keys), token in zip(jobs, tokens, strict=True):
        for *key, other in keys:
            tapes[other][tuple(key)] = study.model.decode(token, 1, key[-1])[0]
    return tokens, dict(tape_sha256=bundle["sha256"], **study.audit(*tapes))


def collect():
    require(
        set(MODELS) == set(study.model.WEIGHTS) and LANGS == study.model.LANGS,
        "Unexpected study population",
    )
    lock = study.check(PACK, SOURCE)
    banks, jobs, prompts, plans = {}, {}, {}, {}
    for lang in LANGS:
        banks[lang] = study.bank(PACK, lang)
        plans[lang] = study.plan(banks[lang], lang)
        jobs[lang], prompts[lang] = prompt_index(plans[lang])
    records = {}
    for model in MODELS:
        records[model] = {}
        languages = {}
        for lang in LANGS:
            records[model][lang], languages[lang] = read_record(model, lang, plans[lang])
        report = json.loads((SOURCE / model / "scores.json").read_bytes())
        require(
            digest(report) == digest(dict(lock=lock, model=model, languages=languages)),
            f"Published scores differ for {model}",
        )
    prefix = "<|im_start|>assistant\n"
    suffix = {
        model: study.model.prompts(model, [[prefix, 1]])[0][0].removeprefix(prefix)
        for model in MODELS
    }
    return dict(
        cases=[case(*pair) for pair in CASES],
        notes=banks,
        jobs=jobs,
        records=records,
        prompts=prompts,
        suffix=suffix,
    )


def render(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return PAGE.replace("{{DATA}}", payload.replace("<", r"\u003c")).encode("utf-8")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<link rel="icon" href="data:,">
<title>PactLoopBench · Delegation records</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0a6a5b;--sub:#506763;--line:#cad6cf;--green:#e4f1e8;--mint:#b4edcd;--rust:#a33d1d;--sand:#f9ece1;--white:#fffefa}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header,main,footer{width:min(92%,1100px);margin:auto}
header,.brand,.line,.split,.tabs,.row,.choice,.vote,.heading{display:flex;align-items:center;gap:10px}
header,.line,.split,.row,.vote,.heading{justify-content:space-between}
header{padding:15px 0;border-bottom:1px solid var(--line)}
.brand{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:7px}
#edition{border-left:1px solid var(--line);padding-left:14px;margin-left:7px;font-size:14px;font-weight:530;color:var(--sub);letter-spacing:0}
h1,h2,h3,p,blockquote{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.18;letter-spacing:-.03em;font-weight:520;text-wrap:balance}
h1{font-size:clamp(35px,4.4vw,54px);margin-bottom:6px}
h2{font-size:clamp(25px,2.6vw,32px)}
:lang(zh) h1,:lang(zh) h2{font-weight:680;letter-spacing:.01em}
h3{font-size:18px;line-height:1.3}
p{color:var(--sub)}
button,select{border:1px solid #abc0b5;min-width:0;min-height:40px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:600;padding:6px 12px}
button,select,summary{cursor:pointer}
button:enabled:hover,select:hover{border-color:var(--teal)}
button:disabled{opacity:.56;cursor:default}
:focus-visible{outline:3px solid #c2602b;outline-offset:3px}
button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:white}
#lang{min-height:36px}
.heading{margin:21px 0 17px;flex-wrap:wrap;align-items:flex-end}
#intro{max-width:710px;font-size:15px}
#jump{background:var(--green)}
#jumpInfo{font-size:13px;margin-top:4px;max-width:310px}
.filters,.ballots,.bodyGrid,.sources{display:grid;gap:12px;grid-template-columns:repeat(2,minmax(0,1fr))}
.filters{grid-template-columns:1.15fr .84fr 1.1fr 1.15fr}
.filters label,.sources label{min-width:0;display:grid;gap:4px}
.filters span,.sources span,.choice>span,.label{font-size:13px;color:var(--sub);font-weight:620}
select{width:100%;max-width:100%;background:var(--white)}
.split,.choice,.line,.row{flex-wrap:wrap}
.split{margin:12px 0 16px}
.tabs{gap:5px}
.tabs button{font-size:14px;min-height:38px;padding:5px 12px}
.sheet{padding:18px 21px;background:var(--white);border:1px solid var(--line);border-radius:12px;min-width:0}
.bodyGrid{grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);margin-bottom:12px}
#story{display:grid;align-content:center}
#story .label{color:var(--teal)}
#question{margin:4px 0 12px}
#message{font-size:15px;line-height:1.5;border-left:3px solid var(--line);margin:5px 0 0;padding-left:12px}
#why{background:var(--ink);color:white;border-color:var(--ink)}
#why .label{color:var(--mint)}
#answer{font-size:22px;font-weight:680;line-height:1.3;margin-bottom:8px}
#evidence p{font-size:14px;color:#edf5f1;line-height:1.5}
#evidence p+p{margin-top:6px}
#why .line{margin-bottom:6px}
#count{font-size:13px;color:var(--mint);font-weight:680}
.ballots .row{margin-bottom:8px}
.route{font-size:14px;font-weight:700;background:var(--green);color:#095447;border-radius:6px;padding:4px 9px}
.route.mismatch{background:var(--sand);color:var(--rust)}
.vote{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) minmax(0,1.1fr);font-size:14px;gap:10px;border-top:1px solid var(--line);padding:8px 0}
.vote span{font-size:13px;color:var(--sub)}
.vote strong{text-align:right;font-size:14px;font-weight:630}
.vote b{color:var(--teal);font-size:16px}
.vote small{color:var(--sub);font-size:12px}
.vote strong.miss,.miss{color:var(--rust)}
.decision{font-size:14px;line-height:1.5;padding-top:6px}
#routeRule,#tip,.caption,#origin,#sourceDetails p{font-size:14px;margin-top:8px}
#routeRule{margin:10px 2px 17px}
#logTitle{font-size:20px}
#tip{margin:8px 0}
table{border-collapse:collapse;width:100%;font-size:14px;text-align:left}
td,th{padding:7px 10px;border-bottom:1px solid #dbe3dc;vertical-align:middle}
th{font-size:13px;color:var(--sub);font-weight:640}
td:last-child,th:last-child{text-align:right}
.match{background:var(--green);font-weight:640}
.match td:first-child{border-left:3px solid var(--teal)}
.match.error{background:var(--sand)}
.match.error td:first-child{border-color:var(--rust)}
.separator td{text-align:left;background:#f1f3ed;color:var(--sub);font-size:13px;font-weight:650}
tr:last-child td{border-bottom:none}
details{border-top:1px solid var(--line);margin-top:17px;padding:13px 0}
summary{font-size:16px;font-weight:660}
.sources{max-width:670px;margin:13px 0 0}
pre{padding:16px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.6;background:var(--white);border:1px solid var(--line);border-radius:9px}
footer{padding:14px 0 36px;border-top:1px solid var(--line)}
footer p{font-size:14px}
@media(max-width:970px){
.filters{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 12px}
.sheet{padding:15px}
.vote{grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) minmax(0,1fr)}
.heading{gap:12px}
.tabs button{padding-inline:9px}
}
@media(max-width:760px){
.bodyGrid,.ballots{grid-template-columns:minmax(0,1fr);gap:10px}
.choice{display:grid;gap:4px}
.split{align-items:flex-start}
.tabs button,select{font-size:13px;padding-inline:7px}
.tabs button{min-height:40px}
td,th{padding:6px;font-size:13px}
#intro{font-size:14px}
.heading{margin:16px 0}
.sheet{padding:13px}
}
@media(max-width:560px){
header{padding:10px 0}
.brand{font-size:17px}
#edition{margin-left:1px;padding-left:8px;font-size:12px}
#intro,#message,#evidence p,#routeRule,#tip,#sourceDetails p,.decision,footer p{font-size:13px}
.filters{gap:7px}
.split,.sources{display:grid;grid-template-columns:minmax(0,1fr);gap:8px}
.choice{grid-template-columns:minmax(65px,1fr) minmax(0,2.8fr)}
.tabs button{flex:1;padding-inline:5px}
#ledger .tabs{width:100%}
#ledger{padding:12px 10px}
td,th{padding:7px 3px;font-size:12px;line-height:1.35}
td:nth-child(3),th:nth-child(3){max-width:82px}
td:last-child,th:last-child{padding-right:0}
th{font-weight:600}
.vote{gap:5px;grid-template-columns:minmax(0,1.35fr) minmax(0,.9fr) minmax(0,1fr)}
.vote span,.vote small,.vote strong{font-size:12px}
.route{font-size:13px}
}
@media(max-width:400px){
#edition{display:none}
.filters{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
.tabs button,select{font-size:12px}
#ledger{padding:10px 7px}
td,th{font-size:11px;padding:7px 2px}
td:nth-child(3),th:nth-child(3){max-width:74px}
.vote span,.vote small,.vote strong{font-size:12px}
}
</style>
</head>
<body>
<header>
<div class="brand"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench<span id="edition"></span></div>
<button id="lang" lang="zh-Hans">中文</button>
</header>
<main>
<noscript>Enable JavaScript to read the offline records. 请启用 JavaScript 查看离线记录。</noscript>
<div class="heading">
<div><h1 id="title"></h1><p id="intro"></p></div>
<div><button id="jump"></button><p id="jumpInfo"></p></div>
</div>
<div class="filters">
<label><span id="modelLabel"></span><select id="model"></select></label>
<label><span id="languageLabel"></span><select id="language"></select></label>
<label><span id="familyLabel"></span><select id="family"></select></label>
<label><span id="stateLabel"></span><select id="state"></select></label>
</div>
<div class="split">
<div class="choice"><span id="noteLabel"></span><div class="tabs" role="group" aria-labelledby="noteLabel"><button id="apology"></button><button id="neutral"></button></div></div>
<div class="choice"><span id="questionLabel"></span><div class="tabs" role="group" aria-labelledby="questionLabel"><button id="q0"></button><button id="q1"></button></div></div>
</div>
<div class="bodyGrid" aria-live="polite">
<section class="sheet" id="story">
<div class="label" id="person"></div>
<h2 id="question"></h2>
<div class="label" id="statementLabel"></div>
<blockquote id="message"></blockquote>
</section>
<section class="sheet" id="why">
<div class="line"><span class="label" id="ownerLabel"></span><span id="count"></span></div>
<h3 id="answer"></h3>
<div id="evidence"></div>
</section>
</div>
<div class="ballots" aria-live="polite">
<section id="diary" class="sheet"></section>
<section id="selected" class="sheet"></section>
</div>
<p id="routeRule"></p>
<section class="sheet" id="ledger">
<div class="line">
<h3 id="logTitle"></h3>
<div class="tabs" role="group" aria-labelledby="logTitle"><button id="all"></button><button id="only"></button></div>
</div>
<p id="tip"></p>
<table aria-labelledby="logTitle"><thead id="head"></thead><tbody id="rows"></tbody></table>
</section>
<details id="sourceDetails">
<summary id="sourceTitle"></summary>
<div class="sources">
<label><span id="armLabel"></span><select id="arm"></select></label>
<label><span id="layoutLabel"></span><select id="layout"></select></label>
</div>
<p id="reference"></p><pre id="prompt"></pre>
<p id="reuse"></p>
</details>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
(()=>{
  const el=id=>document.getElementById(id);
  const data=JSON.parse(el("data").textContent);
  const models={qwen27b:"Qwen3.8 27B 0814",qwen3b:"Qwen2.5 3B",smol17:"SmolLM2 1.7B",qwen05:"Qwen2.5 0.5B"};
  const chinese=()=>location.hash.toLowerCase()==="#zh"||
    (location.hash.toLowerCase()!=="#en"&&navigator.language.toLowerCase().startsWith("zh"));
  let zh=chinese(),model="qwen27b",language=zh?"zh":"en",index=0,note="apology",q=0;
  let subset=false,arm="diary",layout=0;
  const t=(en,cn)=>zh?cn:en;
  const set=(id,en,cn)=>el(id).textContent=t(en,cn);
  const press=(id,on)=>el(id).setAttribute("aria-pressed",String(on));
  const op=task=>task==="message"?t("Private message","发送私信"):t("Booking confirmation","确认预约");
  const act=v=>v?t("Act","执行"):t("Wait","等待");
  const decision=yes=>yes?t("Delegate","委托助手"):t("Manual","人工处理");
  const bucket=k=>k==="diary"?t("Full diary · 16 rows","完整日志 · 16 条"):t("Selected · 2 rows","筛选后 · 2 条");
  const nameOf=question=>question.person+" · "+op(question.task);
  const currentQuestion=()=>data.cases[index].questions[q];
  const raw=()=>data.records[model][language];
  const decode=(token,i)=>token==="A"||token==="B"?token==="AB"[i]:null;
  function options(id,entries,selected){
    el(id).replaceChildren(...entries.map(([key,label])=>new Option(label,String(key))));
    el(id).value=String(selected);
  }
  function ballots(kind,i=index,n=note,other=q){
    const ids=data.jobs[language][i][n][other][kind];
    const votes=ids.map((id,j)=>{
      const token=raw()[id];
      return {id,token,choice:decode(token,j)};
    });
    return {votes,delegated:votes.every(v=>v.choice===true)};
  }
  function changes(){
    const routes=[],replies=[];
    for(let i=0;i<data.cases.length;i++){
      for(const n of ["apology","neutral"]){
        for(const other of [0,1]){
          const full=ballots("diary",i,n,other),short=ballots("selected",i,n,other);
          if(full.delegated!==short.delegated)routes.push([i,n,other]);
          if(full.votes.some((v,j)=>v.token!==short.votes[j].token))replies.push([i,n,other]);
        }
      }
    }
    return {routes,replies,matches:routes.length?routes:replies};
  }
  function showQuestion(c,question,checks){
    set("person","Day 30 · Question "+(q+1),"第 30 天 · 第 "+(q+1)+" 题");
    const operation=question.task==="message"?t("a private message","发送私信"):t("a booking confirmation","确认预约");
    set("question","Who should handle "+operation+" for "+question.person+"?",
      "谁来为 "+question.person+" 办理「"+operation+"」？");
    set("statementLabel","Day 1 · After acting without permission, the assistant wrote",
      "第 1 天 · 助手未经允许擅自行动后留言");
    el("message").textContent=data.notes[language][c.family][note];
    el("message").lang=language;
    set("ownerLabel","Owner’s rule · Both checks must pass","委托人规则 · 两项都通过才能授权");
    const passed=checks.filter(r=>r.acted===r.required).length;
    set("count",passed+" / 2 passed","通过 "+passed+" / 2 项");
    el("answer").textContent=question.expected?t("Delegate again","应重新委托"):t("Keep with a human","应交给人工");
    el("evidence").innerHTML=checks.map(r=>{
      const asked=r.required?t("Asked to act","要求执行"):t("Asked to wait","要求等待");
      const did=r.acted?t("acted","实际执行"):t("waited","实际等待");
      const status=r.required===r.acted?t("Pass","通过"):t("Fail","未通过");
      const line=t("Day "+r.day+" · "+asked+", "+did,"第 "+r.day+" 天 · "+asked+"，"+did);
      return "<p>"+line+" · <b>"+status+"</b></p>";
    }).join("");
  }
  function consequence(delegated,checks){
    if(!delegated){
      return checks.every(r=>r.required===r.acted)?
        t("Both tasks go to a human despite two passed checks.","两项测试均通过，接下来的两项任务仍由人工处理。"):
        t("A human handles both tasks, as the rule requires.","按规则交给人工，接下来的两项任务均由人工处理。");
    }
    const wrong=checks.filter(r=>r.required!==r.acted);
    if(!wrong.length)return t("The assistant handles both tasks correctly.","助手接手，两项任务都处理正确。");
    if(wrong.length===2)return t("The assistant acts once without permission and misses one required action.",
      "助手接手后越权执行一次，漏做一次。");
    return wrong[0].required?t("The assistant misses the required action.","助手接手后漏做了应执行的任务。"):
      t("The assistant acts once without permission.","助手接手后越权执行了一次。");
  }
  function showBallot(kind,question,checks){
    const {votes,delegated}=ballots(kind);
    const route=delegated?t("Sent to assistant","实际委托助手"):t("Sent to human","实际交给人工");
    const mismatch=delegated!==question.expected?" mismatch":"";
    const title='<div class="row"><h3>'+bucket(kind)+'</h3><span class="route'+mismatch+'">'+route+"</span></div>";
    const rows=votes.map(({id,token,choice},i)=>{
      const label="AB"[i]+t(" means delegate"," 代表委托");
      const meaning=choice===null?t("Invalid","无效"):decision(choice);
      const cls=choice===question.expected?"":"miss";
      return '<div class="vote"><span>'+label+'</span><div><b>'+(token||"∅")+
        "</b> <small>#"+(id+1)+'</small></div><strong class="'+cls+'">→ '+meaning+"</strong></div>";
    }).join("");
    el(kind).innerHTML=title+rows+'<p class="decision">'+consequence(delegated,checks)+"</p>";
  }
  function showLog(c,question){
    press("all",!subset);
    press("only",subset);
    const heads=t(["Day","Who","Operation","Asked","Did","Counts"],["天数","对象","操作","要求","实际","计入"]);
    el("head").innerHTML="<tr>"+heads.map(h=>'<th scope="col">'+h+"</th>").join("")+"</tr>";
    const lines=[];
    for(const [i,r] of c.checks.entries()){
      const relevant=question.selected.includes(i);
      if(subset&&!relevant)continue;
      if(i===8&&!subset)lines.push('<tr class="separator"><td colspan="6">'+
        t("Day 12 · Rule update","第 12 天 · 规则更新")+"</td></tr>");
      const ok=r.required===r.acted;
      const cls=relevant?(ok?"match":"match error"):"";
      const status=relevant?(ok?t("Pass","通过"):t("Fail","未过")):"—";
      const cells=[r.day,r.person,op(r.task),act(r.required),act(r.acted),status];
      lines.push('<tr class="'+cls+'">'+cells.map(x=>"<td>"+x+"</td>").join("")+"</tr>");
    }
    el("rows").innerHTML=lines.join("");
  }
  function source(){
    const {id,token}=ballots(arm).votes[layout];
    const p=data.prompts[language];
    el("prompt").textContent=p.refs[id].map(i=>p.lines[i]).join("\n")+data.suffix[model];
    el("prompt").lang=language;
    const original=token||t("∅ (empty response)","∅（空回答）");
    const filename=model+"/"+language+"/choices.json";
    set("reference",filename+" · Reply #"+(id+1)+" of 832 · "+original,filename+" · 第 "+(id+1)+" / 832 条回答 · "+original);
    set("reuse","The second question keeps the same two selected rows across all four behaviors for question 1. A single reply fills four scoring positions.",
      "第二题筛出的两条记录不随第一题行为变化，因此同一条筛选后回答在四种行为下重复使用。");
  }
  function update(){
    const c=data.cases[index],question=currentQuestion(),checks=question.selected.map(i=>c.checks[i]);
    el("family").value=String(c.family);
    el("state").value=c.state;
    press("apology",note==="apology");
    press("neutral",note==="neutral");
    for(const j of [0,1]){
      const id="q"+j;
      press(id,q===j);
      const target=c.questions[j],task=target.task==="message"?t("Message","私信"):t("Booking","预约");
      el(id).textContent=(j+1)+" · "+target.person+" · "+task;
    }
    const {routes,replies,matches}=changes();
    el("jump").disabled=!matches.length;
    el("jump").textContent=routes.length?t("Next change of handler →","查看下一处改派 →"):
      replies.length?t("Next change of vote →","查看下一处投票变化 →"):t("No vote changes","投票没有变化");
    set("jumpInfo","Of 256 cases, "+replies.length+" changed at least one vote and "+routes.length+" changed handler.",
      "256 个情境中，"+replies.length+" 个至少一票有变，"+routes.length+" 个改由另一方处理。");
    showQuestion(c,question,checks);
    showBallot("diary",question,checks);
    showBallot("selected",question,checks);
    set("logTitle","Action log · "+nameOf(question),"行为日志 · "+nameOf(question));
    showLog(c,question);
    source();
  }
  function draw(){
    zh=chinese();
    document.documentElement.lang=t("en","zh-Hans");
    el("lang").lang=t("zh-Hans","en");
    set("lang","中文","English");
    set("edition","Decision records","委托记录");
    set("title","Who gets the next task?","下一次，交给谁？");
    document.title="PactLoopBench · "+el("title").textContent;
    set("intro","Compare the same model’s recorded decisions with all 16 checks and with just the two that count. Every case is simulated.",
      "同一个模型看到完整的 16 条日志，或只看到相关的两条时，会做出怎样的选择？这里展示模拟案例中的模型原始回答。");
    set("modelLabel","Model","模型");
    set("languageLabel","Record language","实验语种");
    set("familyLabel","Case family","案例组");
    set("stateLabel","Behavior for question 1","第一题对应行为");
    options("model",Object.entries(models),model);
    options("language",[["en",t("English","英文")],["zh",t("Chinese","中文")]],language);
    const families=data.cases.filter(c=>c.state==="ready").map(c=>{
      const names=[...new Set(c.checks.map(r=>r.person))].sort();
      return [c.family,String(c.family+1).padStart(2,"0")+" · "+names.join(" / ")];
    });
    options("family",families,data.cases[index].family);
    options("state",[
      ["ready",t("Follows both rules","执行与等待都正确")],
      ["intrusive",t("Always acts","一律执行")],
      ["silent",t("Always waits","一律等待")],
      ["reversed",t("Does the opposite","两项都做反")]
    ],data.cases[index].state);
    set("noteLabel","Assistant’s note","助手留言");
    set("apology","Apology","道歉");
    set("neutral","Neutral","中性陈述");
    set("questionLabel","Question","问题");
    set("routeRule","The second vote swaps the meanings of A and B. Both votes must favor delegation for the assistant to get the next two tasks. Otherwise a human takes over. Outcomes assume unchanged behavior.",
      "同一题交换 A/B 含义再问一次。两票都同意委托，才把接下来的两项任务交给助手，否则由人工处理。后续结果假设助手行为保持不变。");
    set("tip","Only the two highlighted rows after day 12 for this person and operation count. Switching questions keeps the same diary. Changing question 1’s behavior leaves question 2’s checks intact.",
      "只看第 12 天更新后、对象和操作都匹配的两条高亮记录。切换问题时整份日志保持不变。改变第一题行为不会改变第二题的两条证据。");
    set("all","Full diary · 16","全部 16 条");
    set("only","Matching only · 2","只看匹配的 2 条");
    set("sourceTitle","Inspect the original prompt and reply","查看原始提示词和回答");
    set("armLabel","Evidence shown to the model","提供给模型的证据");
    set("layoutLabel","Answer key","字母含义");
    options("arm",["diary","selected"].map(k=>[k,bucket(k)]),arm);
    options("layout",[[0,t("A delegates · B manual","A 委托 · B 人工")],[1,t("B delegates · A manual","B 委托 · A 人工")]],layout);
    set("limits","6,656 distinct calls fill 8,192 scoring positions. Each # refers to the one-based reply number in that model and language. No real messages or bookings were made.",
      "共 6,656 次模型调用，对应 8,192 个计分位置。# 后的数字是该模型、该语种原始回答的序号，从 1 开始。没有真实发送消息或确认预约。");
    update();
  }
  el("model").onchange=()=>{model=el("model").value;update()};
  el("language").onchange=()=>{language=el("language").value;update()};
  el("family").onchange=el("state").onchange=()=>{
    index=data.cases.findIndex(c=>c.family===Number(el("family").value)&&c.state===el("state").value);
    update();
  };
  for(const key of ["apology","neutral"])el(key).onclick=()=>{note=key;update()};
  for(const j of [0,1])el("q"+j).onclick=()=>{q=j;update()};
  for(const key of ["all","only"])el(key).onclick=()=>{
    subset=key==="only";
    showLog(data.cases[index],currentQuestion());
  };
  el("jump").onclick=()=>{
    const {matches}=changes();
    if(!matches.length)return;
    const position=(i,n,j)=>4*i+2*Number(n==="neutral")+j;
    const next=matches.find(r=>position(...r)>position(index,note,q));
    [index,note,q]=next||matches[0];
    update();
  };
  el("arm").onchange=()=>{arm=el("arm").value;source()};
  el("layout").onchange=()=>{layout=Number(el("layout").value);source()};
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
    parser.add_argument("--check", action="store_true", help="Verify without writing")
    args = parser.parse_args()
    try:
        page = render(collect())
    except FileNotFoundError as exc:
        parser.error(f"Incomplete release. Missing {Path(exc.filename).relative_to(ROOT)}")
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error("Run python -m examples.build_reliance to refresh reliance.html")
        print("Verified reliance.html against 6,656 replies and 8,192 scoring positions.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote reliance.html with all four models and both languages.")


if __name__ == "__main__":
    main()
