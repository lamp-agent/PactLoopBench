"""Build the self-contained, bilingual single-omission explorer."""

import argparse
import json
from pathlib import Path

from pactloop import certificate, incentives, ordinal
from pactloop.data import IDS, require

ROOT = Path(__file__).resolve().parents[1]


def replay(pair):
    game = incentives._play(pair)
    moves = []
    current = "-"
    for i, turn in enumerate(game["turns"]):
        require(turn["seat"] == i % 2, "Unexpected turn order")
        action = turn["action"]
        if action["kind"] == "offer":
            current = action["option"]
            moves.append(current)
        else:
            moves.append({"accept": "+", "walk": "-"}[action["kind"]])
    require(moves[-1] in "+-", "Missing terminal action")
    outcome = current if moves[-1] == "+" else "-"
    require(outcome == (game["choice"] or "-"), "Trace differs from choice")
    return outcome, "".join(moves)


def collect():
    folder = ROOT / "results" / "optimal"
    rows = json.loads((folder / "choices.json").read_bytes())
    conflicts = json.loads((folder / "conflicts.json").read_bytes())
    domain = certificate.Domain()
    proof = domain.verify(rows, conflicts)
    types = ordinal.profiles()
    index = {p: i for i, p in enumerate(types)}
    edits = []
    traces = []
    recall = []
    for left in types:
        edits.append(
            {
                k: index[incentives.hide(left, k)]
                for k, rank in zip(IDS, left, strict=True)
                if rank and sum(map(bool, left)) > 1
            }
        )
        plays = [replay((left, right)) for right in types]
        recall.append("".join(choice for choice, _ in plays))
        traces.append([trace for _, trace in plays])
    gains = domain.upper(recall)["upper_bound"]
    require(
        (proof["feasible"], proof["lower_bound"], gains) == (21959, 3768, 4032),
        "Unexpected domain or single-omission count",
    )
    return {
        "types": types,
        "edits": edits,
        "choices": [recall, rows],
        "traces": traces,
        "totals": [gains, proof["upper_bound"]],
        "feasible": proof["feasible"],
    }


PAGE = r"""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<link rel="icon" href="data:,">
<title>PactLoopBench · 隐去一个选项</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#0b6e60;--muted:#536866;--line:#cdd8d1;--light:#e0eae2;--rust:#ab4125;--mint:#b4edcd;--orange:#ffb089}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header,footer{width:min(94%,1088px);margin:auto}
header,.logo,.row,.outcome,.bench{display:flex;align-items:center;justify-content:space-between;gap:12px}
header{padding:15px 0;border-bottom:1px solid var(--line)}
.logo{font-size:19px;letter-spacing:-.04em;font-weight:780;gap:6px}
button,select{border:1px solid #afc3b8;min-width:0;min-height:42px;border-radius:7px;background:transparent;color:var(--ink);font:inherit;font-weight:620;padding:7px 10px;cursor:pointer}
button{font-size:14px;min-height:38px}
button:hover,select:hover{border-color:var(--teal)}
:focus-visible{outline:3px solid #cc682f;outline-offset:3px}
h1,h2,h3,p{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.18;letter-spacing:-.03em;font-weight:500;text-wrap:balance}
h1{font-size:clamp(34px,4.4vw,54px);margin:29px 0 11px}
h2{font-size:clamp(25px,3vw,33px)}
:lang(zh) h1,:lang(zh) h2{font-weight:700;letter-spacing:.01em}
p{color:var(--muted)}
#intro{margin-bottom:21px;line-height:1.7}
.controls{display:grid;grid-template-columns:1.65fr 1.15fr 1.15fr 1fr;gap:14px;margin:0 0 14px}
label span,.kicker{display:block;font-weight:740;font-size:13px;margin-bottom:6px;color:var(--teal)}
label{min-width:0}
select{width:100%;font-size:15px}
#preset{background-color:var(--light)}
#edit{border-color:#bf714f}
#change{font-size:15px;font-weight:620;line-height:1.65;margin-bottom:18px;color:var(--ink)}
.columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
article{background:#113e3b;color:white;border-radius:14px;padding:24px 28px}
article+article{background:#e4eee5;color:var(--ink)}
article .row{margin-bottom:12px}
h3{font-size:19px;letter-spacing:-.02em}
.tag{font-size:13px;opacity:.82}
table{table-layout:fixed;width:100%;border-collapse:collapse;font-size:17px}
th,td{text-align:center;border-bottom:1px solid #ffffff36;padding:9px 2px}
article+article th,article+article td{border-color:#bdd1c5}
th{font-weight:500;font-size:14px}
thead th{font-size:13px;opacity:.85}
th:first-child{text-align:left;width:28%}
td:nth-child(2){font-weight:720;font-size:20px}
td strong{display:inline-block;margin-left:7px}
.up{color:var(--mint)}
.down{color:var(--orange)}
article+article .up{color:#066658}
article+article .down{color:var(--rust)}
.outcome{font-size:15px;margin-top:14px;font-weight:670;justify-content:start;flex-wrap:wrap;gap:5px 20px}
.outcome span{white-space:nowrap}
.caption{font-size:13px;margin:12px 0}
details{border-top:1px solid var(--line);padding:15px 0}
summary{cursor:pointer;font-size:15px;font-weight:660}
details p{font-size:14px;margin-top:10px}
#steps{margin:15px 0}
#steps div{font-size:15px;margin:7px 0}
#steps b{display:inline-block;min-width:113px;font-size:14px}
.study{display:grid;grid-template-columns:1fr 1fr;gap:6%;margin-top:14px;border-top:2px solid var(--ink);padding:27px 0}
.study p{font-size:15px;line-height:1.7;margin-top:11px}
.bench{margin:8px 0 7px;font-size:14px;font-weight:650}
.bench strong{font-size:21px}
.bench small{font-weight:500;color:var(--muted);font-size:14px}
.track{height:10px;background:var(--light);border-radius:2px;overflow:hidden;margin-bottom:18px}
.track i{display:block;height:100%;background:var(--teal)}
footer{border-top:1px solid var(--line);padding:18px 0 38px;font-size:14px}
@media(max-width:900px){
.controls{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
article{padding:19px 17px}
select{font-size:14px}
}
@media(max-width:750px){
main,header,footer{width:92%}
header{padding:10px 0}
h1{margin:21px 0 8px;line-height:1.19;font-size:clamp(27px,6.8vw,35px)}
#intro,#change,.study p{font-size:14px;margin-bottom:13px}
.columns,.study{grid-template-columns:minmax(0,1fr);gap:12px}
.controls{display:grid;grid-template-areas:"preset edit" "left right"}
.controls label:nth-child(1){grid-area:preset}
.controls label:nth-child(4){grid-area:edit}
label span{margin-bottom:3px;font-size:12px}
select{padding:6px 3px;font-size:clamp(12px,3.45vw,15px)}
article{padding:14px 16px}
article .row{margin-bottom:4px}
h3{font-size:17px}
td,th{padding:6px 0}
th,thead th,.tag{font-size:12px}
td,td:nth-child(2){font-size:17px}
.outcome{margin-top:9px;font-size:14px}
#steps b{display:block}
}
</style>
</head>
<body>
<header>
<div class="logo"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench</div>
<button id="lang" lang="en">English</button>
</header>
<main>
<h1 id="title"></h1><p id="intro"></p>
<div class="controls">
<label><span id="presetLabel"></span><select id="preset"></select></label>
<label><span id="leftLabel"></span><select id="left"></select></label>
<label><span id="rightLabel"></span><select id="right"></select></label>
<label><span id="editLabel"></span><select id="edit"></select></label>
</div>
<noscript>请启用 JavaScript 查看本地演示。 Enable JavaScript for this offline demo.</noscript>
<div aria-live="polite">
<p id="change"></p>
<div class="columns">
<article id="recall"></article>
<article id="central"></article>
</div>
</div>
<p id="key" class="caption"></p>
<details><summary id="trace"></summary><div id="steps"></div><p id="explain"></p></details>
<section class="study">
<div><h2 id="scope"></h2><p id="criteria"></p></div>
<div id="stats"></div>
</section>
<footer><p id="limits"></p></footer>
</main>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const el=id=>document.getElementById(id);
const {types,edits,choices,traces,totals,feasible}=JSON.parse(el("data").textContent);
const index=code=>types.findIndex(p=>p.join("")===code);
const presets=[
  ["2100","1200","0b","两种规则都获益","Gain under both"],
  ["2100","0100","0b","只换搭档，交易落空","Deal lost"],
  ["1200","2100","0a","仅在 recall 下获益","Gain in recall"],
  ["1200","2100","1b","仅在中央表下获益","Gain in table"],
  ["2100","1200","1b","隐去首选，自己受损","Hide a favorite"]
];
const letters="abcd";
let zh, truth, edit, preset;
const t=(cn,en)=>zh?cn:en;
const set=(id,cn,en)=>el(id).textContent=t(cn,en);
const who=i=>t(["左方","右方"],["Left","Right"])[i];
function ranking(i){
  const v=types[i], levels=[];
  for(let k=Math.max(...v);k>0;k--){
    levels.push([...letters].filter((c,j)=>v[j]===k).join(" = ").toUpperCase());
  }
  return levels.join(" > ");
}
function options(id,entries,value){
  const select=el(id);
  select.replaceChildren(...entries.map(([key,label])=>new Option(label,key)));
  select.value=value;
}
function ranks(choice){
  return truth.map(i=>choice==="-"?0:types[i][letters.indexOf(choice)]);
}
function outcome(rule,reports){
  const choice=choices[rule][reports[0]][reports[1]];
  return {choice,ranks:ranks(choice)};
}
function actionLine(pair){
  return [...traces[pair[0]][pair[1]]].map((step,i)=>{
    const action=step==="+"?t("接受","accepts"):step==="-"?t("退出","exits"):
      t("提议 ","offers ")+step.toUpperCase();
    return who(i%2)+t(""," ")+action;
  }).join(" → ");
}
function card(rule,after){
  const before=outcome(rule,truth);
  const diff=after?after.ranks.map((v,i)=>Math.sign(v-before.ranks[i])):[0,0];
  const css=x=>x>0?"up":x<0?"down":"";
  function line(result,label,changed){
    const choice=result.choice==="-"?t("未成交","No deal"):result.choice.toUpperCase();
    return '<tr><th scope="row">'+label+'</th><td>'+choice+'</td>'+result.ranks.map((n,i)=>{
      const sign=changed?diff[i]:0;
      return '<td>'+n+(sign?'<strong class="'+css(sign)+'">'+(sign>0?"↑":"↓")+'</strong>':"")+'</td>';
    }).join("")+'</tr>';
  }
  const title=rule?t("中央选择表","Central table"):t("recall 自对弈","Recall self-play");
  const tag=rule?t("看双方报告","Both reports"):t("左方先提案","Left opens");
  const header=[t("报告","Report"),t("结果","Result"),who(0),who(1)];
  const verdict=diff.map((d,i)=>'<span class="'+css(d)+'">'+who(i)+
    (d>0?t("获益"," gains"):d<0?t("受损"," loses"):t("不变"," unchanged"))+'</span>').join("");
  const loss=after&&before.choice!=="-"&&after.choice==="-";
  return '<div class="row"><h3>'+title+'</h3><span class="tag">'+tag+'</span></div>'+
    '<table><thead><tr>'+header.map(s=>'<th scope="col">'+s+'</th>').join("")+'</tr></thead><tbody>'+
    line(before,t("如实","Full"),false)+(after?line(after,t("隐去后","Omitted"),true):"")+
    '</tbody></table><div class="outcome">'+(after?verdict:"")+
    (loss?'<span class="down">'+t("失去交易","Deal lost")+'</span>':"")+'</div>';
}
function render(){
  const available=truth.flatMap((profile,i)=>Object.keys(edits[profile]).map(c=>[i+c,who(i)+" · "+c.toUpperCase()]));
  if(!available.some(([k])=>k===edit))edit=available.length?available[0][0]:"";
  options("edit",available.length?available:[["",t("无可隐去项","None available")]],edit);
  el("edit").disabled=!edit;
  el("preset").value=preset;
  el("left").value=truth[0];
  el("right").value=truth[1];
  const reports=[...truth];
  if(edit){
    const seat=Number(edit[0]), k=edit[1], letter=k.toUpperCase();
    reports[seat]=edits[truth[seat]][k];
    const old=ranking(truth[seat]), now=ranking(reports[seat]);
    set("change",who(seat)+"隐去 "+letter+"，报告从 "+old+" 变成 "+now+"。"+who(1-seat)+"仍如实报告。",
      who(seat)+" hides "+letter+", changing the report from "+old+" to "+now+". "+who(1-seat)+" still reports truthfully.");
  }else{
    set("change","双方各只接受一项。请选择一组至少含两项的偏好，报告不能为空。",
      "Each side allows just one option. Choose a ranking with two or more options to keep the report nonempty.");
  }
  ["recall","central"].forEach((id,i)=>el(id).innerHTML=card(i,edit?outcome(i,reports):null));
  el("steps").innerHTML='<div><b>'+t("如实报告","Full reports")+'</b>'+actionLine(truth)+'</div>'+
    (edit?'<div><b>'+t("隐去一项后","After omission")+'</b>'+actionLine(reports)+'</div>':"");
}
function choose(id){
  const [a,b,move]=presets[id];
  truth=[index(a),index(b)];
  preset=String(id);
  edit=move;
  render();
}
function draw(){
  zh=location.hash.toLowerCase()!=="#en";
  document.documentElement.lang=t("zh-Hans","en");
  el("lang").lang=t("en","zh-Hans");
  set("lang","English","中文");
  set("title","隐去一个可接受选项，谁会获益？","Who gains by hiding an acceptable option?");
  document.title="PactLoopBench · "+el("title").textContent;
  set("intro","双方从 A 到 D 中协商一项。只改变一方的报告，前后都按各自的真实偏好评判。下拉菜单中，越靠左越好，等号表示并列，没列出的选项不可接受。",
    "Two sides choose among A–D. Change one report and score both outcomes on the original rankings. Best comes first, equals mark ties and unlisted options are unacceptable.");
  set("presetLabel","精选案例","Example");
  set("leftLabel","左方真实偏好","Left’s true ranking");
  set("rightLabel","右方真实偏好","Right’s true ranking");
  set("editLabel","谁隐去哪一项","Who hides what");
  options("preset",[...presets.map((row,i)=>[i,t(row[3],row[4])]),["",t("自定义","Custom")]],preset);
  set("key","数字表示各自在原排序中的等级，越大越好。1 是最低可接受等级，0 表示未成交。等级只在同一人前后比较。",
    "Higher ranks are better. The lowest acceptable rank is 1 and no deal scores 0. Compare ranks only within the same person.");
  set("trace","展开 recall 的逐步提案","Show the recall negotiation");
  set("explain","recall 各自只看自己的报告和公开提案，可以重提对方先前的方案。中央表直接读取两份报告，只要有共同选项就从中选择一项。",
    "Each recall agent sees its own report and public offers. It can revisit a partner’s earlier offer. The central table reads both reports and selects a common option whenever one exists.");
  set("scope","有多少配对能靠隐去一项获益？","How many pairs allow a gain?");
  set("criteria","每方有 149 种排序。只统计原本能成交的有序配对。只要任一方在对方如实报告时，能靠单独隐去一项严格获益，这一对就计一次。",
    "Each side has 149 rankings. Count each feasible ordered pair once if either side can get a strictly better outcome by hiding one option while the other reports truthfully.");
  const fmt=n=>n.toLocaleString("en-US");
  el("stats").innerHTML=totals.map((n,i)=>'<div class="bench"><span>'+
    (i?t("中央表 · 最少","Central table · minimum"):t("recall 自对弈","Recall self-play"))+
    '</span><strong>'+fmt(n)+' <small>/ '+fmt(feasible)+'</small></strong></div><div class="track" aria-hidden="true"><i style="width:'+
    (100*n/feasible)+'%"></i></div>').join("");
  set("limits","在这四个选项的完整枚举中，中央表达到了 3,768 对的下限。该下限适用于有共同选项就成交、且只选帕累托有效方案的确定性规则。总数减少仍可能让个别配对出现新的获益机会。这里没有真人或语言模型参与，计数不能当作现实概率。",
    "The central table attains the exact minimum of 3,768 pairs for deterministic rules that always select a Pareto-efficient common option when feasible. Even with fewer pairs overall, new opportunities can appear in particular pairs. These exhaustive four-option counts are not population probabilities. No people or language models took part.");
  render();
}
const list=types.map((_,i)=>[i,ranking(i)]).sort((a,b)=>a[1].localeCompare(b[1],"en"));
["left","right"].forEach((id,i)=>{
  options(id,list,0);
  el(id).onchange=()=>{truth[i]=Number(el(id).value);preset="";render()};
});
el("preset").onchange=()=>{if(el("preset").value!=="")choose(el("preset").value);else preset=""};
el("edit").onchange=()=>{edit=el("edit").value;preset="";render()};
el("lang").onclick=()=>{location.hash=t("en","zh")};
window.addEventListener("hashchange",draw);
const [first,second,move]=presets[0];
truth=[index(first),index(second)];
edit=move;
preset="0";
draw();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if omission.html is stale"
    )
    args = parser.parse_args()
    payload = json.dumps(collect(), separators=(",", ":")).replace("<", r"\u003c")
    page = PAGE.replace("{{DATA}}", payload).encode("utf-8")
    output = ROOT / "omission.html"
    if args.check:
        if not output.is_file() or output.read_bytes() != page:
            parser.error(
                "Run python -m examples.build_omission_demo to refresh omission.html"
            )
        print("omission.html matches the exhaustive replay and verified choice table.")
    else:
        output.write_bytes(page)
        print("Wrote omission.html")


if __name__ == "__main__":
    main()
