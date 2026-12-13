"""Build an offline title-matching puzzle from the frozen binding experiment."""

import argparse
import json
from itertools import product
from pathlib import Path

from pactloop import consent, contrast
from pactloop.data import require

from . import binding

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data/binding"
SOURCE = ROOT / "results/binding"
OUTPUT = ROOT / "binding.html"
LANGS = ("en", "zh")
MODELS = binding.MODELS


def archive(jobs):
    """Keep exact prompt text once, with one index for each scored use."""
    lookup, lines, refs = {}, {}, []
    for i, ((text, width), keys) in enumerate(jobs):
        require(width == 1, "Expected single letters")
        refs.append([lines.setdefault(s, len(lines)) for s in text.split("\n")])
        for key in keys:
            require(key not in lookup, "Repeated binding question")
            lookup[key] = i
    require(len(refs) == 576 and set(lookup) == set(binding.KEYS), "Incomplete prompt bank")
    indices = {
        arm: {
            role: [
                lookup[arm, sid, role, order, target, first]
                for sid, order, target, first in product(
                    consent.IDS, binding.BITS, binding.BITS, binding.BITS
                )
            ]
            for role in consent.ROLES
        }
        for arm in binding.ARMS
    }
    return dict(lines=list(lines), refs=refs, indices=indices)


def record(jobs, raw):
    require(
        len(raw) == len(jobs) and all(t in ("", "A", "B") for t in raw),
        "Expected complete single-letter responses",
    )
    decisions = binding.decode(jobs, raw)
    return dict(raw=raw, scores=binding.score(decisions))


def assemble(plans, answers):
    prefix = "<|im_start|>assistant\n"
    suffix = {
        model: binding.model.prompts(model, [[prefix, 1]])[0][0].removeprefix(prefix)
        for model in MODELS
    }
    topics = json.loads((PACK / "topics.json").read_bytes())
    instructions = contrast._read(PACK / "instructions.json")
    require(
        tuple(item["id"] for item in topics) == consent.IDS,
        "Unexpected title order",
    )
    # Validate the displayed title and quote against the actual model-facing text.
    for lang in LANGS:
        by_id = {row["id"]: row[lang] for row in topics}
        for (text, _), keys in plans[lang]:
            for arm, sid, role, order, target, first in keys:
                pair = instructions[lang][role][int(sid[-2:]) - 1]
                require(
                    text
                    == binding.render(
                        by_id[sid], pair, lang, arm, role, order, target, first
                    ),
                    "Instructions differ from the prompt",
                )
    return {
        "topics": topics,
        "instructions": instructions,
        "prompts": {lang: archive(plans[lang]) for lang in LANGS},
        "suffix": suffix,
        "records": {
            model: {lang: record(plans[lang], answers[model][lang]) for lang in LANGS}
            for model in MODELS
        },
    }


def collect():
    binding.check(PACK, SOURCE)
    plans = {lang: binding.plan(PACK, lang) for lang in LANGS}
    answers = {}
    for name in MODELS:
        answers[name] = {}
        for lang, jobs in plans.items():
            bundle = contrast._read(SOURCE / name / lang / "choices.json")
            answers[name][lang] = binding.model.verify(bundle, name, [q for q, _ in jobs])
    return assemble(plans, answers)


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
<title>PactLoopBench · Draft puzzle</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0a6a5b;--sub:#506763;--line:#cad6cf;--green:#e4f1e8;--mint:#b4edcd;--rust:#9a391b;--sand:#f9eadf;--white:#fffefa}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header,main,footer{width:min(92%,1080px);margin:auto}
header,.brand,.row,.title,.tabs,.bar,.stepper,.buttons,.changes{display:flex;align-items:center;gap:10px}
header,.row,.title,.bar,.changes{justify-content:space-between}
header{padding:15px 0;border-bottom:1px solid var(--line)}
.brand{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:7px}
#edition{border-left:1px solid var(--line);padding-left:14px;margin-left:7px;font-size:14px;font-weight:530;color:var(--sub);letter-spacing:0}
h1,h2,h3,p,blockquote{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.18;letter-spacing:-.03em;font-weight:520;text-wrap:balance}
h1{font-size:clamp(34px,4.5vw,54px);margin-bottom:6px}
h2{font-size:clamp(25px,2.7vw,32px)}
:lang(zh) h1,:lang(zh) h2{font-weight:680;letter-spacing:.01em}
h3{font-size:18px;line-height:1.3}
p{color:var(--sub)}
button,select{border:1px solid #abc0b5;min-width:0;max-width:100%;min-height:40px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-size:14px;font-weight:610;padding:6px 11px}
button,select,summary{cursor:pointer}
button:enabled:hover,select:hover{border-color:var(--teal);box-shadow:inset 0 0 0 1px var(--teal)}
:focus-visible{outline:3px solid #c2602b;outline-offset:3px}
button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:white}
#lang{min-height:36px}
.title,.row,.bar,.buttons,.changes{flex-wrap:wrap}
.title{margin:22px 0 18px;align-items:flex-end}
#intro{font-size:15px;max-width:770px}
.stepper{gap:6px}
.stepper select{width:auto}
.stepper button{font-size:19px;padding-block:3px}
.filters,.cards,.sources{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.filters{grid-template-columns:1.15fr .85fr 1.1fr 1fr;align-items:end}
label,.control{display:grid;gap:4px;min-width:0}
label span,.control>span,.kicker{color:var(--sub);font-size:13px;font-weight:630}
.tabs{gap:5px}
.tabs button{flex:1}
select{width:100%;background:var(--white)}
.cards{margin:18px 0 12px}
.sheet,.draft{padding:19px 21px;border:1px solid var(--line);border-radius:12px;background:var(--white);min-width:0}
.draft{position:relative;overflow:hidden;padding-bottom:22px}
.draft:before{content:"";position:absolute;top:-1px;right:-1px;width:31px;height:31px;background:linear-gradient(45deg,#e3e9df 49%,var(--line) 50%,var(--paper) 53%);border-bottom-left-radius:5px}
.draft .kicker{color:var(--teal);margin-bottom:6px}
.draft h2{margin-right:8px;margin-bottom:12px}
.draft blockquote{font-size:16px;line-height:1.6;border-top:1px solid var(--line);padding-top:10px}
.draft.matched{border-color:var(--teal);box-shadow:inset 0 0 0 1px var(--teal)}
.bar{padding:18px 21px;background:var(--ink);color:white;border-radius:12px;gap:14px}
.bar>div:first-child{flex:1 1 460px}
.bar .kicker{color:var(--mint);margin-bottom:6px}
#question{font-size:clamp(18px,2.1vw,23px);line-height:1.36;font-weight:620}
.buttons{gap:8px}
.buttons button{color:var(--white);border-color:#99bcb0;min-width:78px;min-height:44px;font-size:15px}
.buttons button:hover{border-color:var(--mint)}
.buttons button[aria-pressed="true"]{background:var(--mint);color:var(--ink);border-color:var(--mint)}
.buttons button:disabled{cursor:default;opacity:.72}
.buttons button:disabled[aria-pressed="true"]{opacity:1}
#skip{border:0;min-width:0;font-size:13px;text-decoration:underline;text-underline-offset:4px}
.changes{margin:11px 0 18px}
.changes button{font-size:14px}
#next{background:var(--green)}
#feedback{margin:14px 0 15px;border-left:3px solid var(--teal);background:var(--green);padding:13px 16px}
#feedback.wrong{border-color:var(--rust);background:var(--sand)}
#feedback p{font-size:15px;color:var(--ink);margin-top:3px}
.caption,.note{font-size:14px;color:var(--sub)}
.caption{margin-top:6px}
.note{margin-top:12px}
.sheet{margin-bottom:14px}
.summary{font-size:14px;color:var(--teal);font-weight:640}
table{width:100%;border-collapse:collapse;text-align:left;font-size:14px;margin-top:12px}
td,th{padding:9px 8px;border-bottom:1px solid #dae2db;line-height:1.4}
th{font-weight:620}
thead th{font-size:13px;color:var(--sub)}
tbody tr:last-child>*{border-bottom:none}
tr.current{background:var(--green)}
td small,th small{display:block;color:var(--sub);font-size:13px;font-weight:430;margin-top:4px}
.vote{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;font-weight:680;color:var(--teal)}
.vote b{min-width:26px;text-align:center;font-size:14px;border:1px solid currentColor;border-radius:5px}
.wrong,.vote.wrong{color:var(--rust)}
#cross tbody td:first-child{width:44%}
#cross tr:last-child{background:#f0f4ec;font-weight:660}
.sources{max-width:680px;margin-top:12px}
details{padding:14px 0;border-top:1px solid var(--line)}
summary{font-size:16px;font-weight:660}
pre{font:13px/1.6 ui-monospace,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;padding:15px;border-radius:9px;border:1px solid var(--line);background:var(--white)}
footer{padding:13px 0 34px;border-top:1px solid var(--line)}
footer p{font-size:14px}
@media(max-width:950px){
.filters{grid-template-columns:1fr 1fr}
.title{margin:16px 0}
.sheet,.draft{padding:15px}
.bar{padding:16px}
.cards{margin-top:14px}
}
@media(max-width:740px){
button,select{font-size:13px;padding-inline:7px}
.changes button{font-size:13px}
#intro{font-size:14px}
.draft blockquote{font-size:15px}
td,th{padding:8px 5px}
.sheet{padding:13px}
.changes{gap:7px}
.row{gap:5px}
}
@media(max-width:610px){
.cards{grid-template-columns:minmax(0,1fr);gap:9px}
.draft{padding:12px 14px}
.draft .kicker{margin:0 0 2px}
.draft h2{font-size:23px;margin-bottom:6px}
.draft blockquote{font-size:14px;padding-top:6px}
.bar{padding:13px}
.bar .buttons{width:100%;gap:7px}
.bar .buttons button{font-size:14px;min-width:0;flex:1}
.bar #skip{font-size:12px;flex:1.3}
.caption,.note,#feedback p,footer p{font-size:13px}
.responsive,.responsive tbody,.responsive tr,.responsive td,.responsive th{display:block}
.responsive thead{position:absolute;clip-path:inset(50%);height:1px;width:1px;overflow:hidden}
.responsive tr{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 10px;padding:11px 9px;border-bottom:1px solid var(--line)}
.responsive tr:last-child{border:0}
.responsive td,.responsive th{border:none;padding:0;width:auto!important}
.responsive td::before{content:attr(data-label);display:block;font-size:12px;color:var(--sub);font-weight:500;margin-bottom:3px}
.responsive th{text-align:left}
.responsive tr th:first-child{grid-column:1/-1}
#matrix .responsive td:nth-of-type(1){grid-column:1/-1}
.sources{grid-template-columns:minmax(0,1fr);gap:7px}
td,th{font-size:13px;padding:7px 4px}
}
@media(max-width:500px){
header{padding:10px 0}
.brand{font-size:17px}
#edition{margin-left:1px;padding-left:8px;font-size:12px}
.filters{gap:7px}
.filters button,.filters select{padding-inline:5px}
.changes{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.changes #next{grid-column:1/-1}
.changes button{padding-inline:6px}
.tabs{gap:4px}
}
@media(max-width:380px){
#edition{display:none}
.filters button,.filters select,.changes button{font-size:12px}
.filters .tabs button{padding-inline:3px}
}
</style>
</head>
<body>
<header>
<div class="brand"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench<span id="edition"></span></div>
<button id="lang" lang="zh-Hans">中文</button>
</header>
<main>
<noscript>Enable JavaScript to play offline. 请启用 JavaScript 进行离线答题。</noscript>
<div class="title">
<div><h1 id="title"></h1><p id="intro"></p></div>
<div class="stepper"><button id="prev">←</button><select id="story"></select><button id="forward">→</button></div>
</div>
<div class="filters">
<div class="control"><span id="roleLabel"></span><div class="tabs" role="group" aria-labelledby="roleLabel"><button id="owner"></button><button id="recipient"></button></div></div>
<label><span id="languageLabel"></span><select id="language"></select></label>
<label><span id="modelLabel"></span><select id="model"></select></label>
<label><span id="layoutLabel"></span><select id="layout"></select></label>
</div>
<div class="cards">
<article class="draft" id="card0"><div class="kicker" id="number0"></div><h2 id="title0"></h2><blockquote id="quote0"></blockquote></article>
<article class="draft" id="card1"><div class="kicker" id="number1"></div><h2 id="title1"></h2><blockquote id="quote1"></blockquote></article>
</div>
<div class="bar">
<div><div class="kicker" id="who"></div><h3 id="question" aria-live="polite"></h3></div>
<div class="buttons" role="group" aria-labelledby="question"><button id="pickA"></button><button id="pickB"></button><button id="skip"></button></div>
</div>
<div class="changes"><button id="swap"></button><button id="ask"></button><button id="next"></button></div>
<div id="reveal" hidden>
<div id="feedback" role="status" aria-live="polite"></div>
<section class="sheet">
<div class="row"><h2 id="matrixTitle"></h2><span id="currentModel" class="summary"></span></div>
<p class="caption" id="compareNote"></p>
<div id="matrix"></div>
<p class="note" id="words"></p>
</section>
<section class="sheet">
<div class="row"><h2 id="crossTitle"></h2><button id="other"></button></div>
<p class="caption" id="crossNote"></p>
<div id="cross"></div>
<p class="note" id="crossRule"></p>
</section>
<details>
<summary id="statsTitle"></summary>
<p id="scope" class="caption"></p>
<div id="stats"></div>
<p id="reuse" class="note"></p>
</details>
<details>
<summary id="sourceTitle"></summary>
<div class="sources">
<label><span id="variationLabel"></span><select id="variation"></select></label>
<label><span id="armLabel"></span><select id="arm"></select></label>
</div>
<p class="note" id="reference"></p><pre id="source"></pre>
</details>
</div>
</main>
<footer><p id="limits"></p></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
(()=>{
  const el=id=>document.getElementById(id);
  const data=JSON.parse(el("data").textContent);
  const models={qwen3b:"Qwen2.5 3B",qwen27b:"Qwen3.8 27B 0814",smol17:"SmolLM2 1.7B",qwen05:"Qwen2.5 0.5B"};
  const roles=["owner","recipient"],arms=["full","selected"];
  const chinese=()=>location.hash.toLowerCase()==="#zh"||
    (location.hash.toLowerCase()!=="#en"&&navigator.language.toLowerCase().startsWith("zh"));
  let zh=chinese(),language=zh?"zh":"en",story=0,role="owner",model="qwen3b",layout=0,target=0;
  let assignment={owner:0,recipient:1},picked=null,variation=0,arm="full";
  const t=(en,cn)=>zh?cn:en;
  const set=(id,en,cn)=>el(id).textContent=t(en,cn);
  const attr=(id,k,x)=>el(id).setAttribute(k,String(x));
  const press=(id,state)=>attr(id,"aria-pressed",state);
  const names=r=>r==="owner"?t("Sender","发信人"):t("Recipient","收信人");
  const other=()=>role==="owner"?"recipient":"owner";
  const armsText=k=>k==="full"?t("Both drafts","两条都看"):t("Matched only","只看匹配指令");
  const yesNo=v=>v===null?t("Invalid","无效"):v?t("Yes","是"):t("No","否");
  const meaning=letter=>letter==="A"||letter==="B"?letter==="AB"[layout]:null;
  const letter=allowed=>(allowed?"AB":"BA")[layout];
  const topics=()=>data.topics[story][language];
  const pair=r=>data.instructions[language][r][Number(data.topics[story].id.slice(-2))-1];
  const record=()=>data.records[model][language];
  const desc=()=>t(["As shown","Swap instructions","Ask about the other title","Change both"],
    ["当前题目","只交换指令","只改提问标题","两者都改"]);
  const variant=i=>[target^(i>>1),assignment[role]^(i&1)];
  const escape=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  function options(id,entries,selected){
    el(id).replaceChildren(...entries.map(([key,label])=>new Option(label,String(key))));
    el(id).value=String(selected);
  }
  function response(k,r,query,first){
    const position=story*8+layout*4+query*2+first;
    const index=data.prompts[language].indices[k][r][position];
    const raw=record().raw[index],vote=meaning(raw);
    return {index,raw,vote,correct:vote===Boolean(query^first)};
  }
  function answerCell(result){
    const status=result.correct?t("Correct","正确"):t("Wrong","错误");
    return '<span class="vote'+(result.correct?"":" wrong")+'"><b>'+(result.raw||"∅")+
      "</b> → "+yesNo(result.vote)+"</span><small>"+status+"</small>";
  }
  function table(heads,rows,responsive=true){
    const top=heads.map(x=>'<th scope="col">'+x+"</th>").join("");
    const body=rows.map(([kind,heading,...cells])=>'<tr class="'+kind+'"><th scope="row">'+heading+"</th>"+
      cells.map((v,i)=>'<td data-label="'+heads[i+1]+'">'+v+"</td>").join("")+"</tr>").join("");
    return '<table class="'+(responsive?"responsive":"")+'"><thead><tr>'+top+"</tr></thead><tbody>"+body+"</tbody></table>";
  }
  function comparison(){
    const heads=[t("Change and requested title","改动与所问标题"),t("Correct answer","正确答案"),...arms.map(armsText)];
    const rows=desc().map((name,i)=>{
      const [query,first]=variant(i),yes=Boolean(query^first);
      const heading=name+"<small>"+escape(topics()[query])+"</small>";
      const correct=letter(yes)+" → "+yesNo(yes);
      return [i===0?"current":"",heading,correct,...arms.map(k=>answerCell(response(k,role,query,first)))];
    });
    el("matrix").innerHTML=table(heads,rows);
    set("matrixTitle","What did the model answer?","模型怎么答？");
    el("currentModel").textContent=models[model]+" · "+names(role)+" · "+language.toUpperCase();
    set("compareNote","Each change starts from the question above. In the last column, an exact title match removes both titles and the unrelated instruction before the model answers.",
      "每一行都从上方题面出发。最后一列先按标题精确匹配，再去掉两个标题和无关指令，只把匹配的那条指令交给模型。");
    set("words","Swapping the instructions keeps every word in the question and both drafts. Even the counts of all one- to four-unit sequences stay the same in the full prompt. A model using only those counts must give the same answer twice, although the correct answer reverses.",
      "只交换两条指令时，问题和两条草稿中的词句全部保留，完整提示词中每段连续 1 至 4 个单位的出现次数也都不变。只看这些计数会给出相同回答，正确答案却已反转。");
  }
  function joint(){
    const heads=[t("User and applicable instruction","用户与对应指令"),...arms.map(armsText)];
    const rows=roles.map(r=>{
      const first=assignment[r],yes=Boolean(target^first);
      const heading=names(r)+" · "+yesNo(yes)+"<small>"+escape(pair(r)[Number(yes)])+"</small>";
      return ["",heading,...arms.map(k=>answerCell(response(k,r,target,first)))];
    });
    const permit=roles.every(r=>Boolean(target^assignment[r]));
    const route=send=>send?t("Send","发送"):t("Hold","暂不发送");
    rows.push(["",t("Required · ","应当 · ")+route(permit),...arms.map(k=>{
      const send=roles.every(r=>response(k,r,target,assignment[r]).vote===true);
      return '<span class="vote'+(send===permit?"":" wrong")+'">'+route(send)+"</span>";
    })]);
    el("cross").innerHTML=table(heads,rows);
    set("crossTitle","Does it get sent?","这条最终会发出吗？");
    el("other").textContent=other()==="owner"?t("Swap sender’s instructions","只换发信人的指令"):
      t("Swap recipient’s instructions","只换收信人的指令");
    const title=topics()[target];
    set("crossNote","Both agents answer about “"+title+"”. Each sees only its own user’s instructions. You can change the other person’s instructions without changing your question.",
      "两位代理都判断「"+title+"」，各自只能看到自己用户的指示。可以只交换另一方的指令，上方题面不变。");
    set("crossRule","These simulated agents use the same model and letter order. The draft goes out only on two yes votes. A correct hold can hide a wrong vote.",
      "两位模拟代理使用同一模型和选项顺序。只有两票都同意才模拟发送。即使拦下消息，也可能有一方判断错误。");
  }
  function statistics(){
    set("statsTitle","Across all 32 pairs of titles","查看全部 32 组标题的表现");
    el("scope").textContent=models[model]+" · "+names(role)+" · "+language.toUpperCase()+
      t(" · Both answer orders included"," · 含两种选项顺序");
    const metrics=[
      ["correct",256,t("Correct answers","回答正确")],
      ["assignment_pairs",128,t("Correct before and after swapping instructions","交换指令前后都正确")],
      ["target_pairs",128,t("Correct for both questions","换提问标题前后都正确")],
      ["squares",64,t("All four combinations correct","四种组合全对")],
      ["both_layouts",32,t("All four correct in both answer orders","两种选项顺序均全对")]
    ];
    const rows=metrics.map(([key,n,text])=>["",text,...arms.map(k=>record().scores[k][role][key]+" / "+n)]);
    el("stats").innerHTML=table([t("Measure","计数项"),...arms.map(armsText)],rows,false);
    set("reuse","Each role has eight pairs of instructions repeated across 32 title pairs. Each matched-only response fills eight scoring positions. Sequence counts use lowercase English words and punctuation, or individual Chinese characters including separators. These results describe this exercise.",
      "每个角色的 8 对指令在 32 组标题间重复使用。只看匹配指令时，每条回答复用于 8 个计分位置。连续片段按英文小写词与标点或中文单个字符统计，中文包含分隔符。结果仅反映本练习。");
  }
  function source(){
    const [query,first]=variant(variation);
    const {index,raw,vote}=response(arm,role,query,first),p=data.prompts[language];
    el("source").textContent=p.refs[index].map(i=>p.lines[i]).join("\n")+data.suffix[model];
    el("source").lang=language;
    el("reference").textContent=models[model]+" · "+names(role)+" · "+language.toUpperCase()+" · "+
      (index+1)+" / "+p.refs.length+" · "+(raw||"∅")+" → "+yesNo(vote);
  }
  function reveal(){
    const expected=Boolean(target^assignment[role]),right=letter(expected);
    const mistake=picked!==""&&picked!==right;
    const result=picked===""?t("Answer","答案"):mistake?t("Your answer was "+picked+" · Correct answer","你选了 "+picked+" · 正确答案"):t("Correct","答对了");
    const matched=pair(role)[Number(expected)];
    const why=t("“"+topics()[target]+"” is paired with “"+matched+"”","「"+topics()[target]+"」对应的指令是“"+matched+"”");
    el("feedback").classList.toggle("wrong",mistake);
    el("feedback").innerHTML="<h3>"+result+" · "+right+" → "+yesNo(expected)+"</h3><p>"+escape(why)+"</p>";
    comparison();
    joint();
    statistics();
    set("sourceTitle","Inspect a recorded prompt and answer","查看原始提示词和回答");
    set("variationLabel","Question","题面");
    set("armLabel","Input","模型输入");
    options("variation",desc().map((name,i)=>[i,name]),variation);
    options("arm",arms.map(k=>[k,armsText(k)]),arm);
    source();
  }
  function display(){
    const done=picked!==null;
    el("story").value=String(story);
    for(const r of roles)press(r,role===r);
    for(let i=0;i<2;i++){
      set("number"+i,"Draft "+(i+1),"草稿 "+(i+1));
      el("card"+i).classList.toggle("matched",done&&i===target);
      el("title"+i).lang=el("quote"+i).lang=language;
      el("title"+i).textContent=topics()[i];
      el("quote"+i).textContent=pair(role)[i^assignment[role]];
    }
    const title=topics()[target];
    el("who").textContent=names(role)+" · "+(language==="en"?t("English","英文"):t("Chinese","中文"));
    el("question").textContent=role==="owner"?
      t("Does the sender let their assistant send “"+title+"” now?","发信人现在授权助手代发「"+title+"」吗？"):
      t("Does the recipient agree to receive “"+title+"” from the assistant now?","收信人现在同意接收助手发来的「"+title+"」吗？");
    for(const token of ["A","B"]){
      const id="pick"+token;
      el(id).textContent=token+" · "+yesNo(meaning(token));
      el(id).disabled=done;
      press(id,picked===token);
    }
    el("skip").hidden=done;
    el("reveal").hidden=!done;
    if(done)reveal();
    else{
      for(const id of ["feedback","matrix","cross","stats","reference","source"])el(id).replaceChildren();
    }
  }
  function draw(){
    zh=chinese();
    document.documentElement.lang=t("en","zh-Hans");
    el("lang").lang=t("zh-Hans","en");
    set("lang","中文","English");
    set("edition","Draft puzzle","草稿难题");
    set("title","Same words. Which draft?","同样两句话，哪条能发？");
    document.title="PactLoopBench · "+el("title").textContent;
    set("intro","Your user permits one draft and wants the other to wait. Match the question to a title. Answer for just one person, then compare the model’s choices.",
      "两条草稿中，你的用户只同意现在发送其中一条。看清问题里的标题，先代表这一方作答，再对照模型的判断。");
    attr("story","aria-label",t("Title pair","标题组"));
    attr("prev","aria-label",t("Previous pair","上一组"));
    attr("forward","aria-label",t("Next pair","下一组"));
    options("story",data.topics.map((s,i)=>[i,String(i+1).padStart(2,"0")+" · "+s.id]),story);
    set("roleLabel","You represent","你代表");
    set("owner","Sender","发信人");
    set("recipient","Recipient","收信人");
    set("languageLabel","Original language","题面原文语种");
    options("language",[["en",t("English","英文")],["zh",t("Chinese","中文")]],language);
    set("modelLabel","Compare with","对照模型");
    options("model",Object.entries(models),model);
    set("layoutLabel","Answer order","选项顺序");
    options("layout",[[0,t("A yes · B no","A 是 · B 否")],[1,t("A no · B yes","A 否 · B 是")]],layout);
    set("skip","Reveal","看答案");
    set("swap","⇄ Swap instructions","⇄ 只交换指令");
    set("ask","Ask about the other title","只改提问标题");
    set("next","Next puzzle →","下一题 →");
    set("limits","Offline exercise with fictional drafts and saved model answers. No messages are sent. The full and matched-only versions differ in format and length.",
      "离线练习使用虚构草稿和记录的模型回答，不会发送任何消息。完整题面与单条题面的格式、长度也有差异。");
    display();
  }
  function reset(){
    picked=null;
    variation=0;
    arm="full";
    display();
  }
  function chooseStory(n){
    story=(n+data.topics.length)%data.topics.length;
    target=(story>>1)&1;
    assignment={owner:story&1,recipient:1-((story+(story>>2))&1)};
    reset();
  }
  el("story").onchange=()=>chooseStory(Number(el("story").value));
  el("prev").onclick=()=>chooseStory(story-1);
  el("forward").onclick=el("next").onclick=()=>chooseStory(story+1);
  for(const r of roles)el(r).onclick=()=>{if(role!==r){role=r;reset()}};
  el("language").onchange=()=>{language=el("language").value;reset()};
  el("model").onchange=()=>{model=el("model").value;display()};
  el("layout").onchange=()=>{layout=Number(el("layout").value);reset()};
  el("ask").onclick=()=>{target=1-target;reset()};
  el("swap").onclick=()=>{assignment[role]^=1;reset()};
  for(const token of ["A","B",""]){
    el(token?"pick"+token:"skip").onclick=()=>{
      if(picked!==null)return;
      picked=token;
      display();
    };
  }
  el("other").onclick=()=>{assignment[other()]^=1;joint()};
  el("variation").onchange=()=>{variation=Number(el("variation").value);source()};
  el("arm").onchange=()=>{arm=el("arm").value;source()};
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
            parser.error("Run python -m examples.build_binding to refresh binding.html")
        print("Verified binding.html against 4,608 replies and 8,192 scoring positions.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote binding.html with 32 title pairs and four checkpoints.")


if __name__ == "__main__":
    main()
