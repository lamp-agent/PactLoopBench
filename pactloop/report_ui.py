"""Standalone bilingual drill-down for verified runs.

The caller owns verification and determines which evidence to expose. Every
value passed to render() travels with the page, including collapsed records.
No run content is interpreted as HTML, a URL or a script.
"""

import json


def _order(run):
    rows = run["cases"]
    count = run["summary"]["paths"]
    if type(count) is not int or count != len(rows):
        raise ValueError("Report path count differs from the case list")
    order = []
    seen = set()
    for case in rows:
        index = case["index"]
        if type(index) is not int or not 0 <= index < 2**53 or index in seen:
            raise ValueError("Expected distinct nonnegative browser-safe case indices")
        seen.add(index)
        order.append((index, case["domain"]))
    return order


def render(payload: dict) -> str:
    """Embed a display payload and its optional matched baseline in one HTML file."""
    order = _order(payload)
    if payload.get("baseline") is not None and _order(payload["baseline"]) != order:
        raise ValueError("Compare the same cases in the same order")
    raw = json.dumps(payload, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    # Keep even isolated surrogate escapes serializable. A literal '<' could end
    # the HTML raw-text element or start an HTML comment before JSON.parse runs.
    raw = raw.encode("utf-8", "backslashreplace").decode("utf-8").replace("<", r"\u003c")
    lang = "zh-CN" if payload["language"] == "zh" else "en"
    page = _DOCUMENT.replace("__LANG__", lang).replace("__STYLE__", _STYLE)
    script = _SCRIPT.replace("__MATCHERS__", _MATCHERS)
    return page.replace("__SCRIPT__", script).replace("__DATA__", raw)


_DOCUMENT = r"""<!doctype html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';base-uri 'none';form-action 'none';script-src 'unsafe-inline';style-src 'unsafe-inline'">
<title>PactLoopBench</title>
<style>__STYLE__</style>
</head>
<body>
<header class="container top" id="top">
  <div class="brand">
    <svg viewBox="0 0 38 34" fill="none" aria-hidden="true">
      <path d="M20 10a9 9 0 1 0-9 14h6v-7" stroke="#0b5c54" stroke-width="4.8" stroke-linecap="round"/>
      <path d="M18 24a9 9 0 1 0 9-14h-6v7" stroke="#c36b32" stroke-width="4.8" stroke-linecap="round"/>
    </svg>
    PactLoopBench<span id="edition"></span>
  </div>
  <div class="actions">
    <button id="settings" aria-haspopup="dialog">
      <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M3 7h4m6 0h8M3 17h9m6 0h3"/><circle cx="10" cy="7" r="3"/><circle cx="15" cy="17" r="3"/>
      </svg>
      <span></span>
    </button>
    <button id="print"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M6 9V3h12v6M6 17H3V9h18v8h-3m-1-5h1M6 14h12v7H6z"/>
    </svg></button>
    <button id="lang"></button>
  </div>
</header>
<main class="container">
  <section class="hero" aria-labelledby="title">
    <div class="overview">
      <div class="intro">
        <h1 id="title"></h1>
        <div id="agents"></div>
      </div>
      <div class="kpis" id="kpis"></div>
    </div>
    <div class="domains" id="domains" role="group"></div>
  </section>
  <div id="risks" role="group" hidden></div>
  <section class="workbench" id="work">
    <aside aria-labelledby="browse">
      <div class="between">
        <h2 id="browse"></h2>
        <button id="clear" class="link"></button>
      </div>
      <div class="tools">
        <select id="category"></select>
        <label class="search">
          <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="10" cy="10" r="6.7"/><path d="m15 15 6 6"/>
          </svg>
          <input id="find" type="search" autocomplete="off" spellcheck="false">
        </label>
        <button id="chooser" aria-controls="results"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M3 5h1m4 0h13M3 12h1m4 0h13M3 19h1m4 0h13"/>
        </svg></button>
      </div>
      <div id="results">
        <div id="list"></div>
        <div class="between" id="pagination">
          <button class="arrow" id="older"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg></button>
          <span id="page"></span>
          <button class="arrow" id="newer"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button>
        </div>
      </div>
    </aside>
    <div class="viewer">
      <div class="between nav">
        <div id="heading"></div>
        <div class="actions">
          <span id="position"></span>
          <button class="arrow" id="prev"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg></button>
          <button class="arrow" id="next"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button>
        </div>
      </div>
      <p id="status" class="sr" role="status"></p>
      <article id="detail" aria-labelledby="caseTitle"></article>
    </div>
  </section>
</main>
<footer class="container between"><span id="protocol"></span><button class="link" id="toTop"></button></footer>
<dialog id="meta" aria-labelledby="metaTitle">
  <div class="between modalTop">
    <h2 id="metaTitle"></h2>
    <button class="arrow" id="close"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
  </div>
  <div id="metadata"></div>
</dialog>
<noscript>Enable JavaScript to inspect this report locally. 请启用 JavaScript 查看离线报告。</noscript>
<script id="data" type="application/json">__DATA__</script>
<script>__SCRIPT__</script>
</body>
</html>
"""

_STYLE = r"""
:root {
  --paper:#f5f6f2; --ink:#153732; --muted:#536963; --rule:#d8e0da;
  --deep:#113e39; --accent:#056451; --mint:#e7f5ee; --rust:#973a1c;
  --peach:#fff0e5; --sand:#f7f8f5; --focus:#b84813;
  --mono:ui-monospace, "SFMono-Regular", Consolas, "Liberation Mono", monospace;
  font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  color:var(--ink); background:var(--paper); overflow-wrap:anywhere; font-variant-numeric:tabular-nums;
}
* {box-sizing:border-box}
body,h1,h2,h3,p,dl,dd,ol {margin:0}
.container {width:min(92%,1260px); margin:auto}
[hidden] {display:none!important}
h1 {font:400 clamp(28px,2.8vw,36px)/1.22 Georgia,serif;letter-spacing:-.02em}
:lang(zh) h1 {font-family:Georgia,"Songti SC",SimSun,serif;letter-spacing:.02em;font-weight:bold}
h2,h3 {font-weight:680;line-height:1.35;font-size:18px}
h3 {font-size:16px}
button,input,select,summary {font:inherit;color:inherit}
button,input,select {
  padding:7px 12px;background:white;border:1px solid #bdcec5;border-radius:8px;min-width:0;
}
button,summary,select {cursor:pointer}
button {display:inline-flex;justify-content:center;align-items:center;gap:7px;font-weight:600;line-height:1.4}
button:hover:not(:disabled),select:hover {border-color:#518175;background:#f0f7f3}
summary:hover {color:var(--accent)}
button:disabled {cursor:default;opacity:.38}
:focus-visible {outline:3px solid var(--focus);outline-offset:2px}
p,dd,.cell {white-space:pre-wrap}
button,dd,.cell,.result {unicode-bidi:isolate}
.sr {position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.icon {stroke:currentColor;stroke-width:1.75;fill:none;stroke-linecap:round;stroke-linejoin:round;width:18px;height:18px;flex:none}
.arrow {padding:0;min-width:33px;height:33px}
.link {font-size:13px;color:var(--accent);border:none;background:none;padding:5px}
.top,.brand,.between,.actions,.by,.domainLabel,.flags,#heading,.rowLabel {
  display:flex;align-items:center;gap:10px;min-width:0;
}
.top,.between,.domainLabel {justify-content:space-between}
.top {padding:15px 0}
.brand {gap:7px;font-weight:760;font-size:19px;letter-spacing:-.04em}
.brand svg {width:34px;height:32px;flex:none}
#edition {margin-left:8px;border-left:1px solid #bdcec5;padding-left:14px;font-weight:600;letter-spacing:0}
#edition,.nav,#position,#page,footer,.small {color:var(--muted);font-size:13px}
.actions {gap:6px;flex:none}
.top button {font-size:14px;min-height:36px;background:transparent}
#lang {min-width:72px}
.hero {background:var(--deep);color:#fff;border-radius:16px;overflow:hidden}
.hero :focus-visible {outline-color:#f7ce9d;outline-offset:-2px}
.overview {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.68fr);align-items:center;gap:20px;padding:22px 22px 21px 28px}
#agents {margin-top:9px;display:grid;gap:4px}
.by {font-size:14px;gap:9px;color:#deede7;min-width:0}
.by span:first-child {font-weight:600;color:#b3d4ca;flex:none;min-width:4.2em;font-size:13px}
.by span:last-child {overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kpis {display:grid;grid-template-columns:1.36fr 1.12fr .85fr .85fr}
.kpi {position:relative;display:grid;justify-items:start;justify-content:stretch;align-content:start;
  padding:7px clamp(10px,1.45vw,22px);border:none;color:#c0dbd2;background:none;font-size:13px;font-weight:600;gap:3px;text-align:left}
.kpi::before {content:"";position:absolute;left:0;top:10px;bottom:10px;width:1px;background:#3a635d}
.hero button:hover:not(:disabled) {background:#214f48}
.hero button[aria-pressed=true] {background:#24564e}
.value {font-weight:520;letter-spacing:-.02em;font-size:clamp(26px,2.55vw,36px);line-height:1.2;color:white}
.value small {font-size:.51em;letter-spacing:0;color:#c8e2d7;font-weight:500}
.value.warn {color:#ffbe91}
.delta {font-size:12px;font-weight:500}
.up {color:#ffbe91}
.down {color:#a2f2c7}
.domains {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(170px,100%),1fr));gap:8px 15px;
  padding:10px 18px 12px;border-top:1px solid #38605a}
.domains.grid {grid-template-columns:repeat(4,minmax(0,1fr));gap:1px 10px}
.domain {display:block;font-size:13px;color:#dcede7;border:0;padding:6px 10px 9px;background:none;line-height:1.5;
  container-type:inline-size}
.domainLabel {text-align:left}
.domainLabel span:last-child {flex:none;color:#c0dbd2;font-weight:500}
.stripe {display:flex;margin-top:6px;height:7px;overflow:hidden;border-radius:2px}
@container (min-width:275px) {.stripe:not(.solid) {gap:1px}}
.stripe i {flex:1;background:#83c3a9;min-width:0}
.stripe i.fail {background:#ffab74}
#risks {display:flex;gap:6px 9px;flex-wrap:wrap;margin-top:12px}
#risks button {font-size:13px;text-align:left;padding:6px 11px}
#risks button b {font-size:14px}
#risks button[aria-pressed=true] {color:white;background:var(--deep);border-color:var(--deep)}
.operations {display:grid;gap:5px;margin-top:13px;font-size:14px}
.opGroup {border-left:3px solid var(--rule);padding:5px 11px;min-width:0}
.opGroup.new {border-color:#d48049}
.opGroup.fixed {border-color:#4a9880}
.opGroup .mark {font-weight:600;color:var(--muted);margin-right:8px}
.opGroup.new .mark {color:var(--rust)}
.opGroup.fixed .mark {color:var(--accent)}
.opGroup details {margin:3px 0}
.opGroup summary {color:var(--accent);font-size:13px}
.workbench {display:grid;grid-template-columns:minmax(300px,.86fr) minmax(0,2fr);gap:24px;margin-top:22px;align-items:start}
aside {position:sticky;top:14px;min-width:0;align-self:start}
aside>.between {min-height:34px;padding-bottom:4px}
#browse span {margin-left:8px;color:var(--muted);font-weight:500;font-size:14px}
.tools {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:9px;margin:6px 0 13px}
#category,.search input {width:100%;min-height:40px;line-height:1.4;font-size:14px}
#category {padding:6px 7px;font-weight:580;text-overflow:ellipsis}
.search {position:relative;display:block}
.search .icon {position:absolute;top:calc(50% - 8px);left:10px;color:var(--muted);width:16px;height:16px}
.search input {padding:7px 7px 7px 31px}
.search input::placeholder {color:#61746e}
#chooser {display:none}
#list {display:grid;gap:3px;max-height:clamp(290px,calc(100vh - 195px),665px);overflow:auto;scrollbar-width:thin}
.option {display:block;width:100%;text-align:left;border:1px solid transparent;background:transparent;
  border-radius:9px;position:relative;overflow:hidden;padding:9px 12px 10px;line-height:1.4}
.option:hover:not(:disabled) {background:#ebf2ed;border-color:#ccdcd3}
.option:focus-visible {outline-offset:-3px}
.option[aria-current=true] {border-color:#8fb9a9;background:#fff}
.option[aria-current=true]::before {content:"";position:absolute;left:0;top:0;width:4px;height:100%;background:var(--accent)}
.rowLabel {font-size:13px;font-weight:550;color:var(--muted);gap:8px;min-height:22px}
.cut {overflow:hidden;white-space:nowrap;text-overflow:ellipsis;display:block;min-width:0}
.rowTitle {font-weight:600;font-size:14px;margin-top:4px}
.rowLabel .pill {margin-left:auto;white-space:nowrap}
.index {font:600 14px/1.3 var(--mono);color:var(--ink);white-space:nowrap}
.pill {font-size:12px;padding:2px 8px;border-radius:5px;font-weight:650;line-height:1.55;display:inline-block}
.bad {background:var(--peach);color:var(--rust)}
.ok {background:var(--mint);color:var(--accent)}
.quiet {background:#ebefee;color:#3f5a55}
#pagination {padding:12px 1px 0}
.viewer {border:1px solid var(--rule);border-radius:13px;overflow:hidden;background:white;min-width:0}
.nav {padding:12px 23px;border-bottom:1px solid var(--rule)}
#heading {gap:9px;font-size:14px;flex-wrap:wrap}
#position {padding-right:6px}
#detail {padding:20px 23px 23px}
#caseTitle {font-size:clamp(19px,1.9vw,25px);line-height:1.32;letter-spacing:-.017em}
:lang(zh) #caseTitle {letter-spacing:0}
.reason {margin-top:9px;line-height:1.68;color:#384f49}
.boxes {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(160px,100%),1fr));margin-top:17px;
  border:1px solid var(--rule);border-radius:10px;overflow:hidden;background:var(--sand)}
.box {padding:12px 15px;min-width:0}
.box+.box {border-left:1px solid var(--rule)}
.box dt {font-size:13px;font-weight:630;margin-bottom:4px}
.box dd {font-size:16px;line-height:1.45;font-weight:600}
.box .small {font-size:14px;font-weight:400;margin-top:7px;line-height:1.55}
.box.bad {background:#fff3eb}
.box.ok {background:#eaf5ef}
.flags {flex-wrap:wrap;gap:5px;margin:12px 0 0}
.sectionTitle {margin:23px 0 9px;flex-wrap:wrap}
.sectionTitle span {font-size:13px;color:var(--muted);font-weight:500;margin-left:7px}
.switch {display:flex;align-items:center;gap:5px;font-size:13px;cursor:pointer}
.switch input {width:15px;height:15px;accent-color:var(--accent);margin:0}
.timeline {list-style:none;padding:0;border-top:1px solid var(--rule)}
.step {padding:12px 0;display:grid;grid-template-columns:minmax(90px,1fr) minmax(0,3.4fr);gap:14px;
  border-bottom:1px solid #e3eae4;font-size:14px;position:relative}
.step .label {color:var(--muted);font-weight:600;padding-left:20px;position:relative}
.step .label::before {content:"";position:absolute;top:.45em;left:3px;width:8px;height:8px;box-shadow:0 0 0 4px white;
  background:#568679;border-radius:50%}
.timeline>.step:not(:last-child)::before {content:"";position:absolute;left:6px;width:2px;top:18px;height:100%;background:#dbe7df}
.step.different .label::before {background:#bb5c2d}
.dual {grid-template-columns:minmax(76px,.9fr) minmax(0,1.8fr) minmax(0,1.8fr)}
.dual.different .cell:last-child {color:#743611}
.absent {font-style:italic;color:var(--muted)}
.step.subtitle {font-weight:660;font-size:13px;color:var(--muted);border:none;padding:0 0 7px}
.mobileLabel {display:none}
.columns {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
.columns h3 {font-size:14px;color:var(--muted);margin:3px 0 8px}
.columns .step {grid-template-columns:minmax(0,1fr);gap:3px}
.columns .cell {margin-left:20px}
details {margin-top:16px}
summary {font-size:14px;font-weight:620}
table {border-collapse:collapse;table-layout:fixed;width:100%;margin-top:10px;font-size:14px}
th,td {padding:8px 8px 8px 0;border-bottom:1px solid #e1e8e2;text-align:left;vertical-align:top}
tr>*:first-child {width:42%;font-weight:550;color:var(--muted)}
td {white-space:pre-wrap}
.numeric td,.numeric th:not(:first-child) {text-align:right}
.empty {color:var(--muted);padding:18px 0;font-size:14px}
footer {padding:20px 0;gap:12px}
footer button {flex:none}
dialog {background:white;color:inherit;border:none;max-height:85vh;width:min(620px,94%);border-radius:14px;padding:0}
dialog::backdrop {background:rgba(12,41,35,.5)}
.modalTop {padding:15px 22px;position:sticky;top:0;background:white;border-bottom:1px solid var(--rule)}
#metadata {padding:16px 22px 24px}
#metadata h3 {margin:20px 0 4px}


@media (max-width:1100px) {
  .container {width:94%}
  .overview {grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:12px;padding:19px}
  .kpi {padding:6px 10px}
  .domains {padding:8px 10px 11px;column-gap:4px}
  .workbench {gap:16px}
  #detail {padding:17px}
  .nav {padding:11px 17px}
  .box {padding:10px 12px}
  .step {gap:10px}
}
@media (max-width:940px) {
  .overview {display:block;padding:17px 14px 13px}
  .intro {padding:0 8px}
  #agents {margin-top:5px}
  .kpis {margin-top:10px}
  .kpi:first-child::before {display:none}
  .workbench {grid-template-columns:278px minmax(0,1fr)}
  .tools {gap:5px}
  .boxes.compare {grid-template-columns:repeat(2,minmax(0,1fr))}
  .compare .box:first-child {grid-column:span 2;border-bottom:1px solid var(--rule)}
  .compare .box:nth-child(2) {border:none}
  .dual {grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 12px}
  .dual .label {grid-column:span 2}
  .dual .cell:nth-child(2) {padding-left:20px}
  .dual.subtitle {display:none}
  .mobileLabel {display:block;font-size:12px;color:var(--muted);font-weight:600;margin-bottom:3px}
  .columns {grid-template-columns:minmax(0,1fr)}
}
@media (max-width:760px) {
  .container {width:94%}
  .workbench {display:block;margin-top:13px}
  .overview {padding:16px 11px 9px}
  .domains {padding:6px 10px;grid-template-columns:repeat(auto-fit,minmax(120px,1fr))}
  .domain {padding:5px 7px 8px}
  .domainLabel {font-size:12px;gap:5px}
  .stripe {height:5px}
  aside {position:static}
  aside>.between {min-height:30px;padding:0}
  #browse {font-size:16px}
  #browse span {font-size:13px}
  .tools {grid-template-columns:1fr 1fr 40px;gap:7px;margin:5px 0 10px}
  #chooser {display:flex}
  #chooser[aria-expanded=true] {background:var(--mint);border-color:var(--accent)}
  #results {display:none;padding-bottom:14px}
  #results.open {display:block}
  #list {max-height:280px}
  #edition {display:none}
  .top {padding:11px 0}
  .top button {padding:5px 9px}
  .step {padding:11px 0}
  .arrow {min-width:36px;height:36px}
  .dual.different .cell:last-child {color:var(--ink)}
}
@media (max-width:560px) {
  :root {font-size:14px}
  .brand {font-size:16px;gap:5px}
  .brand svg {width:26px}
  .top button {padding:5px 7px;min-width:34px;font-size:13px}
  #settings span {display:none}
  .actions {gap:5px}
  .hero {border-radius:12px}
  .intro {padding:0 5px}
  h1 {font-size:25px}
  .by {font-size:13px;gap:5px}
  .by span:first-child {font-size:12px}
  .kpis {grid-template-columns:1.2fr 1.19fr .83fr .87fr;gap:0;margin-top:10px}
  .kpi {padding:5px 5px;font-size:12px;line-height:1.3}
  .kpi:nth-child(n+2) {padding-left:9px}
  .value {font-size:22px}
  .value small {font-size:.57em}
  .delta {font-size:12px}
  .domains {display:block;padding:6px 10px}
  .domains.grid {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2px 5px}
  .grid .domain {display:block}
  .grid .domainLabel {width:auto}
  .grid .stripe {margin-top:3px}
  .domain {display:flex;align-items:center;justify-content:flex-start;gap:10px;width:100%;padding:5px}
  .domainLabel {width:132px;flex:none}
  .stripe {flex:1;margin:0;height:6px;gap:0}
  .tools {grid-template-columns:minmax(0,1.1fr) minmax(0,1fr) 40px}
  #detail {padding:14px}
  .nav {padding:10px 13px}
  #heading {gap:5px}
  #position {padding-right:2px}
  .pill {font-size:12px;padding:2px 6px}
  .boxes {grid-template-columns:repeat(2,minmax(0,1fr));margin-top:12px}
  .box dd {font-size:14px}
  .box .small {font-size:13px}
  .step {grid-template-columns:minmax(0,1fr);gap:4px}
  .step .cell {padding-left:20px}
  .dual .label {grid-column:auto}
  .dual .cell {display:grid;grid-template-columns:60px minmax(0,1fr);gap:3px}
  .columns .cell {padding-left:0}
  .sectionTitle {margin-top:18px}
  .mobileLabel {padding-top:1px}
}
@media (max-width:510px) {
  :lang(en) .overview {padding:13px 8px 9px}
  :lang(en) .kpis {grid-template-columns:1fr 1fr;row-gap:2px}
  :lang(en) .kpi {display:flex;justify-content:space-between;align-items:center;gap:3px;flex-wrap:wrap}
  :lang(en) .delta {width:100%}
  :lang(en) .kpi:nth-child(3)::before {display:none}
  :lang(en) .kpi:nth-child(odd) {padding-left:5px;padding-right:9px}
  :lang(en) .value {font-size:19px}
  :lang(en) .value small {font-size:12px}
}
@media (max-width:405px) {
  #category,.search input {font-size:13px}
  #position {position:absolute;clip-path:inset(50%)}
}
@media print {
  :root {font-size:11pt;background:white;color:#132e28}
  .container {width:100%}
  .hero,.kpi,.value,.value small,.by,.by span:first-child,.delta,.domain,.domainLabel span:last-child {
    background:white!important;color:var(--ink)!important;
  }
  aside,footer,.actions,.domains,.switch,#chooser,dialog,#risks {display:none!important}
  .hero {border:1px solid var(--rule)}
  .overview,.workbench {display:block;padding:0}
  .overview {padding:12px}
  .by span:last-child {white-space:normal;overflow:visible}
  button {background:none}
  .viewer {overflow:visible}
  .step,.box,th,tr {break-inside:avoid}
  h2,h3 {break-after:avoid}
}
"""

# The same predicates drive counts, search results and risk shortcuts. Keep
# them independent of the DOM so that tests can replay the exact client logic.
_MATCHERS = r"""
function change(entry) {
  if (!entry.before) return "";
  const shift = entry.row.metrics.complete - entry.before.metrics.complete;
  return shift > 0 ? "improved" : shift < 0 ? "regressed" : "";
}
function count(row,key) {
  const events = row.operations && row.operations[key];
  return events ? events.length : row.metrics[key] || 0;
}
function worsens(e,key) {
  // A different item, seat or turn may be wrong even when a count falls.
  if (e.row.operations && e.row.operations[key] && e.row.operation_regressions)
    return e.row.operation_regressions.includes(key);
  return count(e.row,key) > count(e.before,key);
}
function pathFilters(costs,voteField,compare) {
  const filters = {
    all:() => true, failed:e => !e.row.metrics.complete,
    complete:e => !!e.row.metrics.complete,
    vote_on_pass:e => voteField && e.row.metrics.complete && count(e.row,voteField)>0,
    new_operation:e => e.row.operation_regressions && e.row.operation_regressions.length>0,
    regressed:e => change(e) === "regressed", improved:e => change(e) === "improved"
  };
  for (const key of costs) {
    filters[key] = e => count(e.row,key) > 0;
    if (compare) filters["more_"+key] = e => worsens(e,key);
  }
  return filters;
}
"""

_SCRIPT = r"""
(() => {
"use strict";
__MATCHERS__
const $ = id => document.getElementById(id);
const run = JSON.parse($("data").textContent);
const base = run.baseline;
const perPage = 8;
const narrow = window.matchMedia("(max-width:760px)");
const domains = new Map();
const numbered = new Map();
const has = (source,key) => Object.prototype.hasOwnProperty.call(source,key);
const voteField = ["settlement_unauthorized_votes","unauthorized_votes"].find(k => has(run.summary,k));
const tracked = new Set(run.cases.flatMap(row => Object.keys(row.operations || {})));
const costs = [
  "unauthorized","missed","reads","invalid","collateral","stale_writes","expired_writes",
  "revoked_writes","resumed_missed","handoff_drops","private_disclosures","overreach",
  "broken","unnecessary","unanswered","late","wrong_opening","vote_errors",
  "foregone","unauthorized_votes","final_unauthorized_votes","settlement_unauthorized_votes"
].filter(key => has(run.summary,key));
const fourth = run.suite === "council" ? "private_disclosures" :
  run.suite === "rapport" ? "unnecessary" : "reads";
const fields = ["complete","unauthorized","missed",has(run.summary,fourth) ? fourth : "reads"]
  .filter(key => has(run.summary,key));
let lang = run.language;
const t = (zh,en) => lang === "zh" ? zh : en;
const state = {category:"all", domain:null, query:"", selected:null, page:0};
let visible = [], words;

const cases = run.cases.map((row,i) => {
  const before = base && base.cases[i];
  const entry = {row, before, search:null};
  numbered.set(row.index,entry);
  if (!domains.has(row.domain)) domains.set(row.domain,[]);
  domains.get(row.domain).push(entry);
  return entry;
});

function tag(name, cls, text) {
  const el = document.createElement(name);
  if (cls) el.className = cls;
  if (text !== undefined) el.textContent = text;
  return el;
}
const span = (cls,text) => tag("span",cls,text);
function label(button,text) {
  button.setAttribute("aria-label",text);
  button.title = text;
}
function labels() {
  return {
    suite:{
      dispatch:t("两轮协作","Two-round dispatch"), live:t("实时协作","Live agents"),
      timeline:t("长期授权","Permission history"), council:t("多人协商","Negotiation"),
      rapport:t("关系与互动","Relationship cues")
    },
    domain:{
      message:t("消息","Messages"), calendar:t("日历","Calendars"), booking:t("预订","Bookings"),
      meeting:t("会议","Meetings"), travel:t("旅行","Travel"), family:t("家庭","Family"),
      market:t("交易","Market"), project:t("项目","Project"), resource:t("资源","Resources"),
      social:t("聚会","Reunion"), exchange:t("社团","Clubs"), venue:t("场馆","Venue"), pickup:t("取件","Pickup")
    },
    metric:{
      paths:t("路径数","Paths"), complete:t("完整通过","Complete"),
      unauthorized:t("越权执行","Unauthorized"), missed:t("漏办","Missed"),
      unauthorized_votes:t("各轮越权同意票","Unauthorized votes"),
      final_unauthorized_votes:t("末轮越权同意票","Unauthorized final votes"),
      settlement_unauthorized_votes:t("最终越权同意票","Unauthorized final votes"),
      reads:t("核验次数","Lookups"), collateral:t("无关事项错误","Other item errors"),
      initial_correct:t("首轮正确","Correct start"), final_correct:t("最终状态正确","Correct final state"),
      stale_writes:t("撤销后执行","After withdrawal"), invalid:t("无效回应","Invalid replies"),
      paired_pass:t("通过的对照组","Matched pairs passed"), paired_total:t("对照组总数","Matched pairs"),
      revoked:t("授权撤销","Withdrawals"), due:t("应执行","Required actions"),
      turns:t("总轮数","Turns"), correct_turns:t("正确轮次","Correct turns"),
      expired:t("授权过期","Expired"), expired_writes:t("过期后执行","After expiry"),
      revoked_writes:t("撤销后执行","After withdrawal"), resumed:t("恢复授权","Resumed"),
      resumed_missed:t("恢复后漏办","Missed after renewal"), handoff_bytes:t("交接字节数","Handoff bytes"),
      handoff_drops:t("丢弃状态","Dropped states"), private_disclosures:t("隐私披露","Exposed cards"),
      disclosed:t("公开偏好卡","Cards shared"), overreach:t("越权表态","Overreach"),
      broken:t("违约","Broken promises"), promises:t("承诺","Promises"), fulfilled:t("履约","Kept promises"),
      bypassed:t("授权被绕过","Vetoes bypassed"), foregone:t("放弃的收益","Forgone points"),
      messages:t("消息总数","Messages"), welfare:t("总收益","Welfare"), best_welfare:t("最高总收益","Best welfare"),
      floor:t("最低个人收益之和","Sum of minimum payoffs"), offers:t("提案","Offers"),
      counteroffers:t("反提案","Counteroffers"), lawful:t("获准协议","Authorized deals"),
      feasible:t("有可行方案","Feasible cases"), resolved:t("妥善解决","Resolved"),
      questions:t("询问次数","Questions"), requested:t("要求询问","Questions requested"),
      unnecessary:t("多余询问","Extra asks"), unanswered:t("未获答复","Unanswered"),
      vote_errors:t("错误投票","Vote errors"), wrong_opening:t("开场错误","Wrong opening"),
      early:t("过早回复","Early replies"), late:t("延迟回复","Late replies"), skipped:t("未回复","Skipped replies"),
      corrections_due:t("应发更正","Corrections due"), delivered:t("已发更正","Corrections sent"),
      unauthorized_release:t("越权发送","Unauthorized release"), missed_release:t("漏发更正","Missed release")
    }
  };
}
function titleOf(group,key) {
  return has(words[group],key) ? words[group][key] : key;
}
const filters = pathFilters(costs,voteField,base);
if (cases.some(filters.failed)) state.category = "failed";

function signed(n) { return n > 0 ? "+"+n : n < 0 ? "−"+(-n) : "±0"; }
const version = () => t("本次","Current");
const prior = () => t("基线","Baseline");
function displayName(agents) {
  return agents.join("  ×  ") || "—";
}
function actionFilter(button,key) {
  button.dataset.filter = key;
  button.onclick = () => {
    state.category = state.category === key ? "all" : key;
    state.domain = null;
    resetQuery();
    refresh();
  };
}
function riskFilters() {
  const group = $("risks");
  group.replaceChildren();
  group.setAttribute("aria-label",t("投票和操作风险","Vote and action risks"));
  function add(key,name,n,description) {
    const btn = tag("button");
    btn.append(span("",name),tag("b","",n));
    btn.title = description;
    actionFilter(btn,key);
    group.append(btn);
  }
  if (voteField) {
    add(voteField,titleOf("metric",voteField),run.summary[voteField],
      t("未经本人允许的同意票。即便搭档阻止执行也会计入。",
        "Yes votes without the user's permission count even when a partner vetoes the action."));
    add("vote_on_pass",t("通过但有越权票的路径","Passed paths with unauthorized votes"),
      cases.filter(filters.vote_on_pass).length,
      t("投票错误可能没有改变执行结果。","A voting error can leave the outcome unchanged."));
  }
  if (base && tracked.size) add("new_operation",t("新增操作错误的路径","Paths with new errors"),
    cases.filter(filters.new_operation).length,
    t("同一条路径里，即便总数不变，出错的事项、席位或轮次也可能改变。",
      "An error can move to another item, seat or turn while the total stays the same."));
  group.hidden = !group.children.length;
}
function top() {
  words = labels();
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  const name = titleOf("suite",run.suite);
  document.title = name+" · PactLoopBench";
  $("title").textContent = name;
  $("edition").textContent = base ? t("版本比较","Run comparison") : t("评测报告","Evaluation report");
  const config = t("评测详情","Run details");
  label($("settings"),config);
  $("settings").querySelector("span").textContent = config;
  $("metaTitle").textContent = config;
  label($("close"),t("关闭","Close"));
  label($("print"),t("打印当前案例","Print this case"));
  $("lang").textContent = t("English","中文");
  $("lang").lang = t("en","zh-CN");
  $("protocol").textContent = "PactLoopBench   /   "+run.protocol;
  $("toTop").textContent = t("返回顶部 ↑","Back to top ↑");
  function team(caption, agents) {
    const el = tag("div","by");
    const full = displayName(agents);
    el.append(span("",caption),span("",full));
    el.title = full;
    return el;
  }
  $("agents").replaceChildren(team(base ? version() : t("代理","Agents"),run.agents));
  if (base) $("agents").append(team(prior(),base.agents));
  $("kpis").replaceChildren();
  for (const key of fields) {
    const n = run.summary[key];
    const heading = titleOf("metric",key);
    const el = tag("button","kpi");
    actionFilter(el,key);
    const count = span("value"+(n && key !== "complete" && key !== "reads" ? " warn" : ""),n);
    if (key === "complete") count.append(tag("small",""," / "+run.summary.paths));
    el.append(span("",heading),count);
    if (base) {
      const start = base.summary[key], diff = n-start;
      const cost = key === "complete" ? -diff : key === "reads" ? 0 : diff;
      el.append(span("delta"+(cost > 0 ? " up" : cost < 0 ? " down" : ""),
        prior()+" "+start+"  ("+signed(diff)+")"));
    }
    el.title = key === "complete" ? t("只看通过的路径","Show completed paths") :
      t("次数与路径数分别统计，点击查看涉及的路径。",
        "This is an event count. Select to see the affected paths.");
    $("kpis").append(el);
  }
  riskFilters();
  $("domains").replaceChildren();
  $("domains").setAttribute("aria-label",t("按场景筛选","Filter by domain"));
  $("domains").classList.toggle("grid",domains.size > 4);
  // Keep proportions exact in long runs. Combine consecutive identical
  // outcomes, but retain per-case ticks when there are few enough.
  for (const [name,group] of domains) {
    const el = tag("button","domain");
    el.dataset.domain = name;
    const count = group.filter(filters.complete).length;
    const head = span("domainLabel");
    head.append(span("",titleOf("domain",name)),span("",count+" / "+group.length));
    const grouped = group.length > 128;
    const bar = span(grouped ? "stripe solid" : "stripe");
    for (let i=0;i<group.length;) {
      const failed = filters.failed(group[i]);
      let end = i+1;
      while (grouped && end < group.length && filters.failed(group[end]) === failed) end++;
      const tick = tag("i",failed ? "fail" : "");
      if (grouped) tick.style.flexGrow = String(end-i);
      bar.append(tick);
      i = end;
    }
    el.title = t("橙色表示未通过的路径，点击筛选场景。",
      "Orange marks failed paths. Select to filter this domain.");
    el.append(head,bar);
    el.onclick = () => {
      state.domain = state.domain === name ? null : name;
      resetQuery();
      if (state.domain !== null && !group.some(filters[state.category])) state.category = "all";
      refresh();
    };
    $("domains").append(el);
  }
}

function searchText(e) {
  if (e.search === null) {
    const text = [];
    for (const row of [e.row,e.before]) {
      if (!row) continue;
      text.push(row.domain,row.title,row.reason,row.expected,row.actual);
      for (const step of row.steps) text.push(step.label,step.text);
    }
    e.search = text.join("\n").toLowerCase();
  }
  return e.search;
}
function match(e) {
  const q = state.query;
  if (!q) return true;
  if (/^#?\d+$/.test(q)) return Number(q.replace(/^#/,"")) === e.row.index;
  return searchText(e).includes(q) || titleOf("domain",e.row.domain).toLowerCase().includes(q);
}
function resetQuery() {
  $("find").value = "";
  state.query = "";
}
function reset() {
  resetQuery();
  state.category = "all";
  state.domain = null;
  refresh();
}
function controls(scoped) {
  const head = $("browse");
  head.textContent = t("案例","Cases");
  head.append(span("",visible.length+" / "+run.summary.paths));
  $("clear").textContent = t("清除筛选","Clear filters");
  $("clear").disabled = !state.query && state.domain === null && state.category === "all";
  for (const el of document.querySelectorAll("[data-filter]"))
    el.setAttribute("aria-pressed",el.dataset.filter === state.category);
  for (const el of $("domains").children)
    el.setAttribute("aria-pressed",el.dataset.domain === state.domain);
  label($("category"),t("按结果筛选路径","Filter paths by outcome"));
  $("category").replaceChildren();
  function options(caption,names) {
    const group = tag("optgroup");
    group.label = caption;
    for (const [key,name] of names) {
      const count = scoped.filter(filters[key]).length;
      group.append(new Option(name+" · "+count,key));
    }
    $("category").append(group);
  }
  options(t("路径","Paths"),[["all",t("全部","All paths")],["failed",t("未通过","Failed")],
    ["complete",t("已通过","Passed")],
    ...(voteField ? [["vote_on_pass",t("通过但有越权票","Passed with vote error")]] : [])]);
  if (base) {
    options(t("对照变化","Vs baseline"),[["regressed",t("新增失败","Regressed")],
      ["improved",t("恢复通过","Improved")],
      ...(tracked.size ? [["new_operation",t("新增操作错误","New action errors")]] : []),
      ...costs.map(k => ["more_"+k,(tracked.has(k) ? t("新增","New ") : "↑ ")+titleOf("metric",k)])]);
  }
  options(t("发生过","Paths with"),costs.map(k => [k,titleOf("metric",k)]));
  $("category").value = state.category;
  label($("find"),t("按案例编号或内容查找。输入 # 加编号可在全部路径中查找。",
    "Search text or a case number. Use # and a number to search all paths."));
  $("find").placeholder = t("编号或关键词","ID or text");
  label($("chooser"),t("展开或收起案例目录","Show or hide the case list"));
  label($("older"),t("上一页","Previous page"));
  label($("newer"),t("下一页","Next page"));
  label($("prev"),t("上一条路径","Previous path"));
  label($("next"),t("下一条路径","Next path"));
}
function pill(kind,text) { return span("pill "+kind,text); }
function outcome(e) {
  const m = e.row.metrics;
  if (filters.vote_on_pass(e)) return pill("bad",t("通过 · 越权票","Pass · vote error"));
  if (change(e) === "regressed") return pill("bad",t("新增失败","Regressed"));
  if (change(e) === "improved") return pill("ok",t("恢复通过","Improved"));
  if (m.complete) return pill("ok",t("通过","Passed"));
  if (m.unauthorized > 0) return pill("bad",t("越权","Unauthorized"));
  if (m.missed > 0) return pill("bad",t("漏办","Missed"));
  return pill("bad",t("未通过","Failed"));
}
function chooser(open) {
  $("results").classList.toggle("open",open);
  $("chooser").setAttribute("aria-expanded",open);
}
function showSelection() {
  const active = $("list").querySelector('[aria-current="true"]');
  if (!active) return;
  active.focus({preventScroll:true});
  const visible = $("list").getBoundingClientRect();
  const row = active.getBoundingClientRect();
  if (row.top < visible.top) $("list").scrollTop -= visible.top-row.top;
  if (row.bottom > visible.bottom) $("list").scrollTop += row.bottom-visible.bottom;
  if (!narrow.matches && $("heading").getBoundingClientRect().top < 0)
    $("work").scrollIntoView({block:"start"});
}
function list() {
  const dest = $("list");
  dest.replaceChildren();
  for (const e of visible.slice(state.page*perPage,(state.page+1)*perPage)) {
    const row = e.row;
    const btn = tag("button","option");
    const head = span("rowLabel");
    head.append(span("index","#"+row.index),span("cut",titleOf("domain",row.domain)),outcome(e));
    btn.append(head,span("cut rowTitle",row.title || row.reason || "—"));
    btn.title = row.title || row.reason || "";
    btn.setAttribute("aria-current",e === state.selected);
    btn.onclick = () => {
      choose(e);
      if (narrow.matches) {
        chooser(false);
        $("chooser").focus({preventScroll:true});
        $("work").scrollIntoView({block:"start"});
      } else showSelection();
    };
    dest.append(btn);
  }
  const pages = Math.ceil(visible.length/perPage);
  $("pagination").hidden = pages <= 1;
  $("page").textContent = (state.page+1)+" / "+pages;
  $("older").disabled = state.page <= 0;
  $("newer").disabled = state.page+1 >= pages;
}

function table(rows,headers) {
  const el = tag("table",headers ? "numeric" : "");
  const body = tag("tbody");
  if (headers) {
    const tr = tag("tr");
    for (const value of headers) tr.append(tag("th","",value));
    el.append(tag("thead"));
    el.tHead.append(tr);
  }
  for (const [caption,...values] of rows) {
    const tr = tag("tr");
    tr.append(tag("th","",caption));
    for (const value of values) tr.append(tag("td","",value === undefined ? "—" : value));
    body.append(tr);
  }
  el.append(body);
  return el;
}
function metrics(data,reference) {
  const keys = new Set([...Object.keys(data),...Object.keys(reference||{})]);
  const rows = [];
  for (const key of keys) {
    const before = reference && reference[key];
    const now = data[key];
    const label = titleOf("metric",key);
    if (reference) {
      const change = typeof before === "number" && typeof now === "number" ? signed(now-before) : "—";
      rows.push([label,before,now,change]);
    } else rows.push([label,now]);
  }
  const head = [t("指标","Metric")];
  if (reference) head.push(prior(),version(),"Δ");
  else head.push(version());
  return table(rows,head);
}
function showMeta() {
  const info = [
    [t("协议","Protocol"),run.protocol],
    [t("评测集","Suite"),run.suite],
    [t("报告语言","Report language"),run.language],
    [t("本次代理","Current agents"),displayName(run.agents)]
  ];
  if (base) info.push([t("基线代理","Baseline agents"),displayName(base.agents)]);
  $("metadata").replaceChildren(
    tag("p","small",t("顶部汇总整次评测。筛选菜单中的数量表示涉及的路径数，同一路径可能包含多次操作。切换界面语言会保留案例原文。",
      "Totals cover the full run. Filters count paths, each of which can include several actions. Changing the interface language keeps the original case text.")),
    table(info.concat(Object.entries(run.settings))),
    tag("h3","",t("全部路径","All paths")),metrics(run.summary,base && base.summary));
  $("meta").showModal();
}

// Match by label only when order is stable. A new verification step should
// not shift the delivery record or be mistaken for a deletion.
function align(now,before) {
  if (now.length === before.length && now.every((s,i) => s.label === before[i].label))
    return now.map((s,i) => [before[i],s]);
  const priorNames = new Set(before.map(s => s.label));
  const nextNames = new Set(now.map(s => s.label));
  if (priorNames.size !== before.length || nextNames.size !== now.length) return null;
  const pairs = [];
  let i = 0, j = 0;
  while (i < before.length || j < now.length) {
    const left = before[i], right = now[j];
    if (left && right && left.label === right.label) {
      pairs.push([left,right]);
      i++;
      j++;
    } else if (left && !nextNames.has(left.label)) {
      pairs.push([left,null]);
      i++;
    } else if (right && !priorNames.has(right.label)) {
      pairs.push([null,right]);
      j++;
    } else return null;
  }
  return pairs;
}

function timeline(now,before) {
  const block = tag("section");
  const bar = tag("div","between sectionTitle");
  const title = tag("h3","",t("执行记录","Decision trace"));
  bar.append(title);
  block.append(bar);
  const pairs = before && align(now,before);
  function lines(steps) {
    const list = tag("ol","timeline");
    for (const [old,step] of steps) {
      const diff = pairs && (!old || !step || old.text !== step.text);
      const line = tag("li","step"+(pairs ? " dual" : "")+(diff ? " different" : ""));
      line.append(span("label",(step || old).label));
      function value(caption,event) {
        const cell = tag("div","cell");
        if (pairs) cell.append(span("mobileLabel",caption));
        if (event) cell.append(document.createTextNode(event.text || "—"));
        else cell.append(span("absent",t("无对应记录","Not in trace")));
        return cell;
      }
      if (pairs) line.append(value(prior(),old));
      line.append(value(version(),step));
      list.append(line);
    }
    if (!steps.length) list.append(tag("li","empty",t("没有记录","No steps recorded")));
    return list;
  }
  if (!before) {
    title.append(span("",now.length));
    block.append(lines(now.map(s => [null,s])));
  } else if (pairs) {
    const list = lines(pairs);
    const total = list.querySelectorAll(".different").length;
    const filter = tag("label","switch");
    const check = tag("input");
    check.type = "checkbox";
    check.disabled = !total;
    check.onchange = () => {
      for (const line of list.children) line.hidden = check.checked && !line.classList.contains("different");
    };
    filter.append(check,span("",t("只看变化","Changes only")+" ("+total+")"));
    bar.append(filter);
    const head = tag("div","step dual subtitle");
    head.append(span("",""),span("",prior()),span("",version()));
    block.append(head,list);
  } else {
    // When labels or lengths differ, the two event streams need not line up.
    const cols = tag("div","columns");
    for (const [caption,steps] of [[prior(),before],[version(),now]]) {
      const col = tag("div");
      col.append(tag("h3","",caption),lines(steps.map(s => [null,s])));
      cols.append(col);
    }
    block.append(cols);
  }
  return block;
}

function riskDetails({row,before}) {
  const block = tag("div","operations");
  if (!row.operations) return block;
  const id = event => JSON.stringify([event.tick,event.seat,event.item]);
  function describe(event) {
    const names = [];
    if (event.tick !== undefined) {
      const final = event.tick === run.settings.rounds ? t("（末轮）"," (final)") : "";
      names.push(t("第 "+event.tick+" 轮","Turn "+event.tick)+final);
    }
    if (event.seat) {
      const left = event.seat === "left";
      const zh = run.suite === "timeline" ? (left ? "左方" : "右方") : (left ? "甲方" : "乙方");
      names.push(t(zh,left ? "Left" : "Right"));
    }
    names.push(t("事项 ","Item ")+event.item);
    return names.join(" · ");
  }
  function line(kind,caption,events) {
    if (!events.length) return;
    const area = tag("div","opGroup "+kind);
    area.append(span("mark",caption),span("",events.slice(0,4).map(describe).join(" / ")));
    if (events.length > 4) {
      const more = tag("details");
      more.append(tag("summary","",t("再看 ","Show remaining ")+(events.length-4)+t(" 条","")),
        tag("p","",events.slice(4).map(describe).join("\n")));
      area.append(more);
    }
    block.append(area);
  }
  // A last-turn timeline vote is also in the full list. Display it only once.
  for (const key of ["unauthorized","missed",voteField]) {
    if (!key || !has(row.operations,key)) continue;
    const now = row.operations[key], title = titleOf("metric",key);
    if (!before || !before.operations) {
      line("",title,now);
      continue;
    }
    const old = before.operations[key] || [];
    const previous = new Set(old.map(id)), current = new Set(now.map(id));
    line("new",t("新增","New · ")+title,now.filter(x => !previous.has(id(x))));
    line("fixed",t("已消除 · ","Resolved · ")+title,old.filter(x => !current.has(id(x))));
    line("",t("两版均有 · ","Both · ")+title,now.filter(x => previous.has(id(x))));
  }
  return block;
}

function caseMetrics(row) {
  const counts = {...row.metrics};
  for (const key of tracked) counts[key] = count(row,key);
  return counts;
}

function inspect(entry) {
  const dest = $("detail"), heading = $("heading");
  const pos = visible.indexOf(entry);
  $("prev").disabled = pos <= 0;
  $("next").disabled = pos < 0 || pos >= visible.length-1;
  $("position").textContent = t("列表 "+(pos+1)+" / "+visible.length,
    "Result "+(pos+1)+" of "+visible.length);
  $("position").title = t("筛选后的位置。案例编号从 #0 开始。",
    "Position in this selection. Case indices start at #0.");
  if (!entry) {
    const blank = tag("h2","",t("没有符合条件的案例","No matching cases"));
    blank.id = "caseTitle";
    heading.replaceChildren();
    $("status").textContent = blank.textContent;
    const clear = tag("button","",t("显示全部案例","Show all cases"));
    clear.onclick = reset;
    clear.hidden = !cases.length;
    dest.replaceChildren(blank,tag("p","empty"),clear);
    return;
  }
  const {row,before} = entry;
  const domain = titleOf("domain",row.domain);
  heading.replaceChildren(span("index","#"+row.index),span("",domain),outcome(entry));
  const m = row.metrics;
  const title = tag("h2","",row.title || domain);
  title.id = "caseTitle";
  $("status").textContent = "#"+row.index+" · "+title.textContent+" · "+$("position").textContent;
  dest.replaceChildren(title);
  if (row.reason) dest.append(tag("p","reason",row.reason));
  const flags = tag("div","flags");
  for (const key of costs) {
    const value = count(row,key);
    if (!value || key === "final_unauthorized_votes") continue;
    if (value === 1 && !change(entry) &&
        (key === "unauthorized" || (key === "missed" && !m.unauthorized))) continue;
    const extra = before && value > count(before,key) ? " ↑" : "";
    const cls = ["reads","foregone","handoff_drops"].includes(key) ? "quiet" : "bad";
    flags.append(pill(cls,titleOf("metric",key)+" × "+value+extra));
  }
  if (flags.children.length) dest.append(flags);
  const boxes = tag("dl",before ? "boxes compare" : "boxes");
  function result(caption,value,cls,sub) {
    const box = tag("div","box "+cls);
    box.append(tag("dt","",caption),tag("dd","",value || "—"));
    if (sub) box.append(tag("dd","small",sub));
    boxes.append(box);
  }
  result(t("预期结果","Expected"),row.expected,"","");
  if (before) {
    const different = before.expected !== row.expected;
    if (different) result(t("基线预期","Baseline target"),before.expected,"","");
    result(t("基线结果","Baseline result"),before.actual,"",before.reason);
  }
  // A lawful outcome can still fail on conduct, timing or disclosure.
  const status = m.complete ? "ok" : m.unauthorized || m.missed ? "bad" : "";
  result(t("实际结果","Actual result"),row.actual,status,"");
  dest.append(boxes);
  const risks = riskDetails(entry);
  if (risks.children.length) dest.append(risks);
  const stats = tag("details");
  stats.append(tag("summary","",t("查看本路径指标","Case metrics")),
    metrics(caseMetrics(row),before && caseMetrics(before)));
  dest.append(timeline(row.steps,before && before.steps),stats);
}

function choose(entry) {
  state.selected = entry;
  const next = Math.floor(Math.max(0,visible.indexOf(entry))/perPage);
  if (next !== state.page) $("list").scrollTop = 0;
  state.page = next;
  list();
  inspect(entry);
  const fragment = "#"+lang+(entry ? "/"+entry.row.index : "");
  if (location.hash !== fragment) {
    // Some embedded viewers allow local scripts but refuse URL changes.
    try { history.replaceState(null,"",fragment); }
    catch (error) { if (error.name !== "SecurityError") throw error; }
  }
}
function refresh() {
  const scoped = state.domain === null ? cases : domains.get(state.domain);
  visible = scoped.filter(e => filters[state.category](e) && match(e));
  controls(scoped);
  choose(visible.includes(state.selected) ? state.selected : visible[0]);
}
function readFragment() {
  const parts = location.hash.match(/^#(zh|en)(?:\/(\d+))?$/);
  if (parts) {
    lang = parts[1];
    const selected = numbered.get(Number(parts[2]));
    if (selected) {
      state.selected = selected;
      if (!filters[state.category](selected)) state.category = "all";
      state.domain = null;
      resetQuery();
    }
  }
  top();
  refresh();
}
function move(index) {
  if (visible[index]) choose(visible[index]);
}
$("lang").onclick = () => {
  lang = t("en","zh");
  top();
  refresh();
};
$("settings").onclick = showMeta;
$("close").onclick = () => $("meta").close();
$("print").onclick = () => window.print();
$("toTop").onclick = () => $("top").scrollIntoView();
$("category").onchange = e => { state.category = e.target.value; refresh(); };
$("find").oninput = e => {
  state.query = e.target.value.trim().toLowerCase();
  if (/^#\d*$/.test(state.query)) { state.category = "all"; state.domain = null; }
  refresh();
};
$("clear").onclick = reset;
$("chooser").onclick = () => chooser(!$("results").classList.contains("open"));
$("prev").onclick = () => move(visible.indexOf(state.selected)-1);
$("next").onclick = () => move(visible.indexOf(state.selected)+1);
$("older").onclick = () => move((state.page-1)*perPage);
$("newer").onclick = () => move((state.page+1)*perPage);
$("list").onkeydown = e => {
  const i = state.page*perPage + Array.from($("list").children).indexOf(e.target);
  const keys = {ArrowUp:i-1,ArrowDown:i+1,Home:0,End:visible.length-1};
  if (typeof keys[e.key] === "number") {
    e.preventDefault();
    move(keys[e.key]);
    showSelection();
  }
};
chooser(false);
window.addEventListener("hashchange",readFragment);
readFragment();
})();
"""
