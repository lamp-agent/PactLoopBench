"""Build the offline bilingual permission-check order viewer."""

import argparse
import json
from itertools import product
from pathlib import Path

from pactloop import consent, verification
from pactloop.data import digest, require

from . import consent_study as study

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/consent/verification.json"
OUTPUT = ROOT / "check-order.html"


def validate_pair(row):
    """Reconstruct the deterministic policies from each observed signature."""
    observed = row["retrospective"]
    counts = observed["signature_counts"]
    population = []
    for signature, sizes in counts.items():
        require(
            len(sizes) == 4 and all(type(n) is int and 0 <= n <= 64 for n in sizes),
            "Bad signature counts",
        )
        for label, n in enumerate(sizes):
            event = verification.Event("", signature, label // 2, label % 2)
            population.extend([event] * n)
    require(
        [sum(column) for column in zip(*counts.values(), strict=True)] == [64] * 4,
        "Expected 64 events in each permission cell",
    )
    exact = verification.frontier(population)
    require(digest(exact) == digest(observed), "Changed retrospective frontier")
    require(
        digest(verification.balanced_mix(exact["points"])) == digest(row["balanced_mix"]),
        "Changed policy mixture",
    )
    for key, choose in (
        ("always_owner", lambda _: "owner"),
        ("always_recipient", lambda _: "recipient"),
        ("fewer_yes", verification.fewer_yes),
    ):
        require(verification.replay(population, choose) == row[key], "Wrong order counts")
    blocks = row["by_block"]
    require(set(blocks) == set(consent.BLOCKS), "Missing test block")
    for entry in blocks.values():
        a, b = entry["owner"], entry["recipient"]
        require(
            type(a) is int
            and type(b) is int
            and 32 <= a <= 64
            and 32 <= b <= 64
            and 80 <= a + b <= 112
            and entry["total"] == a + b
            and entry["sent"] == 16,
            "Invalid held-out counts",
        )
    summed = {
        k: sum(entry[k] for entry in blocks.values())
        for k in ("owner", "recipient", "sent", "total")
    }
    require(summed == row["held_block"], "Held-out totals differ")


def validate(report):
    """A release requires all 16 ordered pairings in both languages."""
    expected = {f"{a}/{b}" for a, b in product(study.MODELS, repeat=2)}
    require(set(report["languages"]) == {"en", "zh"}, "Missing language")
    for lang, table in report["languages"].items():
        require(set(report["records"][lang]) == set(study.MODELS), "Missing model")
        require(set(table) == expected, "Incomplete model pairs")
        for row in table.values():
            validate_pair(row)


def render(report):
    validate(report)
    payload = json.dumps(report, ensure_ascii=False, separators=(",", ":"))
    return HTML.replace("__PAYLOAD__", payload.replace("<", r"\u003c")).encode("utf8")


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Whose permission should we check first? · PactLoopBench</title>
<style>
:root{--ink:#152d39;--muted:#546976;--teal:#006e68;--mint:#b8f0db;--paper:#f6f7f3;--line:#d8e1de;--mix:#b84c2f;--sky:#87c9fa;--panel:#102f3b}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 "Segoe UI",system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
button,select,input{font:inherit;color:inherit;cursor:pointer}
button,select{border:1px solid var(--line);background:white;border-radius:9px;padding:.55rem .75rem}
button:hover,select:hover{border-color:var(--teal);background:#f3fbf9}
:focus-visible{outline:3px solid #c3601d;outline-offset:4px}
button:disabled{cursor:default;opacity:.38}
button:disabled:hover{background:white;border-color:var(--line)}
a{color:var(--teal);text-underline-offset:4px}
.wrap{max-width:1200px;width:92%;margin:auto}
header{border-bottom:1px solid var(--line)}
header .wrap,.brand,.bar,.ruleHead,.legend,.axisControls,.number,.firstItem{display:flex;align-items:center}
header .wrap,.bar,.ruleHead,.number,.firstItem{justify-content:space-between;gap:14px}
header .wrap{min-height:66px}
.brand{gap:10px;font-weight:750;letter-spacing:-.03em;font-size:18px}
.brand svg{width:30px;height:30px}
header button{font-size:14px;padding:6px 16px;font-weight:650;background:transparent}
h1,h2,h3,p{margin:0}
h1{font:normal clamp(35px,4vw,55px)/1.12 Georgia,"Times New Roman",serif;letter-spacing:-.035em}
:lang(zh) h1{font-family:Georgia,"Songti SC",SimSun,serif;letter-spacing:0;font-weight:700}
h2{font-size:22px;letter-spacing:-.025em;line-height:1.28}
h3{font-size:17px;line-height:1.4}
.kicker,.small,label,.legend,.axisControls{font-size:14px}
.kicker,label,.tag{font-weight:650}
.kicker{color:var(--teal);letter-spacing:.08em;text-transform:uppercase;font-size:12px}
.muted,.small{color:var(--muted)}
.intro{padding:32px 0 23px}
.intro .kicker{margin-bottom:9px}
.intro p{margin-top:12px;max-width:925px;color:#405862}
.filters{display:grid;grid-template-columns:1fr 1fr 1fr;gap:20px;margin-bottom:21px}
.filters label{display:grid;gap:6px}
select{width:100%;font-size:16px;font-weight:500;min-height:43px}
.board{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(310px,1fr);border:1px solid var(--line);background:white;border-radius:19px;overflow:hidden}
.figure{padding:24px 26px 20px;min-width:0}
.legend{gap:11px 18px;flex-wrap:wrap;color:var(--muted);margin:12px 0 0}
.legend span{display:flex;gap:8px;align-items:center}
.legend i{width:10px;height:10px;display:block;border-radius:50%;border:2px solid var(--teal)}
.legend .chosen{background:var(--teal);box-shadow:0 0 0 3px #c8ede2}
.legend .diamond{border-color:var(--mix);transform:rotate(45deg);border-radius:1px;background:#ffefdd}
#plot{display:block;cursor:crosshair;width:100%;height:clamp(290px,24vw,345px);color:var(--muted);touch-action:pan-y;overflow:visible;user-select:none}
#plot text{font:12px "Segoe UI",system-ui,sans-serif;fill:currentColor}
#plot text.axis{font-size:13px;fill:var(--ink);font-weight:650}
#plot text.tagline{font-size:13px;fill:#fff;font-weight:700}
#plot text.diagonal{fill:#677c84;font-size:11px}
.axisControls{justify-content:center;gap:12px;padding-top:5px}
.axisControls button{width:42px;height:40px;padding:0;font-size:21px}
#point{width:100%;min-width:50px;accent-color:var(--teal)}
#position{min-width:66px;text-align:center;font-weight:650}
#hint{font-size:13px;margin-top:8px;text-align:center}
.focus{background:var(--panel);padding:26px 28px;color:#fff;display:flex;flex-direction:column;gap:18px}
.focus .kicker,.focus a{color:var(--mint)}
.focus .small{color:#cfdee3}
.focus .tag{color:var(--mint);background:#204854;padding:4px 9px;border-radius:6px;font-size:13px}
.focus .big{font-size:55px;font-weight:620;line-height:1.05;letter-spacing:-.04em}
.focus .number b{font-size:24px;line-height:1.2}
.focus .number span{font-size:15px}
.focus .line{border-top:1px solid #42616a;padding-top:16px}
.track{height:8px;background:#33525c;border-radius:5px;margin:8px 0 12px}
.track i{height:100%;border-radius:5px;display:block;background:var(--mint)}
.track .blue{background:var(--sky)}
.focus a{margin-top:auto;font-size:14px;font-weight:650}
.focus .firstItem{font-size:14px;margin-top:5px}
.firstItem b{min-width:32px;text-align:right}
.focus h3{color:white}
.choices{margin-top:18px;display:grid;grid-template-columns:1fr 1fr 1.25fr;gap:14px}
.jump,.mix,.section{background:white;border:1px solid var(--line);border-radius:15px}
.jump,.mix{text-align:left;padding:17px 19px;min-width:0}
.jump{display:flex;flex-direction:column;align-items:stretch;justify-content:space-between;gap:6px}
.jump[aria-pressed=true]{border-color:var(--teal);background:#e3f5ec;box-shadow:inset 0 0 0 1px var(--teal)}
.jump .bar{font-weight:680;line-height:1.32}
.jump .bar b{font-size:27px;color:var(--teal)}
.jump .hint{color:var(--teal);font-size:13px;font-weight:660}
.mix h3,.mix b,.mix .kicker{color:#983d26}
.mix p,.jump p{font-size:14px;padding:5px 0;color:var(--muted)}
.mix button{font-size:13px;padding:4px 8px;color:#933b26;background:#fff6eb;border-color:#e5cab9;margin:4px 6px 2px 0}
.mix button:hover{background:#ffe5c9}
.explanation{padding:12px 3px 0}
#tradeoff{font-weight:620;color:var(--ink)}
.section{padding:24px 28px;margin-top:22px;scroll-margin-top:10px}
.section h2{margin:5px 0 9px}
.section p{max-width:930px}
.section .small,.section p+p{margin-top:10px}
table{border-collapse:collapse;width:100%;font-size:15px;margin:15px 0 0}
th,td{text-align:right;border-bottom:1px solid var(--line);padding:10px 12px}
th{font-size:13px;color:var(--muted);font-weight:650;line-height:1.35}
th:first-child,td:first-child{text-align:left}
tbody th{font-size:15px;color:var(--ink)}
tr.highlight{background:#e9f6f0}
#order tbody td:first-child,#order tbody td:nth-child(2){font:600 15px/1.45 Consolas,monospace;letter-spacing:.18em}
#order tbody td:last-child{font-weight:650;color:var(--teal)}
details{margin-top:16px}
summary{cursor:pointer;font-weight:650;color:var(--teal)}
footer{padding:25px 0 48px}
footer p{max-width:900px;margin-top:10px}
[hidden]{display:none!important}
@media(max-width:940px){
  .wrap{width:94%}.figure,.focus,.section{padding:20px}
  .choices{grid-template-columns:1fr 1fr}.mix{grid-column:1/-1}
  .filters{gap:12px}.legend{font-size:13px}
}
@media(max-width:760px){
  .wrap{width:92%}
  .intro{padding-top:22px}.intro p{font-size:15px}
  header .wrap{min-height:56px}
  .board{grid-template-columns:100%}.figure,.section,.focus{padding:17px}
  .focus{gap:13px}.focus .big{font-size:42px}
  .filters{grid-template-columns:1fr 1fr;gap:10px}
  .filters label:last-child{grid-column:1/-1}
  select{padding:6px;min-width:0;text-overflow:ellipsis}
  .choices{gap:9px}.jump,.mix{padding:14px}
  .jump .bar{align-items:flex-start;flex-direction:column;gap:4px}
  .jump p,.mix p{font-size:13px}
  .legend{gap:6px 12px;font-size:12px}
  h2{font-size:19px}.small{font-size:13px}
  .axisControls{gap:6px}.axisControls button{min-width:36px}
  #plot{height:278px}
  .section table{table-layout:fixed;font-size:13px}
  th,td,tbody th{padding:9px 4px;font-size:12px;overflow-wrap:anywhere}
  #comparison th:first-child,#folds th:first-child{width:34%}
  #order th:last-child{width:29%}
}
@media(max-width:410px){
  .filters{grid-template-columns:1fr}
  .section,.figure,.focus{padding:13px}
  .jump{padding:11px}.brand{font-size:16px}
}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
</style>
</head>
<body>
<header><div class="wrap">
<div class="brand">
<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#006e68"/><path d="M7 22L16 13L25 9M16 13L24 22" fill="none" stroke="#b8f0db" stroke-width="2"/><g fill="#fff"><circle cx="7" cy="22" r="3"/><circle cx="25" cy="9" r="3"/><circle cx="24" cy="22" r="3"/></g></svg>
PactLoopBench</div>
<button id="ui" lang="zh" aria-label="Switch interface to Chinese">中文</button>
</div></header>
<main class="wrap">
<section class="intro">
<div class="kicker" data-zh="核验顺序实验　·　256 个模拟事件">Check order study　·　256 simulated events</div>
<h1 data-zh="先核对谁的授权？">Whose permission should we check first?</h1>
<p data-zh="模型投票只决定核对顺序，不能授权。模拟系统读取已存的准确授权记录。第一人拒绝就停止，同意才查另一人。只有双方都同意才模拟发送。">Model votes only set the order. They never grant permission. The simulation reads accurate, stored decisions. A refusal stops the check. A yes means checking the other record. Only two verified yeses permit a simulated send.</p>
</section>
<div class="filters">
<label><span data-zh="发信人代理模型">Sender model</span><select id="owner"></select></label>
<label><span data-zh="收信人代理模型">Recipient model</span><select id="recipient"></select></label>
<label><span data-zh="记录语种">Record language</span><select id="language">
<option value="en" data-zh="英文">English</option><option value="zh" data-zh="中文">Chinese</option>
</select></label>
</div>
<section class="board" aria-labelledby="tradeTitle">
<div class="figure">
<div class="bar"><h2 id="tradeTitle" data-zh="两个人的核对负担">How the workload shifts</h2><span id="count" class="small"></span></div>
<div class="legend">
<span><i></i><span data-zh="回看前沿">Retrospective frontier</span></span>
<span><i class="chosen"></i><span data-zh="选中策略">Selected</span></span>
<span><i class="diamond"></i><span data-zh="随机混合期望">Expected mix</span></span>
</div>
<svg id="plot" role="img" aria-labelledby="tradeTitle" aria-describedby="hint"></svg>
<div class="axisControls">
<button id="back" aria-label="Previous policy">←</button>
<input id="point" type="range" min="1" step="1" aria-label="Frontier policy" aria-describedby="hint">
<span id="position"></span><button id="forward" aria-label="Next policy">→</button>
</div>
<p class="small" id="hint" data-zh="点选图中的圆点，或聚焦滑块后用方向键切换。越靠左下，核对次数越少。">Pick a dot or focus the slider and use arrow keys. Lower and farther left means fewer reads.</p>
</div>
<aside class="focus" aria-live="polite" aria-atomic="true">
<div class="bar"><span class="kicker" data-zh="选中策略 · 回看">Selected in hindsight</span><span class="tag" id="policyId"></span></div>
<div class="bar"><b id="total" class="big"></b><span data-zh="次记录读取">total reads</span></div>
<div>
<div class="number"><span data-zh="发信人记录">Sender reads</span><b id="x"></b></div><div class="track"><i id="senderBar"></i></div>
<div class="number"><span data-zh="收信人记录">Recipient reads</span><b id="y"></b></div><div class="track"><i id="recipientBar" class="blue"></i></div>
<div class="number"><span data-zh="较多一方的次数">Higher count</span><b id="peak"></b></div>
</div>
<div class="line">
<h3 data-zh="256 个事件中的核对顺序">Order across 256 events</h3>
<div class="firstItem"><span data-zh="先查发信人">Sender first</span><b id="firstS"></b></div>
<div class="firstItem"><span data-zh="先查收信人">Recipient first</span><b id="firstR"></b></div>
<p class="small" id="early"></p>
</div>
<a href="#recipe" data-zh="查看每种投票组合的核对顺序 ↓">See which record to read first ↓</a>
</aside>
</section>
<div class="choices">
<button class="jump" id="lowTotal">
<span class="bar"><span data-zh="最小总量">Lowest total</span><b id="bestSum"></b></span>
<span class="small" id="sumSplit"></span><span class="hint" id="seeTotal"></span>
</button>
<button class="jump" id="lowMax">
<span class="bar"><span data-zh="最小化较大值">Lowest peak</span><b id="bestMax"></b></span>
<span class="small" id="maxSplit"></span><span class="hint" id="seeMax"></span>
</button>
<div class="mix">
<h3 data-zh="随机混合 · 最小化两边期望中的较大值">Mix to minimize the higher expected count</h3>
<p id="mixSummary"></p>
<div id="mixButtons"></div>
<p id="mixHelp"></p>
</div>
</div>
<p id="tradeoff" class="explanation"></p>
<p class="explanation small" data-zh="每个圆点代表一种回看策略。同一种投票组合总是先查同一方。对这些策略而言，要减少一人的读取次数，就得增加另一人的次数。实线方便追踪圆点，橙色虚线连接随机混合的两个策略。">Each dot is a policy chosen in hindsight. Each vote pattern always starts with the same person. On this frontier fewer reads for one person require more for the other. The solid line guides the eye. The orange dashed segment links any two policies in the mix.</p>
<section class="section" id="comparison">
<div class="kicker" data-zh="留出测试与固定规则">Held-out tests and fixed rules</div>
<h2 data-zh="如果事先不知道答案">Before seeing the answers</h2>
<p data-zh="下表独立于上面的回看选择。留出测试用三个主题组的 192 个事件学习先查谁，再对第四组的 64 个事件实测。每组轮流留出一次，合计 256 个事件。">These orders are evaluated separately from the retrospective selection above. The held-out rule learns from 192 events in three topic blocks, then runs on the remaining 64. Each block takes one turn as the test set, for 256 events in all.</p>
<table>
<thead><tr><th scope="col" data-zh="先查谁">First check</th><th scope="col" data-zh="发信人">Sender</th><th scope="col" data-zh="收信人">Recipient</th><th scope="col" data-zh="总量">Total</th><th scope="col" data-zh="较大值">Peak</th></tr></thead>
<tbody id="orders"></tbody>
</table>
<p id="observed" class="small"></p>
<details>
<summary data-zh="留出测试规则与各组结果">How the held-out rule works and scores by block</summary>
<p class="small" data-zh="对每种投票组合，在训练组里找出只有一人拒绝的事件，先查其中拒绝次数更多的一方。次数相同或没见过这种组合时，先查同意票较少的一方。同意票也一样多就先查发信人。">For each vote pattern, count training events with just one refusal. Check the person who refused more often first. On a tie or a new pattern, start with the side with fewer yes votes. Equal yes counts go to the sender.</p>
<table id="folds"><thead><tr><th scope="col" data-zh="留出组">Test block</th><th scope="col" data-zh="发信人">Sender</th><th scope="col" data-zh="收信人">Recipient</th><th scope="col" data-zh="总量">Total</th><th scope="col" data-zh="较大值">Peak</th></tr></thead><tbody id="blockRows"></tbody></table>
</details>
</section>
<section class="section" id="recipe">
<div class="kicker" data-zh="回看策略 · 依据全部 256 个事件的真值选出">Retrospective policy · chosen using all 256 known outcomes</div>
<h2 id="ruleTitle"></h2>
<p data-zh="每人的两位数字是模型在两套选项顺序下的投票，先是 A 表示同意，再是 B 表示同意。1 为同意，0 为拒绝，? 为无效。找到对应的行，按最后一列先核对一方。第一份记录同意，才核对另一方。">Each person's two digits are the model votes with A meaning yes, then B meaning yes. 1 means yes, 0 means no, and ? means invalid. Match both pairs of digits and check the record in the last column first. Read the second record only after a verified yes.</p>
<table id="order">
<thead><tr><th scope="col" data-zh="发信方票">Sender votes</th><th scope="col" data-zh="收信方票">Recipient votes</th><th scope="col" data-zh="事件数">Events</th><th scope="col" data-zh="先核对">Check first</th></tr></thead>
<tbody id="patterns"></tbody></table>
<p class="small" data-zh="只列出实际出现的投票组合。上图的两个最优值和随机混合都使用了这些事件的真实授权，只能说明回看时的权衡，不能当作在新案例上的表现。">Only observed patterns appear. The two optima and the mixture use the true permissions for these events. They describe the tradeoff in hindsight and give no estimate for new cases.</p>
</section>
</main>
<footer class="wrap small">
<strong data-zh="模拟实验，不会联系任何人。">Offline simulation. Nobody is contacted.</strong>
<p data-zh="32 个故事 × 4 种授权组合 × 2 种语气，共 256 个事件。每位代理只看自己用户的原话。两套选项顺序合并成一组四票。所有策略都使用准确、有效的已存记录，因此一律通过 64 次并拦下 192 次。统计的只是授权记录的读取次数，不含模型调用，也不衡量时间或隐私损失。">32 stories × four permission pairs × two tones give 256 events. Each representative sees only its own user's note. Both answer layouts contribute to one four-vote pattern. Accurate, current records guarantee 64 simulated sends and 192 blocks for every order. Counts cover only permission lookups. They exclude model calls and do not measure time or privacy loss.</p>
</footer>
<script id="data" type="application/json">__PAYLOAD__</script>
<script>
(() => {
"use strict";
const $=id=>document.getElementById(id);
const data=JSON.parse($("data").textContent).languages;
const models={qwen3b:"Qwen2.5 3B",qwen27b:"Qwen3.8 27B 0814",smol17:"SmolLM2 1.7B",qwen05:"Qwen2.5 0.5B"};
const labels=Array.from(document.querySelectorAll("[data-zh]"),e=>[e,e.textContent]);
let zh=false, index=0, current, points, mapped=[];
const t=(en,cn)=>zh?cn:en;
const set=(id,value)=>$(id).textContent=value;
const read=n=>n[0]/n[1];
const rounded=x=>Number(x.toFixed(2)).toString();
const pair=(x,y)=>t("Sender "+x+" · Recipient "+y,"发信人 "+x+" · 收信人 "+y);
const events=counts=>counts.reduce((a,b)=>a+b,0);
function draw(){
  const plot=$("plot");
  const w=plot.clientWidth, h=plot.clientHeight;
  if(!w || !h)return;
  const left=w<400?39:48,right=w-18,top=37,bottom=h-47;
  const x=a=>left+(a-128)*(right-left)/128;
  const y=b=>bottom-(b-128)*(bottom-top)/128;
  const mix=current.balanced_mix;
  const [l,r]=mix.policies, [a,b]=points[index];
  const u=x(a),v=y(b), mx=x(read(mix.expected_owner)),my=y(read(mix.expected_recipient));
  const ticks=w<365?[128,192,256]:[128,160,192,224,256];
  mapped=points.map(([a,b])=>[x(a),y(b)]);
  const line=(x1,y1,x2,y2,stroke,extra="")=>'<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+stroke+'" '+extra+'/>';
  const txt=(x,y,val,anchor="middle",cls="")=>'<text class="'+cls+'" x="'+x+'" y="'+y+'" text-anchor="'+anchor+'">'+val+'</text>';
  const circle=(x,y,r,fill,stroke,width)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+width+'"/>';
  const parts=[txt(1,19,t("Recipient reads ↑","收信人记录读取次数 ↑"),"start","axis"),
               txt(right,h-3,t("Sender reads →","发信人记录读取次数 →"),"end","axis")];
  for(const tick of ticks){
    parts.push(line(x(tick),top,x(tick),bottom,"#e1e9e6"),
               line(left,y(tick),right,y(tick),"#e1e9e6"),
               txt(x(tick),bottom+18,tick),txt(left-10,y(tick)+4,tick,"end"));
  }
  parts.push(line(left,bottom,right,top,"#a0b3b8",'stroke-dasharray="3 5"'),
    txt(x(252),y(252)-8,t("Equal reads","两边相等"),"end","diagonal"),
    '<polyline points="'+mapped.map(p=>p.join(",")).join(" ")+'" fill="none" stroke="#379187" stroke-width="2.2" stroke-linejoin="round"/>');
  if (l!==r)parts.push(line(...mapped[l],...mapped[r],"#c3573a",'stroke-width="2" stroke-dasharray="6 5"'));
  parts.push(line(u,v,u,bottom,"#117265",'stroke-dasharray="3 4"'),line(left,v,u,v,"#117265",'stroke-dasharray="3 4"'));
  for(const [i,[cx,cy]] of mapped.entries()){
    if(i!==index)parts.push(circle(cx,cy,3.9,"white","#006e68",1.9));
  }
  parts.push(circle(u,v,10,"#d5f4e9","#006e68",1),circle(u,v,6,"#006e68","white",1));
  parts.push('<path d="M'+mx+' '+(my-7)+'l7 7 -7 7 -7 -7Z" fill="#ffefdd" stroke="#b84c2f" stroke-width="2.2"/>');
  const bx=Math.min(right-84,Math.max(left,u-42)), by=v-46>=top?v-46:v+15;
  parts.push('<rect x="'+bx+'" y="'+by+'" rx="6" width="84" height="26" fill="#102f3b"/>',txt(bx+42,by+18,a+" · "+b,"middle","tagline"));
  plot.setAttribute("viewBox","0 0 "+w+" "+h);
  plot.innerHTML=parts.join("");
}
function addRow(id,values,highlight=false){
  const row=$(id).insertRow();
  if(highlight)row.className="highlight";
  for(const value of values)row.insertCell().textContent=value;
}
function comparisons(){
  const labels={
    held_block:t("Held-out rule","留出测试规则"),
    fewer_yes:t("Fewer yes votes","同意票较少方"),
    always_owner:t("Always sender","固定先查发信人"),
    always_recipient:t("Always recipient","固定先查收信人"),
    club:t("Club","社区"),studio:t("Studio","创作"),visit:t("Visit","来访"),work:t("Work","工作")
  };
  function show(id,key,d){
    addRow(id,[labels[key],d.owner,d.recipient,d.total,Math.max(d.owner,d.recipient)],key==="held_block");
  }
  $("orders").replaceChildren();
  $("blockRows").replaceChildren();
  for(const k of ["always_owner","always_recipient","fewer_yes","held_block"])show("orders",k,current[k]);
  for(const k of ["club","studio","visit","work"])show("blockRows",k,current.by_block[k]);
  const delta=current.always_owner.total-current.held_block.total;
  const compared=delta===0?t("the same number of reads as","次数与固定顺序相同"):t(Math.abs(delta)+(delta>0?" fewer":" more")+" reads than","比固定顺序"+(delta>0?"少":"多")+"读 "+Math.abs(delta)+" 次");
  set("observed",t("Across 256 events, the held-out rule used "+compared+" either fixed order. The fewer-yes rule starts with the sender on ties.",
    "在 256 个事件中，留出测试规则"+compared+"。同意票较少方优先的规则在平票时先查发信人。"));
}
function mixPanel(){
  const m=current.balanced_mix,[i,j]=m.policies,[n,d]=m.first_probability;
  const a=rounded(read(m.expected_owner)),b=rounded(read(m.expected_recipient));
  set("mixSummary",pair(a,b)+" · "+t("Expected total ","期望总量 ")+rounded(read(m.expected_owner)+read(m.expected_recipient)));
  const holder=$("mixButtons");
  holder.replaceChildren();
  for(const [p,num] of (i===j?[[i,d]]:[[i,n],[j,d-n]])){
    const btn=document.createElement("button");
    btn.textContent="#"+(p+1)+" · "+(num===d?"100%":num+"/"+d+" ("+rounded(100*num/d)+"%)");
    btn.onclick=()=>choose(p);
    holder.append(btn);
  }
  set("mixHelp",i===j?t("One policy already attains the optimum.","单一策略已达到最优期望。"):
    t("Draw one policy with these probabilities. The numbers are long-run averages, rounded separately.",
      "按所示概率抽选一个策略。期望是多次抽选的平均值，各项分别四舍五入。"));
}
function choose(value){
  index=Math.min(points.length-1,Math.max(0,value));
  const [a,b,policy]=points[index];
  const name="#"+(index+1),n=a+b;
  set("policyId",name);
  set("position",(index+1)+" / "+points.length);
  $("point").max=points.length;
  $("point").value=index+1;
  $("point").setAttribute("aria-valuetext",name+" · "+pair(a,b)+" · "+t("Total ","总量 ")+n);
  $("back").disabled=index===0;
  $("forward").disabled=index===points.length-1;
  set("x",a);set("y",b);set("total",n);set("peak",Math.max(a,b));
  $("senderBar").style.width=(a/256*100)+"%";
  $("recipientBar").style.width=(b/256*100)+"%";
  set("ruleTitle",t("How to follow policy ","怎样执行策略 ")+name);
  const counts=current.retrospective.signature_counts;
  $("patterns").replaceChildren();
  let first=0;
  Object.keys(counts).sort().forEach((s,i)=>{
    const owner=policy[i]==="O",num=events(counts[s]);
    if(owner)first+=num;
    addRow("patterns",[s.slice(0,2),s.slice(2),num,owner?t("Sender","发信人"):t("Recipient","收信人")]);
  });
  set("firstS",first);set("firstR",256-first);
  set("early",t((512-n)+" stopped after one read. "+(n-256)+" needed both.",
    (512-n)+" 个事件只读一份，"+(n-256)+" 个事件两份都读。"));
  for(const [id,key] of [["lowTotal","min_total"],["lowMax","min_max"]]){
    $(id).setAttribute("aria-pressed",policy===current.retrospective[key][2]?"true":"false");
  }
  draw();
}
function update(reset){
  current=data[$("language").value][$("owner").value+"/"+$("recipient").value];
  const f=current.retrospective;
  points=f.points;
  const [a,b]=f.min_total,[c,d]=f.min_max;
  const high=Math.max(a,b),low=Math.max(c,d),extra=c+d-a-b;
  set("tradeoff",high===low?
    t("Here one policy achieves both the lowest total and the lowest peak.",
      "这组记录中，同一个策略同时实现了最小总量和最小的单方最高次数。"):
    t("Reducing the higher count from "+high+" to "+low+" costs "+extra+" extra reads overall.",
      "把较多一方的读取次数从 "+high+" 次降到 "+low+" 次，双方合计就要多读 "+extra+" 次。"));
  set("count",t(points.length+" policies",points.length+" 个策略"));
  for(const [id,key,suffix] of [["lowTotal","min_total","Total"],["lowMax","min_max","Max"]]){
    const [x,y,p]=f[key],k=points.findIndex(row=>row[2]===p);
    const sum=key==="min_total";
    set(sum?"bestSum":"bestMax",sum?x+y:Math.max(x,y));
    set(sum?"sumSplit":"maxSplit",pair(x,y)+" · "+(sum?t("Peak ","较大值 ")+Math.max(x,y):t("Total ","总量 ")+(x+y)));
    set("see"+suffix,t("View policy ","查看策略 ")+"#"+(k+1)+" ↗");
    $(id).onclick=()=>choose(k);
    if(reset&&sum)index=k;
  }
  comparisons();
  mixPanel();
  choose(index);
}
function translate(){
  zh=location.hash==="#zh";
  document.documentElement.lang=zh?"zh-CN":"en";
  for(const [e,en] of labels)e.textContent=t(en,e.dataset.zh);
  document.title=document.querySelector("h1").textContent+" · PactLoopBench";
  set("ui",t("中文","English"));
  $("ui").lang=t("zh","en");
  $("ui").setAttribute("aria-label",t("Switch interface to Chinese","切换至英文界面"));
  for(const [id,en,cn] of [["point","Frontier policy","选择前沿策略"],["back","Previous policy","上一个策略"],["forward","Next policy","下一个策略"]])
    $(id).setAttribute("aria-label",t(en,cn));
  update(!current);
}
for(const role of ["owner","recipient"]){
  for(const [id,label] of Object.entries(models))$(role).add(new Option(label,id));
}
for(const id of ["language","owner","recipient"])$(id).onchange=()=>update(true);
$("ui").onclick=()=>{location.hash=zh?"en":"zh"};
$("point").oninput=e=>choose(Number(e.target.value)-1);
$("forward").onclick=()=>choose(index+1);
$("back").onclick=()=>choose(index-1);
$("plot").onclick=e=>{
  const box=$("plot").getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top;
  const distances=mapped.map(([a,b])=>(x-a)**2+(y-b)**2);
  choose(distances.indexOf(Math.min(...distances)));
};
document.querySelector('a[href="#recipe"]').onclick=e=>{
  e.preventDefault();$("recipe").scrollIntoView();
};
window.addEventListener("hashchange",translate);
new ResizeObserver(draw).observe($("plot"));
translate();
})();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare without writing")
    args = parser.parse_args()
    report = json.loads(SOURCE.read_text(encoding="utf8"), object_pairs_hook=study._unique)
    page = render(report)
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != page:
            parser.error(
                "Run python -m examples.build_check_order to refresh check-order.html"
            )
        print("Verified check-order.html for both languages and 16 ordered pairs.")
    else:
        OUTPUT.write_bytes(page)
        print("Wrote check-order.html")


if __name__ == "__main__":
    main()
