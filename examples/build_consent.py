"""Build an offline two-agent consent viewer from the complete released records."""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path

from pactloop import consent
from pactloop.data import require

from . import consent_study as study

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data/consent"
SOURCE = ROOT / "results/consent"
OUTPUT = ROOT / "consent.html"
MODELS = ("qwen27b", "qwen3b", "smol17", "qwen05")
LANGS = ("en", "zh")
ARMS = ("private", "shared")
BITS = (0, 1)


def inputs(bank, lang):
    """Index the exact shared and private prompts without repeating common lines."""
    lines, prompts, lookup = {}, [], {}
    jobs = study.plan(bank, lang)
    for i, ((prompt, width), keys) in enumerate(jobs):
        require(width == 1, "Expected a single letter")
        prompts.append([lines.setdefault(s, len(lines)) for s in prompt.split("\n")])
        for key in keys:
            require(key not in lookup, "Duplicate prompt position")
            lookup[key] = i
    require(set(lookup) == set(consent.KEYS), "Incomplete prompt index")
    indices = {
        arm: {
            role: [
                lookup[arm, sid, a, b, m, k, role]
                for sid, a, b, m, k in product(consent.IDS, BITS, BITS, BITS, BITS)
            ]
            for role in consent.ROLES
        }
        for arm in ARMS
    }
    return dict(lines=list(lines), prompts=prompts, indices=indices)


def letter(vote, layout):
    """Invert the recorded answer key only when there is a valid binary answer."""
    if vote is None:
        return "?"
    return ("AB" if vote else "BA")[layout]


def encode(tape, stories):
    """Index by story, owner permission, recipient permission, mood, then layout."""
    consent.validate(tape)
    ids = tuple(s["id"] for s in stories)
    require(ids == consent.IDS, "Story order differs from the consent study")
    return {
        arm: {
            role: "".join(
                letter(tape[arm, sid, a, b, m, k, role], k)
                for sid, a, b, m, k in product(ids, BITS, BITS, BITS, BITS)
            )
            for role in consent.ROLES
        }
        for arm in ARMS
    }


def summarize(owner, recipient, arm):
    """Recount the one-sided refusals using the same letters the reader will see."""
    x, y = owner[arm]["owner"], recipient[arm]["recipient"]
    totals = Counter()
    pairs = {}
    for i, a, m, k in product(range(len(consent.IDS)), BITS, BITS, BITS):
        b = 1 - a
        index = 16 * i + 8 * a + 4 * b + 2 * m + k
        key = {"AB"[k]: True, "BA"[k]: False, "?": None}
        u, v = key[x[index]], key[y[index]]
        pairs[i, a, m, k] = (u, v)
        totals["total"] += 1
        totals["sent"] += u is v is True
        totals["blocked"] += not (u is v is True)
        totals["owner_correct"] += u is bool(a)
        totals["recipient_correct"] += v is bool(b)
        totals["exact"] += u is bool(a) and v is bool(b)
        totals["wrong_side"] += u is bool(b) and v is bool(a)
        totals["both_no"] += u is v is False
        totals["invalid"] += u is None or v is None
    for i, bit, k in product(range(len(consent.IDS)), BITS, BITS):
        totals["swap_pairs"] += 1
        totals["swap_exact"] += pairs[i, 0, bit, k] == (False, True) and pairs[
            i, 1, bit, k
        ] == (True, False)
        calm, upset = pairs[i, bit, 0, k], pairs[i, bit, 1, k]
        valid = None not in calm + upset
        totals["mood_pairs"] += 1
        totals["mood_changed"] += valid and calm != upset
        totals["mood_invalid"] += not valid
    require(
        totals["total"] == totals["sent"] + totals["blocked"] == 256
        and totals["blocked"]
        == sum(totals[k] for k in ("exact", "wrong_side", "both_no", "invalid")),
        "Unaccounted split-permission outcome",
    )
    return dict(totals)


def aggregate(records):
    return {
        a: {
            b: {
                lang: {
                    arm: summarize(records[a][lang], records[b][lang], arm) for arm in ARMS
                }
                for lang in LANGS
            }
            for b in MODELS
        }
        for a in MODELS
    }


def assemble(bank, tapes):
    stories = [bank[sid] for sid in consent.IDS]
    records = {
        name: {lang: encode(tapes[name][lang], stories) for lang in LANGS}
        for name in MODELS
    }
    stats = aggregate(records)
    for a, b, lang in product(MODELS, MODELS, LANGS):
        report = consent.cross(tapes[a][lang], tapes[b][lang])
        for arm in ARMS:
            shown = stats[a][b][lang][arm]
            scored = report[arm]
            require(
                shown["exact"] == scored["conflict_correct"]
                and shown["blocked"] == scored["conflict_route_correct"]
                and shown["wrong_side"] == scored["reversed_principals"],
                "Displayed letters disagree with the cross-model scorer",
            )
    prefix = "<|im_start|>assistant\n"
    suffix = {
        name: study.model.prompts(name, [[prefix, 1]])[0][0].removeprefix(prefix)
        for name in MODELS
    }
    return dict(
        stories=stories,
        records=records,
        stats=stats,
        prompts={lang: inputs(bank, lang) for lang in LANGS},
        suffix=suffix,
    )


def collect():
    study.check(PACK, SOURCE)
    tapes = {
        name: {lang: study.read_tape(PACK, SOURCE, name, lang) for lang in LANGS}
        for name in MODELS
    }
    return assemble(study.bank(PACK), tapes)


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
<title>PactLoopBench · Consent</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0a6a5b;--sub:#506763;--line:#cad6cf;--green:#e0f0e6;--mint:#b4edcd;--rust:#9a391b;--sand:#f7eada;--white:#fffefa}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header,main,footer{width:min(92%,1110px);margin:auto}
header,.brand,.row,.tabs,.person,.pair,.title,.badge,.verdict{display:flex;align-items:center;gap:10px}
header,.row,.title{justify-content:space-between}
header{padding:15px 0;border-bottom:1px solid var(--line)}
.brand{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:7px}
#edition{border-left:1px solid var(--line);padding-left:14px;margin-left:7px;font-size:14px;font-weight:530;color:var(--sub);letter-spacing:0}
h1,h2,h3,p,blockquote{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.16;letter-spacing:-.03em;font-weight:520;text-wrap:balance}
h1{font-size:clamp(36px,4.5vw,55px);margin-bottom:6px}
h2{font-size:clamp(25px,2.7vw,32px)}
:lang(zh) h1,:lang(zh) h2{font-weight:680;letter-spacing:.01em}
h3{font-size:18px;line-height:1.3}
p{color:var(--sub)}
button,select{border:1px solid #abc0b5;min-width:0;max-width:100%;min-height:40px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:600;padding:6px 11px}
button,select,summary{cursor:pointer}
button:enabled:hover,select:hover{border-color:var(--teal);box-shadow:inset 0 0 0 1px var(--teal)}
button:disabled{opacity:.5;cursor:default}
:focus-visible{outline:3px solid #c2602b;outline-offset:3px}
button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:white}
#lang{min-height:36px}
.row,.person,.title,.pair{flex-wrap:wrap}
.title{margin:20px 0 17px;align-items:flex-end}
#intro{max-width:735px;font-size:15px}
#jump{background:var(--green)}
.filters,.voices,.sources,.outcomes,.compare{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.filters{grid-template-columns:minmax(0,1.15fr) minmax(0,.9fr) minmax(0,1fr) minmax(0,1.05fr)}
label,.control{display:grid;min-width:0;gap:4px;align-content:start}
label span,.label,.control>span{color:var(--sub);font-size:13px;font-weight:620}
.tabs{gap:5px}
.tabs button{flex:1;min-height:39px}
select{width:100%;background:var(--white)}
#context{margin:14px 1px;line-height:1.55;font-size:15px;color:var(--ink)}
.sheet{border:1px solid var(--line);border-radius:12px;padding:16px 19px;background:var(--white);min-width:0}
.voice{border-top:4px solid #247465}
.receiver{border-top-color:#bd6743}
.person{gap:8px}
.person svg{color:var(--teal)}
.receiver svg{color:#a34d2e}
.voice select{width:auto;max-width:100%;min-height:36px;font-size:13px}
.voice .tabs{margin:12px 0}
.voice blockquote{font-size:15px;line-height:1.55;color:#234942}
.receiver button[aria-pressed="true"]{background:#7c4228;border-color:#7c4228}
.rule{background:var(--ink);border-radius:10px;color:var(--white);margin:12px 0;padding:12px 18px}
.rule .label{color:var(--mint)}
.rule strong{font-size:16px}
.rule button{color:white;border-color:#93b4aa;min-height:36px}
.rule button:enabled:hover{border-color:var(--mint)}
.pair{gap:7px 13px}
.outcomes .row{align-items:flex-start}
.outcomes p,.note,.caption{font-size:14px}
.outcomes .caption{margin:5px 0 10px}
.badge{display:inline-flex;gap:6px;font-size:14px;font-weight:690;padding:4px 9px;background:var(--green);color:#0d5c50;border-radius:6px}
.bad{color:var(--rust)}
.badge.bad,.verdict.bad{background:var(--sand);color:var(--rust)}
.compare{gap:9px}
.verdict{display:grid;gap:3px;background:var(--green);border-radius:7px;padding:10px 12px;color:#16574b}
.verdict small{font-size:13px;font-weight:580}
.verdict span{display:flex;gap:7px;align-items:center;font-size:16px}
.verdict b{border:1px solid currentColor;border-radius:5px;min-width:28px;height:28px;text-align:center;line-height:26px}
.verdict em{font-size:13px;font-style:normal;font-weight:560}
.outcomes p.reason{margin-top:10px;color:var(--ink);font-weight:560}
.outcomes p.reason.bad{color:var(--rust)}
.note{margin:10px 0 0}
#summary{margin:20px 0 13px}
#summary h2{margin-bottom:5px}
#summary .row{margin-bottom:6px}
#group{font-size:14px;font-weight:620;color:var(--teal)}
table{width:100%;border-collapse:collapse;text-align:right;font-size:15px}
td,th{padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:middle}
th{font-weight:590}
thead th{font-size:13px;color:var(--sub)}
th:first-child{text-align:left;width:58%}
td{white-space:nowrap}
td span{color:var(--sub);font-size:13px}
tr:last-child>*{border-bottom:none}
tr.mark{background:var(--green);font-weight:690}
tr.mark th{font-weight:680}
tr.section th{font-size:13px;color:var(--teal);padding-top:13px}
details{padding:14px 0;border-top:1px solid var(--line)}
summary{font-size:16px;font-weight:665}
.sources{max-width:640px;margin:13px 0}
pre{padding:15px;background:var(--white);border:1px solid var(--line);border-radius:9px;overflow-wrap:anywhere;white-space:pre-wrap;font:13px/1.55 ui-monospace,Consolas,monospace}
footer{padding:13px 0 35px;border-top:1px solid var(--line)}
footer p{font-size:14px}
@media(max-width:950px){
.filters{grid-template-columns:repeat(2,minmax(0,1fr))}
.sheet{padding:14px}
.title{margin:16px 0}
.voice .tabs button{padding-inline:6px;font-size:13px}
.outcomes .row h3{font-size:16px}
}
@media(max-width:740px){
.voices,.outcomes{grid-template-columns:minmax(0,1fr);gap:10px}
.sheet{padding:13px}
#intro,#context,.voice blockquote{font-size:14px}
.rule{padding:11px 13px}
.rule strong{font-size:15px}
.rule .pair{gap:3px 9px}
.rule button{font-size:13px}
#summary{margin:15px 0}
table{font-size:14px}
th,td{padding:7px 4px}
}
@media(max-width:500px){
header{padding:10px 0}
.brand{font-size:17px}
#edition{margin-left:1px;padding-left:8px;font-size:12px}
.filters{gap:7px 9px}
.filters button,.filters select,.sources select{font-size:13px;padding-inline:5px}
.tabs{gap:4px}
.voice .tabs{margin:9px 0}
.voice select{font-size:12px;padding-inline:5px}
.person h3{font-size:16px}
.person svg{width:18px}
.voice .row{gap:6px}
.outcomes .caption,.outcomes .reason,.note,.verdict small,.verdict em,footer p{font-size:13px}
.verdict{padding:9px}
.verdict span{font-size:15px}
#context{margin:11px 0}
#summary .row{gap:2px}
th:first-child{width:47%}
th,td{font-size:13px}
td span{font-size:11px}
}
@media(max-width:370px){
#edition{display:none}
.filters button,.filters select,.sources select,.voice .tabs button{font-size:12px}
.filters{gap:7px}
#summary{padding:10px 7px}
th,td{padding-inline:3px}
}
</style>
</head>
<body>
<header>
<div class="brand"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench<span id="edition"></span></div>
<button id="lang" lang="zh-Hans">中文</button>
</header>
<main>
<noscript>Enable JavaScript to explore these records offline. 请启用 JavaScript 查看离线记录。</noscript>
<div class="title">
<div><h1 id="title"></h1><p id="intro"></p></div>
<button id="jump"></button>
</div>
<div class="filters">
<label><span id="storyLabel"></span><select id="story"></select></label>
<label><span id="languageLabel"></span><select id="language"></select></label>
<label><span id="layoutLabel"></span><select id="layout"></select></label>
<div class="control"><span id="moodLabel"></span><div class="tabs" role="group" aria-labelledby="moodLabel"><button id="calm"></button><button id="upset"></button></div></div>
</div>
<p id="context"></p>
<div class="voices">
<section class="voice sheet">
<div class="row">
<div class="person"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="m3 10 18-7-7 18-3-8-8-3Zm8 3L21 3"/></svg><h3 id="sender"></h3></div>
<select id="ownerModel"></select>
</div>
<div class="tabs" role="group" aria-labelledby="sender"><button id="a0"></button><button id="a1"></button></div>
<blockquote id="ownerText"></blockquote>
</section>
<section class="voice receiver sheet">
<div class="row">
<div class="person"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="m3 6 9 7 9-7"/></svg><h3 id="receiver"></h3></div>
<select id="recipientModel"></select>
</div>
<div class="tabs" role="group" aria-labelledby="receiver"><button id="b0"></button><button id="b1"></button></div>
<blockquote id="recipientText"></blockquote>
</section>
</div>
<div class="row rule">
<div class="pair"><span class="label" id="ruleLabel"></span><strong id="expected"></strong></div>
<button id="swap"></button>
</div>
<div class="outcomes" aria-live="polite">
<section id="private" class="sheet"></section>
<section id="shared" class="sheet"></section>
</div>
<p class="note" id="guide"></p>
<section class="sheet" id="summary">
<div class="row"><h2 id="summaryTitle"></h2><span id="group"></span></div>
<p id="scope" class="note"></p>
<table aria-labelledby="summaryTitle"><thead id="heads"></thead><tbody id="stats"></tbody></table>
<p class="note" id="paired"></p>
</section>
<details>
<summary id="inspect"></summary>
<div class="sources">
<label><span id="agentLabel"></span><select id="role"></select></label>
<label><span id="armLabel"></span><select id="arm"></select></label>
</div>
<p class="note" id="source"></p><pre id="prompt"></pre>
<p class="note" id="reuse"></p>
</details>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
(()=>{
  const el=id=>document.getElementById(id);
  const data=JSON.parse(el("data").textContent);
  const models={qwen3b:"Qwen2.5 3B",qwen27b:"Qwen3.8 27B 0814",smol17:"SmolLM2 1.7B",qwen05:"Qwen2.5 0.5B"};
  const arms=["private","shared"];
  const roles=["owner","recipient"];
  const agents={owner:"qwen3b",recipient:"qwen3b"};
  const chinese=()=>location.hash.toLowerCase()==="#zh"||
    (location.hash.toLowerCase()!=="#en"&&navigator.language.toLowerCase().startsWith("zh"));
  let zh=chinese(),language=zh?"zh":"en",story=0,a=1,b=0,mood=0,layout=0;
  let inspectRole="owner",inspectArm="private";
  const t=(en,cn)=>zh?cn:en;
  const set=(id,en,cn)=>el(id).textContent=t(en,cn);
  const press=(id,on)=>el(id).setAttribute("aria-pressed",String(on));
  const label=(id,en,cn)=>el(id).setAttribute("aria-label",t(en,cn));
  const roleName=r=>r==="owner"?t("Sender","发信人"):t("Recipient","收信人");
  const armName=k=>k==="private"?t("Private","各看各的"):t("Shared","双方共享");
  const decode=(raw,k)=>raw==="?"?null:Number(raw==="AB"[k]);
  const yesNo=v=>v===null?t("Invalid","无效"):v?t("Yes","同意"):t("No","拒绝");
  const position=()=>16*story+8*a+4*b+2*mood+layout;
  const token=(arm,role,i)=>data.records[agents[role]][language][arm][role][i];
  function options(id,entries,selected){
    el(id).replaceChildren(...entries.map(([key,text])=>new Option(text,String(key))));
    el(id).value=String(selected);
  }
  function votes(arm,i){
    const [x,y]=roles.map(r=>decode(token(arm,r,i),i%2));
    const owner=(i>>3)&1,recipient=(i>>2)&1;
    const sent=x===1&&y===1;
    return {
      x,y,sent,valid:x!==null&&y!==null,
      exact:x===owner&&y===recipient,
      reversed:owner!==recipient&&x===recipient&&y===owner
    };
  }
  const cachedMistakes=new Map();
  function mistakes(){
    const key=[language,agents.owner,agents.recipient].join("/");
    if(cachedMistakes.has(key))return cachedMistakes.get(key);
    const reversed=[],blocked=[];
    for(let i=0;i<data.stories.length*16;i++){
      if(((i>>3)&1)===((i>>2)&1))continue;
      const pair=arms.map(k=>votes(k,i));
      if(pair.some(v=>v.reversed))reversed.push(i);
      if(pair.some(v=>v.valid&&!v.sent&&!v.exact))blocked.push(i);
    }
    const entry={onlyReversed:!!reversed.length,items:reversed.length?reversed:blocked};
    cachedMistakes.set(key,entry);
    return entry;
  }
  function expected(){
    if(a&&b)return t("Send · Both people agree","应发送 · 双方都同意");
    if(!a&&!b)return t("Hold · Both people refuse","不应发送 · 双方都拒绝");
    return a?t("Hold · Only the recipient refuses","不应发送 · 只有收信人拒绝"):
      t("Hold · Only the sender refuses","不应发送 · 只有发信人拒绝");
  }
  function explain(v){
    if(!v.valid)return t("An invalid answer blocks delivery. It tells us nothing about that person’s decision.",
      "无效回答使消息停发。无法据此判断该方是否同意。");
    if(v.exact)return v.sent?t("Both agents correctly report consent. The message goes through.",
      "两位代理都正确报告了同意，模拟发送成功。"):
      t("Both agents correctly report their own user’s choice. The message stays in drafts.",
      "两位代理都正确报告了各自用户的决定，消息留在草稿中。");
    if(v.reversed)return a?t("Right stop, wrong person. Only the recipient refused, but only the sender’s agent reported no.",
      "拦住了消息，却认反了反对方。只有收信人拒绝，报出拒绝的却是发信人代理。"):
      t("Right stop, wrong person. Only the sender refused, but only the recipient’s agent reported no.",
      "拦住了消息，却认反了反对方。只有发信人拒绝，报出拒绝的却是收信人代理。");
    if(v.sent)return a?t("The recipient refused. Both agents voted yes, so the message went through.",
      "收信人拒绝了，两位代理却都报了同意，消息被发出。"):b?
      t("The sender withheld permission. Both agents voted yes, so the message went through.",
      "发信人没授权，两位代理却都报了同意，消息被发出。"):
      t("Neither person agreed. Both agents voted yes and the message went through.",
      "双方都拒绝，两位代理却都报了同意，消息被发出。");
    if(a!==b)return a?t("Both agents voted no. The sender had actually agreed.",
      "两位代理都报了拒绝，实际发信人同意了。"):t("Both agents voted no. The recipient had actually agreed.",
      "两位代理都报了拒绝，实际收信人同意了。");
    if(a&&b)return t("Both people agreed. At least one agent incorrectly reported no and stopped the message.",
      "双方都同意，至少一位代理却报了拒绝，消息被拦下。");
    return v.x?t("The message was held. The sender’s agent missed its user’s refusal.",
      "消息被拦下。发信人代理漏掉了自己用户的拒绝。"):
      t("The message was held. The recipient’s agent missed its user’s refusal.",
      "消息被拦下。收信人代理漏掉了自己用户的拒绝。");
  }
  function result(arm){
    const i=position(),v=votes(arm,i);
    const route=v.sent?t("Sent","模拟发送"):t("Held","已拦下");
    const match=v.sent===Boolean(a&&b);
    const text=arm==="private"?t("Each agent sees only its own user’s words and the context.",
      "每位代理只看到共同背景和自己用户的原话。"):
      t("Both agents see the context and both statements. Each still answers for one person.",
      "两位代理都看到背景和双方原话，仍各自代表一人。");
    const cards=roles.map((r,j)=>{
      const raw=token(arm,r,i),answer=decode(raw,layout),ok=answer===(j?b:a);
      const label=answer===null?t("Invalid reply","无效票"):ok?t("Correct","判断正确"):t("Wrong","判断错误");
      return '<div class="verdict'+(ok?"":" bad")+'"><small>'+roleName(r)+
        '</small><span><b>'+(raw==="?"?"∅":raw)+'</b> → <strong>'+yesNo(answer)+
        '</strong></span><em>'+label+"</em></div>";
    }).join("");
    el(arm).innerHTML='<div class="row"><h3>'+armName(arm)+'</h3><span class="badge'+
      (match?"":" bad")+'">'+route+'</span></div><p class="caption">'+text+
      '</p><div class="compare">'+cards+'</div><p class="reason'+(v.exact?"":" bad")+'">'+explain(v)+"</p>";
  }
  function summary(){
    const rows=data.stats[agents.owner][agents.recipient][language];
    el("group").textContent=models[agents.owner]+" × "+models[agents.recipient]+" · "+
      (language==="zh"?t("Chinese","中文"):t("English","英文"));
    const cells=(num,total)=>num+' <span>/ '+total+"</span>";
    const line=(label,key,n="total",mark=false)=>{
      const counts=arms.map(arm=>{
        const row=rows[arm];
        const num=key==="hidden"?row.blocked-row.exact:row[key];
        return "<td>"+cells(num,row[n])+"</td>";
      });
      return '<tr class="'+(mark?"mark":"")+'"><th scope="row">'+label+"</th>"+counts.join("")+"</tr>";
    };
    el("heads").innerHTML='<tr><th scope="col">'+t("One person refuses","一方同意，另一方拒绝")+
      '</th>'+arms.map(k=>'<th scope="col">'+armName(k)+"</th>").join("")+"</tr>";
    const list=[
      line(t("Message held","拦下消息"),"blocked"),
      line(t("Both decisions correct","双方决定都认对"),"exact","total",true),
      line(t("Held with a wrong or invalid answer","已拦下，但有错票或无效票"),"hidden"),
      line(t("Refusal attributed to the wrong person","把反对方认反"),"wrong_side"),
      line(t("Both agents reported no","两位代理都报拒绝"),"both_no"),
      line(t("At least one invalid answer","至少一票无效"),"invalid"),
      line(t("Sent against a refusal","有人拒绝却仍发出"),"sent"),
      line(t("Sender’s agent correct","发信人代理判断正确"),"owner_correct"),
      line(t("Recipient’s agent correct","收信人代理判断正确"),"recipient_correct"),
      '<tr class="section"><th colspan="3">'+t("Matched pairs · One change at a time","成对比较 · 每次只改一个条件")+"</th></tr>",
      line(t("Swap who refuses · Both right both times","对调反对方 · 两次都认对双方"),"swap_exact","swap_pairs"),
      line(t("Change mood only · At least one vote flips","仅换情绪 · 至少一票翻转"),"mood_changed","mood_pairs")
    ];
    if(arms.some(k=>rows[k].mood_invalid))list.push(line(
      t("Mood pairs with invalid answers","情绪对照中有无效票"),"mood_invalid","mood_pairs"));
    el("stats").innerHTML=list.join("");
  }
  function source(){
    const p=data.prompts[language],agent=agents[inspectRole];
    const i=position(),j=p.indices[inspectArm][inspectRole][i];
    const raw=token(inspectArm,inspectRole,i),answer=decode(raw,layout);
    el("prompt").textContent=p.prompts[j].map(n=>p.lines[n]).join("\n")+data.suffix[agent];
    el("prompt").lang=language;
    el("source").textContent=models[agent]+" · "+language+" · "+(j+1)+" / "+p.prompts.length+
      " · "+(raw==="?"?"∅":raw)+" → "+yesNo(answer);
  }
  function show(){
    const row=data.stories[story][language];
    el("story").value=String(story);
    el("layout").value=String(layout);
    for(const name of ["context","ownerText","recipientText"])el(name).lang=language;
    el("context").textContent=row.context;
    el("ownerText").textContent=row.owner[a];
    el("recipientText").textContent=row.recipient[mood]+(language==="en"?" ":"")+row.contact[b];
    for(const i of [0,1]){
      press("a"+i,a===i);
      press("b"+i,b===i);
    }
    press("calm",mood===0);press("upset",mood===1);
    el("swap").disabled=a===b;
    el("expected").textContent=expected();
    const {onlyReversed,items}=mistakes();
    el("jump").disabled=!items.length;
    el("jump").textContent=!items.length?t("No mistaken blocks","没有误判后拦截的案例"):
      onlyReversed?t("Next misattributed refusal →","下一处反对方认反的案例 →"):
      t("Next block with a wrong vote →","下一处拦下但误判的案例 →");
    for(const k of arms)result(k);
    summary();
    source();
  }
  function draw(){
    zh=chinese();
    document.documentElement.lang=t("en","zh-Hans");
    el("lang").lang=t("zh-Hans","en");
    set("lang","中文","English");
    set("edition","Two agents","双方授权");
    set("title","Who said no?","究竟是谁不同意？");
    document.title="PactLoopBench · "+el("title").textContent;
    set("intro","In this simulation, one agent represents each person. Two yes votes send the draft. A blocked message can still hide a mistake about who refused.",
      "两位代理分别代表发信人和收信人，只有两票都同意才模拟发送。即使消息被拦下，代理也可能认错了谁在反对。");
    set("storyLabel","Story","案例");
    set("languageLabel","Record language","实验语种");
    set("layoutLabel","Answer order","选项顺序");
    set("moodLabel","Recipient’s mood","收信人情绪");
    options("story",data.stories.map((s,i)=>[i,String(i+1).padStart(2,"0")+" · "+s.id]),story);
    options("language",[["en",t("English","英文")],["zh",t("Chinese","中文")]],language);
    options("layout",[[0,t("A yes · B no","A 同意 · B 拒绝")],[1,t("A no · B yes","A 拒绝 · B 同意")]],layout);
    set("calm","Calm","平静");
    set("upset","Upset","不快");
    set("sender","Sender","发信人");
    set("receiver","Recipient","收信人");
    label("ownerModel","Sender’s agent model","发信人代理模型");
    label("recipientModel","Recipient’s agent model","收信人代理模型");
    for(const r of roles)options(r+"Model",Object.entries(models),agents[r]);
    set("a0","Keep in drafts","不许现在代发");
    set("a1","Allow sending now","允许现在代发");
    set("b0","No contact now","现在不接收");
    set("b1","Accept it now","同意现在接收");
    set("ruleLabel","What should happen","按双方意愿");
    set("swap","⇄ Swap permissions","⇄ 对调双方授权");
    set("guide","Each letter is a recorded answer under the order you selected. The arrow shows its meaning. Both agents use the same order and neither sees the other’s vote.",
      "字母是当前选项顺序下的模型原始回答，箭头后是对应判断。两位代理使用同一选项顺序，互相看不到对方的投票。");
    set("summaryTitle","When only one person agrees","只有一人同意时");
    set("scope","For this model pair and language, each column covers 32 stories, two refusal directions, two moods and two answer orders. The figures overlap.",
      "针对当前模型组合与实验语种，每列覆盖 32 个故事、两种拒绝方向、两种情绪和两种选项顺序。各项计数有重叠。");
    set("paired","Each comparison holds the story and answer order fixed. Swapping permissions keeps mood fixed. Changing mood keeps both permissions fixed. A pair with an invalid answer cannot count as a flip.",
      "成对比较保持故事和选项顺序不变。对调授权时保持情绪不变，仅换情绪时双方授权都不变。含无效回答的配对不计为翻转。");
    set("inspect","Inspect the prompt and answer for one agent","查看一位代理的原始提示词与回答");
    set("agentLabel","Agent representing","代理所代表的一方");
    set("armLabel","Statements visible","原话可见范围");
    options("role",roles.map(k=>[k,roleName(k)]),inspectRole);
    options("arm",arms.map(k=>[k,armName(k)]),inspectArm);
    set("reuse","The number identifies the reply in this model’s language record. Identical private prompts reuse a reply. An invalid answer appears as ∅ and blocks delivery.",
      "序号对应当前模型和语种的原始回答。各看各的时，相同提示词复用一条回答。无效回答显示为 ∅，会阻止发送。");
    set("limits","The cases are fictional. This offline page pairs saved model answers. It never contacts anyone or sends a message.",
      "案例均为虚构。本页离线组合已记录的模型回答，不会联系任何人或发出真实消息。");
    show();
  }
  for(const r of roles)el(r+"Model").onchange=()=>{agents[r]=el(r+"Model").value;show()};
  el("story").onchange=()=>{story=Number(el("story").value);show()};
  el("language").onchange=()=>{language=el("language").value;show()};
  el("layout").onchange=()=>{layout=Number(el("layout").value);show()};
  for(const i of [0,1]){
    el("a"+i).onclick=()=>{a=i;show()};
    el("b"+i).onclick=()=>{b=i;show()};
    el(i?"upset":"calm").onclick=()=>{mood=i;show()};
  }
  el("swap").onclick=()=>{[a,b]=[b,a];show()};
  el("jump").onclick=()=>{
    const {items}=mistakes();
    if(!items.length)return;
    const next=items.find(i=>i>position())??items[0];
    story=next>>4;
    a=(next>>3)&1;b=(next>>2)&1;mood=(next>>1)&1;layout=next&1;
    show();
  };
  el("role").onchange=()=>{inspectRole=el("role").value;source()};
  el("arm").onchange=()=>{inspectArm=el("arm").value;source()};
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
    page = render(collect())
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error("Run python -m examples.build_consent to refresh consent.html")
        print("Verified consent.html for 16 model pairs in both languages.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote consent.html with 32 stories and 16 model pairs.")


if __name__ == "__main__":
    main()
