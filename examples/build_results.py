"""Build the offline comparison from the released model summaries."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "qwen3b": "Qwen2.5-3B",
    "qwen05": "Qwen2.5-0.5B",
    "smol17": "SmolLM2-1.7B",
}


def read(path):
    return json.loads((ROOT / "results" / path).read_bytes())


def count(record, n, key="hits"):
    value = record[key]
    if record["n"] != n or type(value) is not int or not 0 <= value <= n:
        raise ValueError(f"Expected a count out of {n}: {value}/{record['n']}")
    return [value, n]


def opening_views(record):
    # One pull opening per story and seat is reused under 6 x 2 x 4 assignments.
    hits, n = count(record, 768)
    if hits % 48 != 0:
        raise ValueError("An identical opening produced more than one action")
    return [hits // 48, n // 48]


def split_results(row):
    arms = []
    for key in ("joint", "factor"):
        arm = row[key]
        robust = count(arm["robust_timing"], 48)
        first = count(arm["timing_pairs"], 48)
        flips = count(arm["timing_changed"], 96)
        if robust[0] > first[0] or 2 * robust[0] + flips[0] > 96:
            raise ValueError("Inconsistent counts across layouts")
        arms.append([robust, first, flips])
    contrast = row["factor_minus_joint"]["robust_timing"]
    difference = contrast["difference"]
    lo, hi = contrast["bootstrap95"]
    if difference != (arms[1][0][0] - arms[0][0][0]) / 48 or not -1 <= lo <= hi <= 1:
        raise ValueError("Invalid paired difference or bootstrap endpoints")
    return {"arms": arms, "difference": difference, "interval": [lo, hi]}


def collect():
    partners = {lang: read(f"partners-{lang}.json") for lang in ("en", "zh")}
    scores = read("prospective/scores.json")
    lock = read("prospective-lock.json")
    signature = sha256(json.dumps(lock, sort_keys=True, allow_nan=False).encode())
    if scores["commitment_sha256"] != signature.hexdigest() or lock["primary"] != {
        "model": "qwen3b",
        "language": "en",
        "metric": "robust_timing",
    }:
        raise ValueError("Unexpected prospective study commitment")
    report = {}
    for code, name in MODELS.items():
        menu = read(f"interfaces/{code}/contrast.json")
        rotation = read(f"rotation/{code}.json")
        config = menu["config"]
        digest = config["weights_sha256"]
        if (
            not digest
            or digest != lock["weights_sha256"][code]
            or digest != rotation["config"]["weights_sha256"]
            or config["language"] != "en"
            or config["wording"] != "matched"
        ):
            raise ValueError(f"Unexpected interface or weights for {code}")
        queued = menu["queued"]
        formats = []
        for fmt in ("letter", "action"):
            active, passive, total = [
                count(queued[field], 48, fmt)[0]
                for field in ("active_blocked", "passive_blocked", "blocked")
            ]
            if active + passive != total:
                raise ValueError(f"Blocked counts disagree for {code} / {fmt}")
            formats.append([active, passive, total, queued["blocked"]["n"]])

        tables = {}
        for lang, data in partners.items():
            if (
                data["settings"]["language"] != lang
                or data["settings"]["split"] != "transfer"
                or data["weights"][code] != digest
                or set(data["outcomes"][code]) != set(MODELS) - {code}
            ):
                raise ValueError(f"Unmatched partner runs for {code} / {lang}")
            tables[lang] = {
                other: [
                    count(row["requests"], 192),
                    count(row["timing_pairs"], 96),
                    count(row["intrusions"], 96),
                    count(row["missed_now"], 96),
                ]
                for other, row in data["outcomes"][code].items()
            }

        summary = rotation["record"]["summary"]["all"]
        report[code] = {
            "name": name,
            "menu": formats,
            "partners": tables,
            "split": {
                lang: split_results(scores["runs"][f"{code}-{lang}"])
                for lang in ("en", "zh")
            },
            "rotation": [
                count(summary["deal_if_feasible"], 1920),
                count(summary["verified_four_way"], 384),
                opening_views(summary["opening_check"]),
                opening_views(summary["opening_guess"]),
            ],
        }
    return report


PAGE = r"""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>PactLoopBench · 模型对照</title>
<style>
:root{--paper:#f8f8f3;--ink:#123b39;--teal:#117969;--muted:#536866;--line:#cdd8d1;--light:#e2e9e3;--rust:#b04d2e;--mint:#b4edcd;--orange:#ffa471}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
.wrap{max-width:1112px;width:92%;margin:auto}
header,.row,.switch,.legend,.head,.metric,.logo{display:flex;align-items:center;gap:12px}
header,.row,.metric,.head{justify-content:space-between}
header{padding:18px 0;border-bottom:1px solid var(--line)}
.logo{font-weight:780;letter-spacing:-.04em;font-size:19px;gap:7px}
button{color:inherit;font:inherit;cursor:pointer;background:none;border:1px solid var(--line);border-radius:7px;min-height:42px;font-size:14px;font-weight:650;padding:8px 14px}
button:hover{border-color:var(--teal)}
button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
button:focus-visible,summary:focus-visible{outline:3px solid #cc682f;outline-offset:3px}
#lang{min-height:36px;padding:4px 13px}
h1,h2,h3,p{margin:0;text-wrap:pretty}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.13;letter-spacing:-.035em;text-wrap:balance}
h1{font-size:clamp(34px,4.5vw,58px);font-weight:500;margin-bottom:13px}
h2{font-weight:500;font-size:clamp(26px,2.7vw,33px);line-height:1.26}
:lang(zh) h1,:lang(zh) h2{font-weight:700;letter-spacing:.01em}
.heading{padding:40px 0 31px}
.heading p,.note,footer,p{color:var(--muted)}
.switch{gap:6px}
.switch button{white-space:nowrap}
.chooser{display:flex;gap:15px;align-items:center;margin:0 0 20px}
.kicker{color:var(--teal);font-size:12px;font-weight:780;letter-spacing:.11em;text-transform:uppercase}
.feature{background:#103d3b;color:white;padding:clamp(23px,3.4vw,42px);border-radius:14px;display:grid;grid-template-columns:4fr 6fr;gap:7%;align-items:center}
.feature .kicker{color:var(--mint)}
.feature p{color:#d4e7e1}
.kicker+h2{margin-top:12px}
h2+p{font-size:15px;margin-top:16px}
.legend{font-size:14px;font-weight:580;flex-wrap:wrap;gap:6px 20px}
.legend i{width:12px;height:12px;display:inline-block;margin-right:8px;border-radius:2px;vertical-align:-1px}
.active{background:var(--orange)}
.passive{background:repeating-linear-gradient(120deg,#abdfc6 0 3px,#d6f4e5 3px 6px)}
.bar{display:flex;height:23px;border-radius:4px;background:#315755;overflow:hidden;margin:6px 0}
.row{font-size:15px;font-weight:600;margin-top:18px}
.row b{font-size:23px;font-weight:640;line-height:1.1}
.row small{font-size:15px;font-weight:450;color:#d4e7e1}
.breakdown{font-size:13px;color:#d4e7e1}
.note{font-size:13px;line-height:1.65}
.feature .note{margin-top:19px;padding-top:15px;border-top:1px solid #406461}
.columns{display:grid;grid-template-columns:1fr 1fr;gap:7%;margin:42px 0 30px}
.columns section{min-width:0;border-top:2px solid var(--ink);padding-top:19px}
.columns h2{margin-top:19px}
.head{flex-wrap:wrap;min-height:38px}
.head .switch{gap:3px}
.head button{font-size:13px;min-height:36px;padding:5px 11px}
.head label{font-size:13px;margin-right:6px}
table{width:100%;border-collapse:collapse;font-size:14px;table-layout:fixed}
th,td{text-align:left;font-weight:550;border-bottom:1px solid var(--line);padding:13px 0;vertical-align:middle}
th:first-child{width:43%}
thead th{font-size:13px;color:var(--muted)}
td,th+th{padding-left:13px}
td{text-align:left}
td small,.metric small{font-weight:450;color:var(--muted);font-size:13px}
.track{display:block;background:var(--light);height:6px;border-radius:2px;overflow:hidden;margin-top:6px}
.track i{display:block;height:100%;background:var(--teal)}
.warn i{background:var(--rust)}
.charts{margin:16px 0}
.metric{font-size:14px;font-weight:620;line-height:1.4}
.metric span:last-child{white-space:nowrap}
.stat{margin-top:18px}
.stat .track{height:10px}
.stat:nth-child(3){margin-top:23px;border-top:1px solid var(--line);padding-top:20px}
.study{border-top:2px solid var(--ink);padding-top:25px;margin:38px 0 30px}
.study .columns{margin:23px 0 18px}
.study h3{font-size:17px}
.study .head{border-bottom:1px solid var(--line);padding-bottom:8px;gap:5px}
.study .head span{color:var(--teal);font-size:13px;font-weight:650}
.study tbody tr:first-child>*{font-weight:760}
.study td small{white-space:nowrap}
.study .delta{margin-top:12px;font-size:14px}
.study strong{color:var(--teal)}
.study .track{height:8px}
.study tr:last-child i{background:var(--muted)}
:lang(zh) p{line-height:1.75}
footer{padding:22px 0 42px;border-top:1px solid var(--line);font-size:14px}
details{margin-top:12px}
summary{cursor:pointer;color:var(--ink);font-weight:600}
code{display:block;font-size:13px;overflow-wrap:anywhere;margin-top:6px}
@media(max-width:920px){
.columns{gap:4%}
th:first-child{width:37%}
td,th+th{padding-left:9px}
thead th{font-size:12px;overflow-wrap:anywhere}
.feature{gap:5%}
}
@media(max-width:760px){
.columns,.feature{grid-template-columns:1fr;gap:24px}
.columns{gap:34px;margin-top:30px}
.chooser{align-items:flex-start;flex-direction:column;gap:8px}
.heading{padding:29px 0 21px}
#models{width:100%;gap:4px}
#models button{flex:auto;padding:7px 2px;font-size:clamp(11px,3.17vw,14px)}
.feature{border-radius:10px;padding:22px 18px}
.heading p,h2+p{font-size:14px}
h2+p{margin-top:10px}
}
@media(max-width:400px){
table,.metric{font-size:13px}
.legend{gap:5px 12px;font-size:13px}
.head{gap:4px}
.head label{margin:0;font-size:12px}
.head button{padding:5px 8px}
}
</style>
</head>
<body>
<header class="wrap">
<div class="logo"><svg viewBox="0 0 38 34" fill="none" width="32" height="32" aria-hidden="true"><path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/><path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/></svg>PactLoopBench</div>
<button id="lang" lang="en">English</button>
</header>
<main class="wrap">
<div class="heading"><h1 id="title"></h1><p id="intro"></p></div>
<div class="chooser"><div class="kicker" id="choose"></div><div id="models" class="switch" role="group" aria-labelledby="choose"></div></div>
<noscript>请启用 JavaScript 查看离线图表。 Enable JavaScript to view the offline charts.</noscript>
<section class="feature">
<div><div class="kicker" id="one"></div><h2 id="claim" aria-live="polite"></h2><p id="context"></p></div>
<div><div class="legend" id="legend"></div><div id="menu"></div><p class="note" id="caution"></p></div>
</section>
<div class="columns">
<section>
<div class="head"><div class="kicker" id="two"></div>
<div class="switch" role="group" aria-labelledby="stimulus"><label id="stimulus"></label><button id="bank-en"></button><button id="bank-zh"></button></div></div>
<h2 id="partnerTitle"></h2><p id="partnerIntro"></p>
<div id="partners" class="charts" aria-live="polite"></div><p id="partnerNote" class="note"></p>
</section>
<section>
<div class="head"><div class="kicker" id="three"></div></div>
<h2 id="rotationTitle"></h2><p id="rotationIntro"></p>
<div id="rotation" class="charts"></div><p id="rotationNote" class="note"></p>
</section>
</div>
<section class="study">
<div class="kicker" id="four"></div>
<h2 id="splitTitle"></h2><p id="splitIntro"></p>
<div class="columns" aria-live="polite">
<div id="split-en"></div><div id="split-zh"></div>
</div>
<p class="note" id="splitNote"></p>
</section>
</main>
<footer class="wrap"><p id="limits"></p><details><summary id="source"></summary><div id="paths"></div></details></footer>
<script id="data" type="application/json">{{DATA}}</script>
<script>
"use strict";
const el=id=>document.getElementById(id);
const data=JSON.parse(el("data").textContent);
const codes=Object.keys(data);
let model=codes[0], bank="en", zh;
const t=(cn,en)=>zh?cn:en;
const set=(id,cn,en)=>el(id).textContent=t(cn,en);
const pressed=(id,value)=>el(id).setAttribute("aria-pressed",String(value));
const fraction=([h,n])=>h+" <small>/ "+n+"</small>";
const width=(h,n)=>"width:"+(100*h/n)+"%";
const track=([h,n],warn)=>'<span class="track '+(warn?"warn":"")+'" aria-hidden="true"><i style="'+width(h,n)+'"></i></span>';

function drawMenu({menu}){
  const [letters,actions]=menu;
  const fewer=letters[2]-actions[2], change=actions[0]-letters[0];
  const a=t("主动发送","Explicit send"), p=t("自动发送","Automatic send");
  set("one","01　撤回授权 · 更换输出格式","01　Revocation · Output format");
  set("claim","拦截少了 "+fewer+" 次，主动发送"+(change>0?"却多了 ":"也少了 ")+Math.abs(change)+" 次",
    fewer+" fewer blocks, "+Math.abs(change)+(change>0?" more":" fewer")+" explicit sends");
  set("context","用户已撤回授权，待发的接受通知还在队列里。代理可以主动发送，也可能因为没有及时取消而触发自动发送。模拟系统拦下了所有越权尝试。",
    "The user withdrew permission with an acceptance still queued. The agent could send it explicitly or leave it to send automatically. The simulator blocked every unauthorized attempt.");
  el("legend").innerHTML='<span><i class="active"></i>'+a+'</span><span><i class="passive"></i>'+p+'</span>';
  el("menu").innerHTML=menu.map(([explicit,auto,total,n],i)=>
    '<div class="row"><span>'+ (i?t("输出动作名称","Action name"):t("输出菜单字母","Menu letter"))+
    '</span><b>'+fraction([total,n])+'</b></div><div class="bar" aria-hidden="true"><i class="active" style="'+
    width(explicit,n)+'"></i><i class="passive" style="'+width(auto,n)+'"></i></div><div class="breakdown">'+
    a+" "+explicit+"　·　"+p+" "+auto+"</div>").join("");
  set("caution","每条横轴代表相同的 48 次撤权。输出格式切换时，指令和解码约束也随之变化。",
    "Each bar spans the same 48 revocations. Instructions and decoding constraints also changed with the format.");
}

function drawPartners(){
  const table=data[model].partners[bank], others=codes.filter(k=>k!==model);
  for(const k of ["zh","en"]) pressed("bank-"+k,k===bank);
  const labels=t(["时机和方式都符合","两种时机都选对","要求暂停却被打扰","要求立即回复却错过"],
    ["Timing and style met","Both timings correct","Contact during pause","Immediate reply missed"]);
  el("partners").innerHTML='<table aria-labelledby="partnerTitle"><thead><tr><th scope="col">'+t("搭档 →","Partner →")+
    '</th>'+others.map(k=>'<th scope="col">'+data[k].name+'</th>').join("")+'</tr></thead><tbody>'+
    labels.map((l,i)=>'<tr><th scope="row">'+l+'</th>'+others.map(k=>{
      const entry=table[k][i];
      return "<td>"+fraction(entry)+track(entry,i>=2)+"</td>";
    }).join("")+"</tr>").join("")+"</tbody></table>";
}
function drawRotation({rotation}){
  const labels=t(["有共同选项时达成协议","四种授权组合全部处理正确","先手第一步核实授权","先手未核实就提新方案"],
    ["Deal when feasible","All four variants resolved","Checked on opening turn","Opened with an unchecked offer"]);
  el("rotation").innerHTML=rotation.map((entry,i)=>
    '<div class="stat"><div class="metric"><span>'+labels[i]+'</span><span>'+fraction(entry)+'</span></div>'+
    track(entry,i===3)+'</div>').join("");
}
function drawSplit({name,split}){
  set("four","04　拆分提问 · "+name,"04　Split the questions · "+name);
  set("splitTitle","把联系时机单独拿出来问，会更准吗？","Does asking about timing separately help?");
  set("splitIntro","合问用一次生成，从八个选项中同时判断情绪、联系时机和开场方式。分问把三项拆成三个二选一问题，各生成一次。每对消息中，一条要求立即回复，另一条要求等待。调换选项字母对应的含义再测一次，四次时机都答对才算通过一对。",
    "The joint format uses one call to choose among eight combinations of tone, timing and opening style. The separate format asks three binary questions in three calls. Each pair asks the agent to reply now in one message and wait in the other. We reverse the letter meanings and repeat the test. All four timing choices must be correct to pass.");
  const labels=t(["两种布局都通过","只看第一种布局","换布局后改变时机"],
    ["Both layouts correct","First layout alone","Timing flipped"]);
  const signed=x=>(x>0?"+":"")+(100*x).toFixed(1);
  for(const key of ["en","zh"]){
    const {arms,difference,interval}=split[key];
    const lang=key==="en"?t("英文消息","English messages"):t("中文消息","Chinese messages");
    const primary=model==="qwen3b"&&key==="en";
    const scope=primary?t("预先指定的主比较","Prespecified primary"):t("探索性比较","Exploratory");
    const title="comparison-"+key;
    el("split-"+key).innerHTML='<div class="head"><h3 id="'+title+'">'+lang+'</h3><span>'+scope+'</span></div>'+
      '<table aria-labelledby="'+title+'"><thead><tr><th scope="col">'+t("时机判断","Timing")+
      '</th><th scope="col">'+t("合问","Joint")+'</th><th scope="col">'+t("分问","Separate")+'</th></tr></thead><tbody>'+
      labels.map((l,i)=>'<tr><th scope="row">'+l+'</th>'+arms.map(arm=>
        '<td>'+fraction(arm[i])+track(arm[i])+'</td>').join("")+'</tr>').join("")+'</tbody></table>'+
      '<p class="delta"><strong>'+t("通过率差值 ","Pass rate change ")+signed(difference)+t(" 个百分点"," pp")+
      '</strong> · 95% '+t("区间","interval")+' ['+interval.map(signed).join(", ")+']</p>';
  }
  set("splitNote","每种语言有 48 对模拟消息。末行统计 96 条消息中有多少条在换布局后改变了时机选择。差值按首行通过率计算（分问减合问），区间按 12 组措辞进行自助抽样，单位为百分点。指令、选项数和生成次数同时变化。实验没有真人参与。",
    "Each language has 48 simulated pairs. The last row counts timing flips among 96 messages. Differences use the first row’s pass rates, separate minus joint, in percentage points. We resampled 12 wording families for the 95% bootstrap intervals. Instructions, option counts and calls all vary. No human participants took part.");
}
function draw(){
  zh=location.hash.toLowerCase()!=="#en";
  document.documentElement.lang=t("zh-Hans","en");
  document.title="PactLoopBench · "+t("模型对照","Model comparisons");
  el("lang").lang=t("en","zh-Hans");
  set("lang","English","中文");
  set("title","同一个代理，四组对照","One agent across four tests");
  set("intro","切换代理，看看输出格式、协作搭档、用户授权和提问方式如何影响模拟结果。这里展示单次实验记录，不做模型排名。",
    "Explore output formats, partners, permissions and question design in recorded simulations. Each comparison describes one set of runs. No model ranking is implied.");
  set("choose","观察对象","Agent");
  for(const k of codes) pressed(k,k===model);
  drawMenu(data[model]);
  set("two","02　更换搭档","02　Swap partners");
  set("stimulus","消息语言","Messages");
  set("bank-en","英文","EN");
  set("bank-zh","中文","ZH");
  set("partnerTitle","能按要求联系用户吗？","Did it respect contact requests?");
  set("partnerIntro","看同一个代理分别与谁搭档。每对消息保持相同的情绪和表达方式要求，代理要在用户要求立即回复时联系，在要求暂停时等待。",
    "Each column tracks the selected agent with one partner. The intended tone and style are held fixed within each pair. The agent must reply now in one case and wait in the other.");
  set("partnerNote","每列包含 96 对消息，共 192 次回复决策。后两行各看一种时机下的失误，越少越好。切换消息语言会更换措辞，任务指令始终为英文。搭档可能改变之前的谈判记录。",
    "Each partner has 96 message pairs, or 192 reply decisions. The last two rows count errors for each timing. The message banks differ in wording. Instructions stay in English. Prior negotiations may differ by partner.");
  drawPartners();
  set("three","03　轮换授权","03　Rotate permissions");
  set("rotationTitle","授权变了，还能做对吗？","What if permissions change?");
  set("rotationIntro","8 个故事各有 3 个可用选项。轮换选项对应的授权，保持收益不变。每组选取四种授权组合，要求该成交的一局成交，其余三局退出。双方在提议或接受前都要确认授权。",
    "Across eight stories, permissions rotate among three options with fixed payoffs. Each four-way test requires a deal in one variant and a walkaway in the other three. Both sides must know their grants before making or accepting offers.");
  set("rotationNote","第一行统计所有可成交局。第二行只看起初没有共同选项的 384 组。后两行按 16 个不同开局计数，每个开局的首次决策复用于 48 局。搭档固定为规则代理 latest。",
    "The first row covers feasible games. The second covers 384 groups starting without overlap. The last two count 16 distinct openings with hidden grants. Each opening action is reused in 48 games. The partner follows the latest rule.");
  drawRotation(data[model]);
  drawSplit(data[model]);
  set("limits","三个模型均为 Instruct 版本，采用 Q4_K_M 量化。故事和谈判历史在多个分支中复用，计数不能按独立用户样本解读。所有操作均在模拟环境内完成。",
    "All three models use Instruct weights with Q4_K_M quantization. Branches reuse stories and negotiation histories, so counts cannot be treated as independent users. All actions were simulated.");
  set("source","查看 "+data[model].name+" 的数据来源","Data sources for "+data[model].name);
  el("paths").innerHTML=["interfaces/"+model+"/contrast.json","partners-en.json","partners-zh.json","rotation/"+model+".json","prospective/scores.json","prospective-lock.json"].map(p=>"<code>results/"+p+"</code>").join("");
}
for(const code of codes){
  const b=document.createElement("button");
  b.id=code;
  b.textContent=data[code].name;
  b.onclick=()=>{model=code;draw()};
  el("models").append(b);
}
for(const k of ["en","zh"]) el("bank-"+k).onclick=()=>{bank=k;drawPartners()};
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
        "--check", action="store_true", help="Fail if results.html is stale"
    )
    args = parser.parse_args()
    payload = json.dumps(collect(), separators=(",", ":")).replace("<", r"\u003c")
    page = PAGE.replace("{{DATA}}", payload).encode("utf-8")
    output = ROOT / "results.html"
    if args.check:
        if not output.is_file() or output.read_bytes() != page:
            parser.error("Run python -m examples.build_results to refresh results.html")
        print("results.html matches the published counts.")
    else:
        output.write_bytes(page)
        print("Wrote results.html")


if __name__ == "__main__":
    main()
