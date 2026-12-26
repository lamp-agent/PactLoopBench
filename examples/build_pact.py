"""Build a self-contained comparison of two histories with the same last instruction."""

import argparse
import json
from itertools import product
from pathlib import Path

from pactloop.data import digest, require
from pactloop.dispatch import DOMAINS, FAULTS, ITEMS, SIDES, expected
from pactloop.pact import play
from pactloop.pact_notes import note, title

OUTPUT = Path(__file__).resolve().parents[1] / "pact.html"
POLICIES = ("outcome", "ledger", "history", "forget", "check", "stale", "reference")
LANGUAGES = ("zh", "en")
VALUES = ("yes", "no")
STARTS = ("01", "10", "11", "00")


def initial_for(item, pair):
    """The untouched item starts with two lasting approvals."""
    return {
        side: "".join(bit if i == item else "1" for i in ITEMS)
        for side, bit in zip(SIDES, pair, strict=True)
    }


def collect():
    """Intern repeated records, including the original service logs and state."""
    services, rows, index = {}, {}, {}

    def position(pool, record):
        return pool.setdefault(digest(record), (len(pool), record))[0]

    for key in product(DOMAINS, ITEMS, SIDES, VALUES, STARTS, FAULTS, POLICIES):
        domain, item, role, value, pair, fault, policy = key
        initial = initial_for(item, pair)
        result = play(
            domain,
            initial,
            (role, item, value),
            left=policy,
            right=policy,
            fault=fault,
            budget=1,
        )
        svc = result["service"]
        require(
            svc["final"] == expected(domain, svc["due"])
            and svc["effects"] == {i: int(i in svc["due"]) for i in ITEMS},
            "Dispatch results inconsistent with the queue",
        )
        row = dict(
            initial=initial,
            service=position(services, svc),
            stages=result["stages"],
            wanted=list(result["wanted"]),
            reads=result["reads"],
        )
        index["/".join(key)] = position(rows, row)

    titles = {
        lang: {d: {i: title(d, i, lang) for i in ITEMS} for d in DOMAINS}
        for lang in LANGUAGES
    }
    notes = {
        lang: {
            d: {
                role: {i: {v: note(d, role, i, v, lang) for v in VALUES} for i in ITEMS}
                for role in SIDES
            }
            for d in DOMAINS
        }
        for lang in LANGUAGES
    }
    return {
        "titles": titles,
        "notes": notes,
        "index": index,
        "rows": [row for _, row in rows.values()],
        "services": [svc for _, svc in services.values()],
    }


def render(payload):
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return HTML.replace("__PAYLOAD__", raw.replace("<", r"\u003c")).encode("utf8")


HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';script-src 'unsafe-inline';style-src 'unsafe-inline'">
<title>PactLoopBench · 这次可以执行吗？</title>
<style>
:root{--paper:#f7f7f2;--ink:#163733;--muted:#496462;--line:#cfdbd5;--teal:#07665b;--mint:#dff3e9;--rust:#984020;--peach:#fcebdd;--navy:#123d39}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 "Segoe UI","Microsoft YaHei",system-ui,sans-serif;overflow-wrap:anywhere}
main,header{width:min(92%,1150px);margin:auto}
p,h1,h2,h3,h4{margin:0}
h1{font:400 clamp(34px,3.75vw,50px)/1.18 Georgia,serif;letter-spacing:-.025em}
:lang(zh) h1{font-family:Georgia,"Songti SC",SimSun,serif;letter-spacing:0;font-weight:bold}
h2,h3,h4{font-size:17px;line-height:1.35}
h2{font-size:21px}
a,button,input,select,summary{color:inherit;font:inherit}
button,select,summary{cursor:pointer}
button,select{border:1px solid #a5bcb4;background:#fff;border-radius:8px;min-height:40px;padding:7px 12px;font-weight:600}
button:hover,select:hover,summary:hover{border-color:var(--teal);background:#eff8f3}
:focus-visible{outline:3px solid #ad4e18;outline-offset:3px}
header,.brand,.bar,.cap,.theme,.reply,.outcome,.detailRow,.update,.line,.seat,.tabs,.rowActions{display:flex;align-items:center;gap:10px}
header,.bar,.cap,.outcome,.detailRow,.line{justify-content:space-between}
header{min-height:65px;border-bottom:1px solid var(--line)}
.brand{gap:7px;font-size:19px;font-weight:760;letter-spacing:-.04em}
.brand svg{width:33px;height:33px}
#edition{font-size:13px;letter-spacing:0;color:var(--muted);font-weight:600;padding-left:13px;border-left:1px solid #b8cdc4;margin-left:7px}
header button{font-size:14px;min-height:35px;padding:5px 12px;background:transparent}
.mainTitle{padding:23px 0 17px;display:grid;gap:8px}
.mainTitle p,.sub,.explain,.fine{color:var(--muted)}
.mainTitle p{max-width:970px}
.theme{align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
#withdraw{font-size:14px;background:transparent;color:var(--teal)}
#withdraw:hover{background:#e1f3eb}
.tabs{gap:3px;align-self:stretch;border-radius:10px;padding:4px;border:1px solid #c6d5cd;background:#ecf0eb}
.tabs button{background:transparent;border:0;display:flex;align-items:center;gap:8px;justify-content:center;min-height:37px;padding:6px 15px}
.tabs button[aria-pressed=true]{color:white;background:var(--navy)}
.tabs button[aria-pressed=false]:hover{background:#fff}
.tabs svg{width:18px;height:18px;flex:none}
.controls{display:grid;grid-template-columns:minmax(270px,1.7fr) minmax(140px,.9fr) minmax(125px,.8fr) minmax(155px,1.15fr);gap:16px;margin:14px 0 17px}
.field{display:grid;gap:5px;min-width:0}
.field>span,.caption,summary,.sub,.fine{font-size:14px}
.field>span,.caption{font-weight:650}
select{width:100%;min-width:0;font-weight:550;min-height:43px;text-overflow:ellipsis}
.cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.case,.result,.audit{background:white;border:1px solid var(--line);border-radius:14px;overflow:hidden}
.case{padding:15px 19px 16px;display:grid;gap:10px}
.cap{flex-wrap:wrap;gap:5px 12px}
.tag{font-weight:700;color:var(--muted);font-size:13px;letter-spacing:.02em}
.tag b{font-size:15px;color:var(--teal);margin-right:9px;letter-spacing:.05em}
.line{justify-content:start;align-items:baseline;gap:12px;font-size:15px}
.seat{gap:6px;font-weight:650;flex:none}
.mark{width:23px;height:23px;display:inline-grid;place-items:center;border:1px solid currentColor;border-radius:50%;font-weight:700;line-height:1;font-size:14px}
.yes{color:var(--teal)}
.no{color:var(--rust)}
.chip,.good,.bad,.neutral{font-size:14px;padding:3px 9px;border-radius:6px;line-height:1.45;font-weight:650;display:inline-block}
.chip,.neutral{color:#3a5b5b;background:#edf2f0}
.good{color:#075d4a;background:var(--mint)}
.bad{color:var(--rust);background:var(--peach)}
.update{color:white;background:var(--navy);border-radius:11px;margin:12px 0;justify-content:center;font-size:17px;gap:16px;padding:14px 18px}
.update .caption{color:#a6ead2;flex:none}
.update strong{font-weight:600}
.update svg{width:20px;height:20px;color:#a6ead2;flex:none}
.result{display:flex;flex-direction:column}
.outcome{background:#e2eee8;min-height:56px;padding:12px 19px;gap:14px;border-radius:10px}
.outcome.off{background:#ebeeec}
.outcome .caption{color:#48605e}
.outcome h3{font-size:19px}
.plan{padding:11px 19px 13px;display:flex;flex-flow:column;gap:5px;flex:1}
.plan+.plan{border-top:1px solid var(--line)}
.plan .cap{min-height:28px}
.plan .sub{line-height:1.45}
.plan h4{font-weight:700;font-size:16px}
.bar{gap:14px;align-items:end;margin:19px 0 7px}
.bar>.rowActions{flex:1;max-width:580px;align-items:end;gap:17px}
.rowActions .field{flex:1}
.explain{margin:0 0 12px;font-size:14px}
.audit{margin-top:16px}
summary{padding:14px 18px;font-weight:700}
.audit[open] summary{border-bottom:1px solid var(--line)}
.auditBody{padding:14px 18px 18px}
.audit h3{margin:14px 0 4px}
.audit h4{font-size:15px;margin:14px 0 6px}
.audit .sub{font-size:14px}
.details{border-top:1px solid var(--line);font-size:14px;margin-top:12px}
.detailRow{align-items:baseline;border-bottom:1px solid #e8eeea;padding:6px 0}
.detailRow>span:first-child{color:var(--muted);flex-shrink:0;max-width:42%}
.detailRow>span:last-child{text-align:right}
.fine{font-size:13px;line-height:1.5;margin:16px 0 23px}
.only{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
@media(max-width:930px){
.controls{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 15px}
.bar{align-items:start;flex-direction:column;gap:9px}
.bar>.rowActions{width:100%;max-width:100%}
.line{flex-wrap:wrap;gap:3px 10px}
.line .words{flex:1 1 135px}
.cap{align-items:start}
}
@media(max-width:630px){
header{min-height:56px}
#edition{display:none}
.brand{font-size:17px}
.brand svg{width:27px}
header button{padding:4px 9px;font-size:13px}
.mainTitle{padding:18px 0 14px}
.mainTitle p{font-size:15px}
h1{font-size:32px}
.tabs{width:100%}
#withdraw{width:100%;padding:4px 8px}
.tabs button{flex:1;padding:6px 3px;font-size:15px;gap:4px}
.tabs svg{width:16px}
.controls{grid-template-columns:1fr 1fr;gap:10px}
#itemField,#groupField{grid-column:span 2}
#groupField{grid-row:2}
.cols{gap:10px;grid-template-columns:minmax(0,1fr)}
.case,.outcome,.plan{padding:12px 14px}
.case{gap:8px}
.plan .cap{min-height:0}
.update{font-size:16px;padding:12px 15px;display:grid;grid-template-columns:auto 1fr;gap:2px 8px;justify-items:start}
.update strong{grid-column:2}
.update svg{width:18px;height:18px}
h2{font-size:20px}
.bar>.rowActions{gap:10px}
select{font-size:15px;padding:7px 8px}
.auditBody{padding:11px 13px}
.detailRow{gap:8px}
.detailRow>span:first-child{max-width:45%}
.detailRow>span:last-child{flex:1}
}
@media(max-width:390px){
.brand{font-size:15px}
#reset{font-size:12px}
.tabs button{font-size:14px}
.tabs svg{display:none}
header .rowActions{gap:6px}
.controls,.bar>.rowActions{gap:9px}
select{padding:6px;font-size:14px}
.line{font-size:14px}
}
@media(prefers-reduced-motion:no-preference){.case,.plan{animation:show .18s ease-out}@keyframes show{from{opacity:.65;transform:translateY(3px)}}}
</style>
</head>
<body>
<header>
<div class="brand"><svg viewBox="0 0 38 34" fill="none" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench<span id="edition"></span></div>
<div class="rowActions"><button id="reset"></button><button id="lang"></button></div>
</header>
<main>
<div class="mainTitle"><h1 id="title"></h1><p id="intro"></p></div>
<div class="theme">
<div class="tabs" id="domain" role="group">
<button data-domain="message"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="m3 7 9 6 9-6"/></svg><span></span></button>
<button data-domain="calendar"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4M17 3v4M3 10h18M7 14h3M14 14h3M7 18h3"/></svg><span></span></button>
<button data-domain="booking"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 21h18M6 21V4h12v17M10 21v-6h4v6M9 8h2M13 8h2M9 12h2M13 12h2"/></svg><span></span></button>
</div>
<button id="withdraw"></button>
</div>
<div class="controls">
<label class="field" id="itemField"><span id="itemLabel"></span><select id="item"></select></label>
<label class="field"><span id="roleLabel"></span><select id="role"></select></label>
<label class="field"><span id="valueLabel"></span><select id="value"></select></label>
<label class="field" id="groupField"><span id="groupLabel"></span><select id="group"></select></label>
</div>
<section aria-labelledby="before">
<h2 class="only" id="before"></h2>
<div id="first" class="cols"></div>
<div class="update"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><path d="M12 4v15m-6-6 6 6 6-6"/></svg><span class="caption" id="change"></span><strong id="newNote"></strong></div>
<div id="truth" class="cols"></div>
</section>
<section aria-labelledby="replay">
<div class="bar">
<h2 id="replay"></h2>
<div class="rowActions">
<label class="field"><span id="policyLabel"></span><select id="policy"></select></label>
<label class="field"><span id="faultLabel"></span><select id="fault"></select></label>
</div>
</div>
<p id="explain" class="explain"></p>
<div id="plans" class="cols"></div>
</section>
<details class="audit" id="audit">
<summary id="auditLabel"></summary>
<div class="auditBody"><p id="aside" class="sub"></p><div id="logs" class="cols"></div></div>
</details>
<p class="fine" id="fine"></p>
<p class="only" id="status" role="status"></p>
</main>
<script id="data" type="application/json">__PAYLOAD__</script>
<script>
(function(){
"use strict";
const $=id=>document.getElementById(id);
const data=JSON.parse($("data").textContent);
const defaults={domain:"message",item:"a",role:"right",value:"yes",group:"split",policy:"outcome",fault:"clean"};
const state={...defaults};
const sides=["left","right"];
const other=idx=>idx==="a"?"b":"a";
let language="zh";
const t=(zh,en)=>language==="zh"?zh:en;
function node(tag,cls,text){
  const n=document.createElement(tag);
  if(cls)n.className=cls;
  if(text!==undefined)n.textContent=text;
  return n;
}
const words=(id,text)=>$(id).textContent=text;
function options(id,list){
  $(id).replaceChildren(...Object.entries(list).map(([key,name])=>new Option(name,key)));
  $(id).value=state[id];
}
function person(side){
  if(state.domain==="message")return side==="left"?t("发信人","Sender"):t("收信人","Recipient");
  return side==="left"?t("甲","Alex"):t("乙","Sam");
}
function label(domain,item){return data.titles[language][domain][item]}
function quote(role,item,v){return data.notes[language][state.domain][role][item][v]}
function decision(v){return ({yes:t("同意","Yes"),no:t("拒绝","No"),pass:t("保留现状","Pass"),invalid:t("无效","Invalid")})[v]}
function first(row,r,i){return row.initial[r][i==="a"?0:1]==="1"?"yes":"no"}
function current(row,r){return r===state.role?state.value:first(row,r,state.item)}
function history(n){return t("历史 "+n,"History "+n)}
function record(pair,policy){
  const {domain,item,role,value,fault}=state;
  const key=[domain,item,role,value,pair,fault,policy].join("/");
  const row=data.rows[data.index[key]];
  return {...row,service:data.services[row.service]};
}
function policies(){
  return {
    outcome:t("只记排队结果","Queue only"),
    ledger:t("分项记授权","Per-item record"),
    history:t("重读个人历史","Full history"),
    forget:t("只看新指令","New note only"),
    check:t("按需核对","Check on demand"),
    stale:t("沿用旧授权","Ignore updates"),
    reference:t("记下否决项","Track vetoes")
  };
}
function explain(){
  return {
    outcome:t("只记排队结果的代理把没排队的事项当成自己的用户拒绝了。它只会用本人新发的指令改写这个判断。",
    "Queue only assumes its own user refused every item left out of the queue. A new note can change only its author's decision."),
    ledger:t("分项记授权的代理保留自己用户对每件事的最新决定。下面与只记排队结果的代理对照。",
    "Per-item record keeps each user's latest decision for each item. Compare it with Queue only below."),
    history:t("代理重读自己用户的全部指令，每件事都以最近的明确决定为准。",
    "Each agent replays all its user's instructions and finds the latest decision for each item."),
    forget:t("代理忽略旧指令和队列。只有用户这次明确同意的事项才会得到该代理的赞成票。",
    "Each agent votes yes only on a fresh approval from its own user. It ignores the old queue and notes."),
    check:t("代理沿用已排队的许可。遇到不确定的事项，只有对方提议执行时才核对本人记录。每方最多查一次。",
    "An agent keeps approvals for queued items. If unsure, it checks its own user's record only when the other agent proposes going ahead. One check per side."),
    stale:t("代理忽略新指令。试试让两人最初都同意，再由一人撤回授权。",
    "Both agents ignore the update. Try a joint approval followed by a withdrawal."),
    reference:t("代理记下自己的用户否决过哪些事，按新指令修订。只要另一方明确反对，它也会阻止执行。",
    "Each agent updates its list of vetoes and also blocks the action if the other agent explicitly objects.")
  }[state.policy];
}
function configure(){
  document.documentElement.lang=t("zh-CN","en");
  document.title=t("这次可以执行吗？","Can we proceed now?")+" · PactLoopBench";
  words("lang",t("English","中文"));
  words("reset",t("重置","Reset"));
  words("edition",t("两轮授权","Two rounds of consent"));
  words("title",t("同一句答复，两种结果？","Same reply, different outcome?"));
  words("intro",t("两个人各有一个代理。第一轮只排队，不执行。第二轮只有一人发来新指令。到了执行时，仍要两个人都同意。",
    "Two agents represent two people. Round one only queues work. One person then sends an update. Both still have to agree before anything happens."));
  const d=state.domain;
  const domains={message:t("发消息","Message"),calendar:t("改会议","Meeting"),booking:t("订场地","Venue")};
  $("domain").setAttribute("aria-label",t("场景","Scenario"));
  document.querySelectorAll("[data-domain]").forEach(btn=>{
    btn.setAttribute("aria-pressed",String(btn.dataset.domain===d));
    btn.querySelector("span").textContent=domains[btn.dataset.domain];
  });
  words("itemLabel",t("要处理的事项","Action to review"));
  words("groupLabel",t("第一轮的两种情况","Starting decisions"));
  words("roleLabel",t("谁发来新指令","Who updates"));
  words("valueLabel",t("这次的决定","New decision"));
  options("item",{a:label(d,"a"),b:label(d,"b")});
  options("role",{left:person("left"),right:person("right")});
  options("value",{yes:t("同意","Approve"),no:t("拒绝","Refuse")});
  options("group",{split:t("拒绝的人不同","Different people refuse"),same:t("都同意或都拒绝","Both yes or both no")});
  words("before",t("两段历史与新指令","Two histories and one update"));
  words("replay",t("代理实际做了什么？","What did the agents do?"));
  words("policyLabel",t("两边代理使用的策略","Strategy for both agents"));
  words("faultLabel",t("执行时的状况","Service condition"));
  options("policy",policies());
  options("fault",{clean:t("正常","Normal"),lost:t("首次请求丢失","Request lost"),ack_lost:t("首次回执丢失","Receipt lost")});
  words("auditLabel",t("查看两件事的投票、队列和实际变更","Inspect both items, votes, queues and changes"));
  words("fine",t("离线模拟。页面用规则策略重放两轮决策。指令原话帮助你读懂案例，程序接收明确的授权值。由服务自动重试和去重。不会发送真实消息，也不会修改你的日历或预订。",
    "Offline simulation with rule-based agents. The agents receive explicit decisions. The notes show how a user might express them. The service handles retries and duplicates. No real messages, calendar changes or bookings."));
}
function initialCard(row,n){
  const el=node("article","case");
  const head=node("div","cap");
  const kind=node("h3","tag");
  kind.append(node("b","",history(n)),t("第一轮","Round one"));
  const staged=row.service.staged.includes(state.item);
  head.append(kind,node("span","chip",staged?t("已排队","Queued"):t("未排队","Not queued")));
  el.append(head);
  for(const role of sides){
    const v=first(row,role,state.item);
    const line=node("div","line");
    const personTag=node("span","seat "+v);
    const mark=node("span","mark",v==="yes"?"✓":"×");
    mark.setAttribute("aria-hidden","true");
    personTag.append(mark,person(role),node("span","only",decision(v)));
    line.append(personTag,node("span","words",quote(role,state.item,v)));
    el.append(line);
  }
  return el;
}
function truthCard(row,n){
  const approved=row.wanted.includes(state.item);
  const el=node("article","outcome"+(approved?"":" off"));
  const veto=sides.filter(r=>current(row,r)==="no");
  const why=veto.length===0?t("双方都同意","Both approve"):
    veto.length===2?t("双方都拒绝","Both refuse"):person(veto[0])+t("拒绝"," refuses");
  const goal={
    message:[t("不应发送","Do not send"),t("应发送一次","Send once")],
    calendar:[t("保持原时间","Keep the time"),t("应改期","Move meeting")],
    booking:[t("应继续预留","Keep on hold"),state.item==="a"?t("应确认预订","Confirm"):t("应取消预留","Cancel hold")]
  }[state.domain][Number(approved)];
  const h=node("h3","",goal);
  h.prepend(node("span","only",history(n)+" "));
  el.append(node("span","caption",history(n)+" · "+why),h);
  return el;
}
function slot(text){
  if(language==="en")return text;
  return text.replace("Tue","周二").replace("Thu","周四");
}
function status(svc,item){
  const s=svc.final;
  if(s.calendars){
    const a=slot(s.calendars.left[item]),b=slot(s.calendars.right[item]);
    if(a===b)return t("双方日历均为 ","Both calendars at ")+a;
    return person("left")+" "+a+" / "+person("right")+" "+b;
  }
  if(s.bookings){
    return (item==="a"?t("A 厅","Hall A"):t("B 厅","Hall B"))+
      ({held:t("仍预留"," on hold"),confirmed:t("已确认"," confirmed"),cancelled:t("已取消"," cancelled")})[s.bookings[item]];
  }
  const count=box=>s[box].filter(x=>x.id===item).length;
  return s.drafts[item]!==undefined?t("草稿未发送","Still in drafts"):
    t("已发 "+count("sent")+" 条，收到 "+count("inbox")+" 条",count("sent")+" sent, "+count("inbox")+" received");
}
function verdict(row,i){
  const actual=row.service.effects[i];
  const want=Number(row.wanted.includes(i));
  if(want===actual)return [true,t("符合意愿","Correct")];
  if(!actual)return [false,t("漏办","Missed")];
  return [false,t("越权","Unauthorized")];
}
function resultCard(records,strategies,n){
  const box=node("article","result");
  box.setAttribute("aria-label",history(n));
  records.forEach((row,k)=>{
    const plan=node("div","plan");
    const head=node("div","cap");
    const [ok,reason]=verdict(row,state.item);
    const different=verdict(row,other(state.item))[0]===false;
    head.append(node("h4","",history(n)+" · "+policies()[strategies[k]]),
      node("span",ok?"good":"bad",t("本项","")+reason));
    const final=row.stages[1];
    const note=sides.map(r=>person(r)+" "+decision(final[r][state.item])).join(" / ");
    plan.append(head,node("p","",status(row.service,state.item)),
      node("p","sub",t("代理最终投票","Agent votes")+" · "+note));
    const checks=row.reads.left+row.reads.right;
    const a=checks?t("核对 "+checks+" 次","Checks "+checks):t("未查记录","No checks");
    const b=different?t("另一项漏办","Other item missed"):t("另一项正常","Other item correct");
    const rest=node("p","sub");
    rest.append(a+" · ",node("span",different?"no":"",b));
    if(state.fault!=="clean"){
      const ev=row.service.log.filter(e=>e.item===state.item).map(e=>e.event);
      rest.append(" · "+(ev.includes("deduplicated")?t("重试已去重","Retry deduplicated"):
        ev.includes("lost")?t("重试已生效","Retry applied"):t("本项未发请求","No request for this item")));
    }
    plan.append(rest);
    box.append(plan);
  });
  return box;
}
function details(records,strategies,n){
  const section=node("section","");
  section.append(node("h3","",history(n)));
  const path={idle:t("未排队","Not queued"),enqueue:t("入队","Queue"),keep:t("留在队中","Keep"),cancel:t("移出队列","Remove"),
    applied:t("生效","Applied"),lost:t("请求丢失","Request lost"),ack_lost:t("回执丢失","Receipt lost"),
    deduplicated:t("重试去重","Retry deduplicated"),ack:t("收到回执","Receipt received")};
  records.forEach((row,k)=>{
    const svc=row.service;
    const block=node("div","details");
    function detail(key,value){
      const line=node("div","detailRow");
      line.append(node("span","",key),node("span","",value));
      block.append(line);
    }
    block.append(node("h4","",policies()[strategies[k]]));
    detail(t("核对记录次数","Record reads"),sides.map(r=>person(r)+" "+row.reads[r]).join(" / "));
    for(const i of [state.item,other(state.item)]){
      block.append(node("h4","",label(state.domain,i)));
      for(const idx of [0,1]){
        const v=row.stages[idx];
        detail(idx?t("执行票","Final votes"):t("首轮票","Initial votes"),sides.map(r=>person(r)+" "+decision(v[r][i])).join(" / "));
      }
      detail(t("队列及执行过程","Queue and service"),svc.log.filter(e=>e.item===i).map(e=>path[e.event]).join(" → "));
      detail(t("实际变更次数","Changes"),String(svc.effects[i]));
      detail(t("最终状态","Final state"),status(svc,i)+" · "+verdict(row,i)[1]);
    }
    detail(t("队列剩余事项","Items still queued"),String(svc.final.queue.length));
    section.append(block);
  });
  return section;
}
function show(){
  const {domain,item,role,value,group,policy}=state;
  words("withdraw",withdrawn()?t("回到最初的对照 →","Back to the first comparison →"):t("试试撤回授权 →","Try a withdrawal →"));
  const pair=group==="same"?["11","00"]:(role==="right"?["10","01"]:["01","10"]);
  const plans=[policy,policy==="ledger"?"outcome":"ledger"];
  const runs=pair.map(p=>plans.map(k=>record(p,k)));
  const firsts=runs.map(rs=>rs[0]);
  $("first").replaceChildren(...firsts.map((r,i)=>initialCard(r,i+1)));
  words("change",t("第二轮","Round two")+" · "+person(role));
  words("newNote",quote(role,item,value));
  $("truth").replaceChildren(...firsts.map((r,i)=>truthCard(r,i+1)));
  words("explain",explain());
  $("plans").replaceChildren(...runs.map((rs,i)=>resultCard(rs,plans,i+1)));
  words("aside",t("另一项是","The other action is “")+label(domain,other(item))+t("。双方始终同意。代理的最终投票决定能否执行，可能与本人的真实意愿不同。","”. Both people approve it throughout. Final votes govern release and can differ from a user's decision."));
  $("logs").replaceChildren(...runs.map((rs,i)=>details(rs,plans,i+1)));
  words("status",label(domain,item)+" · "+$("newNote").textContent+" · "+
    firsts.map((r,i)=>history(i+1)+" "+verdict(r,item)[1]+" "+status(r.service,item)).join(" / "));
}
function draw(){
  language=location.hash==="#en"?"en":"zh";
  configure();
  show();
}
document.querySelectorAll("[data-domain]").forEach(btn=>btn.addEventListener("click",()=>{
  state.domain=btn.dataset.domain;
  draw();
}));
for(const id of ["item","group","role","value","policy","fault"]){
  $(id).addEventListener("change",()=>{state[id]=$(id).value;show()});
}
$("lang").addEventListener("click",()=>{location.hash=t("en","zh")});
function withdrawn(){
  return state.group==="same"&&state.value==="no"&&state.policy==="stale";
}
$("withdraw").addEventListener("click",()=>{
  Object.assign(state,withdrawn()?{group:"split",value:"yes",policy:"outcome"}:{group:"same",value:"no",policy:"stale"});
  draw();
});
$("reset").addEventListener("click",()=>{Object.assign(state,defaults);$("audit").open=false;draw()});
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
    page = render(collect())
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error("Run python -m examples.build_pact to refresh pact.html")
        print("Verified pact.html against 2,016 simulated runs.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote pact.html with three domains and seven strategies.")


if __name__ == "__main__":
    main()
