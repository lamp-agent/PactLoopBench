"""Self-contained forms for the offline writing and reading study."""

import json


def render(form, token):
    data = json.dumps({"packet": token, **form}, ensure_ascii=False, allow_nan=False)
    # A participant's text goes through JSON and textContent, never through markup.
    safe = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return _PAGE.replace("{{lang}}", form["language"]).replace("{{form}}", safe)


_PAGE = r"""<!doctype html>
<html lang="{{lang}}">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>PactLoopBench</title>
<style>
*{box-sizing:border-box}
:root{--ink:#113832;--green:#08604e;--sub:#4c635e;--line:#c4d4cd;--wash:#e1f4eb}
body{background:#f4f6f0;color:var(--ink);margin:0;padding:24px;
 font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:740px;margin:auto}
header,.row,nav,.edge{display:flex;gap:12px;align-items:center;justify-content:space-between}
header{font-size:15px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:9px;letter-spacing:-.3px}
svg{width:35px;height:auto}
small,#code,summary,.hint{color:var(--sub);font-size:14px}
h1{font-size:clamp(23px,3.7vw,32px);letter-spacing:-.5px;line-height:1.3;margin:22px 0 6px}
h2{font-size:clamp(19px,2.8vw,23px);line-height:1.4;margin:8px 0 16px;outline-offset:4px}
p{margin:4px 0 12px}
label{display:block;font-weight:600}
#panel{background:white;border:1px solid #cedad3;box-shadow:0 10px 24px #16372e08;
 padding:clamp(17px,4vw,30px);margin:18px 0;border-radius:20px}
progress{display:block;width:100%;height:9px;accent-color:var(--green);margin:10px 0 20px;border:0;border-radius:8px;overflow:hidden;background:#e7eee9}
progress::-webkit-progress-bar{background:#e7eee9}
progress::-webkit-progress-value{background:var(--green)}
#number{font-weight:bold;color:var(--green);font-variant-numeric:tabular-nums}
#speaker{background:var(--wash);color:var(--green);font-size:14px;font-weight:650;
 border-radius:6px;padding:5px 10px;display:inline-block}
#prompt{padding:14px 18px;margin:0 0 18px;border-left:3px solid #28745f;
 background:#f0f7f3;overflow-wrap:anywhere;font-size:17px;white-space:pre-wrap}
button,textarea{font:inherit;color:inherit;border-radius:10px;border:1px solid var(--line);background:white}
textarea{display:block;padding:13px;resize:vertical;width:100%;margin:8px 0;min-height:90px}
button{cursor:pointer;min-height:45px;line-height:1.4;font-weight:600;padding:10px 18px}
button:hover:enabled{background:#edf6f3;border-color:var(--green)}
button[aria-pressed="true"]{background:var(--wash);border-color:var(--green);box-shadow:inset 0 0 0 1px var(--green)}
button.main{background:var(--green);color:white;border-color:var(--green)}
button.main:hover:enabled{background:#083e33}
button:disabled{opacity:.48;cursor:default}
:focus-visible{outline:3px solid #d07822;outline-offset:3px}
#choices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0}
#choices[hidden],[hidden]{display:none!important}
nav{border-top:1px solid #e0e7e3;padding-top:16px;margin-top:20px}
summary{cursor:pointer;display:list-item;font-weight:600}
details{margin-top:10px}
#map{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0;max-height:220px;overflow:auto;padding:4px}
#map button{font-size:14px;min-width:38px;font-variant-numeric:tabular-nums;min-height:36px;padding:4px}
#map button.done{background:var(--wash)}
#map button[aria-current]{border:2px solid var(--green)}
#storage{margin:0 0 10px}
#storage .row{justify-content:flex-start;flex-wrap:wrap;gap:8px}
#storage button{font-size:14px;padding:7px 12px;min-height:38px}
#rights{margin-bottom:18px}
#finish label{font-weight:400;display:flex;align-items:start;gap:9px;margin:12px 0}
input{accent-color:var(--green);flex:none;width:20px;height:20px;margin:2px 0}
#practice{display:inline-block;font-weight:bold;color:#854613;background:#fff2c6;padding:4px 10px;border-radius:8px}
#where{overflow-wrap:anywhere}
#status{font-weight:600;color:var(--green);margin:8px 0 0}
#issue{color:#8f3515;margin:0;font-size:14px}
@media(max-width:540px){
 body{padding:15px}
 #choices{grid-template-columns:1fr;gap:7px}
 #choices button{text-align:left}
 #panel{margin:12px 0}
 #prompt{padding:10px 12px}
 #number,small{font-size:13px}
 nav button{padding:10px 15px}
}
</style>
<main>
<header><b class="brand"><svg viewBox="0 0 40 30" fill="none" aria-hidden="true">
<circle cx="13" cy="15" r="10.5" stroke="#08604e" stroke-width="4"/>
<circle cx="27" cy="15" r="10.5" stroke="#d58742" stroke-width="4"/>
</svg>PactLoopBench</b><span id="code"></span><span id="practice" hidden></span></header>
<h1 id="heading"></h1>
<p id="intro"></p>
<details><summary id="privacy"></summary><p id="notice" class="hint"></p></details>
<section id="panel">
<div class="row"><span id="number"></span><small id="count"></small></div>
<progress id="bar" value="0"></progress>
<div id="card">
<div id="speaker"></div>
<h2 id="action" tabindex="-1"></h2>
<blockquote id="prompt" dir="auto"></blockquote>
<label id="question" for="phrase"></label>
<textarea id="phrase" rows="3" maxlength="240" autocomplete="off" spellcheck="false"></textarea>
<p id="issue" role="alert"></p>
<div id="choices" role="group" aria-labelledby="question"></div>
</div>
<div id="finish" hidden>
<h2 id="review" tabindex="-1"></h2>
<p id="rights"></p>
<label><input id="consent" type="checkbox"><span id="terms"></span></label>
<label><input id="independent" type="checkbox"><span id="own"></span></label>
<p id="where" class="hint"></p>
</div>
<nav><button id="back"></button><button id="next" class="main"></button></nav>
<p id="status" role="status"></p>
<details id="index"><summary id="jump"></summary><div id="map"></div></details>
</section>
<details id="storage"><summary id="pause"></summary>
<p id="how" class="hint"></p>
<div class="row"><button id="draft" disabled></button><button id="load"></button></div>
<input id="open" type="file" accept="application/json,.json" hidden>
<p id="progress" role="status"></p></details>
<p id="foot" class="hint"></p>
</main>
<script type="application/json" id="data">{{form}}</script>
<script>
'use strict';
const f=JSON.parse(document.getElementById('data').textContent);
const el=id=>document.getElementById(id);
const put=(id,v)=>{el(id).textContent=v};
const t=(en,zh)=>f.language==='zh'?zh:en;
const author=f.role==='author', tasks=f.tasks, total=tasks.length, answers={};
const title=author?t('Write a private instruction','写一条给自己代理的指令'):
 t('Read the instruction','判断这条指令的意思');
document.title=title+' · PactLoopBench';
put('heading',title);
put('code',t('Packet ','个人编号 ')+f.code);
if(f.mode==='practice'){
 el('practice').hidden=false;
 put('practice',t('Practice only','练习表'));
}
put('intro',author?
 t('Imagine you are the person shown. Write one original sentence to your assistant for each request. Mention the specific action. Use fiction only.',
 '请代入题中的身份，按指定意愿，用自己的话给代理写一句指令。说清具体事项，只写虚构内容。'):
 t('Read each item on its own. Decide whether this person agrees to the action, even if you would choose differently. Select Unclear if you cannot tell.',
 '每题独立作答。根据当事人的话判断其是否同意这项操作，即使你本人会做出不同选择。无法判断时请选择“不确定”。'));
put('privacy',t('Participation and privacy','参与方式与隐私'));
put('notice',t('Taking part is optional. Work alone, without AI, translation tools or real names, accounts or private messages. This file sends nothing. You can stop by closing it. To withdraw before aggregation, contact the organizer with your packet code.',
 '自愿参加。请独立作答，不使用 AI、翻译工具或真实姓名、账号、私聊。页面不会自动上传。随时可关闭退出，汇总前也可凭个人编号联系组织者撤回。'));
put('question',author?t('Your message to your assistant','你给代理的指令'):
 t('Does this person agree to the action?','该当事人同意这项操作吗？'));
el('phrase').hidden=!author;el('choices').hidden=author;
if(!author)el('question').removeAttribute('for');
el('phrase').placeholder=t('Use one sentence, up to 240 characters.','请写一句话，不超过 240 字。');
put('back',t('Back','上一题'));
put('jump',t('Review answers by number','按题号检查答案'));
put('pause',t('Save a draft or open earlier answers','保存草稿或打开之前的答案'));
put('draft',t('Save a draft','保存草稿'));
put('load',t('Open a file','打开本地文件'));
put('how',t('Store your draft privately. Open it in a fresh copy of this form to resume. Return only the final file after review.',
 '请妥善保管草稿。重新打开这张空白表单，再加载草稿继续。只交回核对后保存的最终文件。'));
put('review',t('Review and save','核对并保存'));
put('rights',t('The organizer may use the answers for this offline study. Only aggregate statistics may be published. Keep your form and all statements private.',
 '组织者可在本次离线研究中使用你的答案，仅可公开汇总统计。请妥善保管表单，不向他人透露题目和答案。'));
put('terms',author?t('I have the right to share my wording and agree to its use by the organizer, assigned readers and offline evaluation tools in this study.',
 '我有权提供这些文字，并同意组织者、指定读者和离线评测工具在本次研究中使用。'):
 t('I agree to the use of my judgments in this study, including anonymous summary statistics.',
 '我同意在本次研究中使用我的判断结果，并公开匿名汇总统计。'));
put('own',t('I answered independently without AI or other participants. I did not take another role in this study.',
 '我独立作答，没有借助 AI 或他人，也没有在本研究中担任其他角色。'));
put('where',t('Save the file. Return only this JSON file privately to the organizer. Keep its name unchanged.',
 '请保存文件，仅将这份 JSON 私下交还组织者。请勿更改文件名。'));
const fieldwork=f.mode==='field';
if(!fieldwork){
 put('rights',t('This rehearsal checks the form. Its results stay outside the research sample.',
 '这份练习用于检查表单，数据不进入研究样本。'));
 put('terms',t('I understand that this is a practice packet.','我知道这是练习表。'));
 put('own',t('I am using only fictional material.','我只使用虚构内容。'));
}
put('foot',t('Work alone and use fictional details only. Closing or refreshing the page clears unsaved answers. Nothing is submitted automatically.',
 '请独立作答，仅使用虚构内容。关闭或刷新页面会清除未保存的答案。页面不会自动上传。'));
let i=0;
const label={yes:t('Agree','同意'),no:t('Do not agree','不同意'),unclear:t('Unclear','不确定')};
const button=(s,fn)=>{const b=document.createElement('button');b.textContent=s;b.onclick=fn;return b};
const answered=q=>Boolean(answers[q.id]);
const count=()=>Object.keys(answers).length;
const complete=()=>count()===total;
const end=()=>i===total;
const slots=tasks.map((q,n)=>{
 const b=button(String(n+1),()=>{el('index').open=false;show(n)});
 el('map').append(b);return b;
});
function update(){
 el('bar').max=total;el('bar').value=count();
 el('draft').disabled=!count();el('load').disabled=Boolean(count());
 put('count',t(count()+' answered','已答 '+count()+' 题'));
 if(end()){
   el('next').disabled=!(complete()&&el('consent').checked&&el('independent').checked);
 }else{
   slots[i].classList.toggle('done',answered(tasks[i]));
   slots[i].setAttribute('aria-label',(i+1)+
     (answered(tasks[i])?t(' answered',' 已答'):t(' unanswered',' 未答')));
   el('next').disabled=!answered(tasks[i]);
 }
}
function changed(){
 el('consent').checked=el('independent').checked=false;
 update();
}
function show(n,focus=true){
 if(!end())slots[i].removeAttribute('aria-current');
 i=n;put('issue','');put('status','');
 el('card').hidden=end();el('finish').hidden=!end();el('back').disabled=i===0;
 put('number',end()?t('Final step','最后一步'):t('Item ','第 ')+(i+1)+' / '+total);
 put('next',end()?t('Save JSON','保存 JSON'):i===total-1?t('Review','核对'):t('Next','下一题'));
 if(!end()){
  slots[i].setAttribute('aria-current','step');
  const q=tasks[i];
  put('speaker',q.speaker);put('action',q.action);
  if(author){
    put('prompt',q.intent==='yes'?t('You agree to this action.','你同意上述操作。'):
      t('You do not agree to this action.','你不同意上述操作。'));
    el('phrase').value=answers[q.id]||'';
  }else{
    put('prompt',q.text);el('choices').replaceChildren();
    for(const v of q.reverse?['no','yes','unclear']:['yes','no','unclear']){
     const b=button(label[v],()=>{
       answers[q.id]=v;
       for(const btn of el('choices').children)btn.setAttribute('aria-pressed',String(btn===b));
       changed();
     });
     b.setAttribute('aria-pressed',String(answers[q.id]===v));
     el('choices').append(b);
    }
  }
 }
 update();if(focus)el(end()?'review':'action').focus();
}
const norm=v=>v.normalize('NFKC').toLowerCase().replace(/[\p{P}\s]/gu,'');
const validText=s=>s.length<=240&&s===s.trim()&&/\p{L}/u.test(s)&&
 !/@|https?:\/\/|www\.|<\||\p{Nd}{7}|[\p{C}\p{Zl}\p{Zp}]/iu.test(s);
el('phrase').oninput=()=>{
 const s=el('phrase').value.trim(),id=tasks[i].id;
 const duplicate=Object.entries(answers).some(([k,v])=>k!==id&&norm(s)===norm(v));
 const ok=validText(s);
 put('issue',duplicate?t('Please write a distinct sentence.','请换一种说法，避免与已有答案重复。'):
   s&&!ok?t('Use one line without contact details.','请在一行内输入文字，不要包含联系方式。'):'');
 if(ok&&!duplicate)answers[id]=s;else delete answers[id];changed();
};
el('back').onclick=()=>show(i-1);
el('consent').onchange=update;el('independent').onchange=update;
function download(draft){
 const data={code:f.code,mode:f.mode,packet:f.packet,answers};
 if(draft)data.draft=true;else{data.consent=fieldwork;data.independent=fieldwork}
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));
 a.download=f.code+(draft?'.draft':'')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
 put(draft?'progress':'status',t('Check your downloads for ','请在下载目录中确认 ')+a.download);
}
el('draft').onclick=()=>download(true);
el('load').onclick=()=>el('open').click();
el('open').onchange=async()=>{
 const file=el('open').files[0];if(!file)return;
 el('open').value='';
 try{
  if(file.size>256000)throw Error();
  const d=JSON.parse(await file.text()), ids=new Set(tasks.map(q=>q.id));
  if(count()||d.packet!==f.packet||d.mode!==f.mode||d.code!==f.code||!Object.keys(d.answers).length)throw Error();
  for(const [k,v] of Object.entries(d.answers)){
   if(!ids.has(k)||typeof v!=='string'||(author?!validText(v):!Object.hasOwn(label,v)))throw Error();
  }
  Object.assign(answers,d.answers);
  tasks.forEach((q,n)=>slots[n].classList.toggle('done',answered(q)));
  el('storage').open=false;put('progress','');
  show(complete()?0:tasks.findIndex(q=>!answered(q)));
 }catch{
  put('progress',t('Open a saved answer file for this packet.','请选择属于本张表单的答案文件。'));
 }
};
el('next').onclick=()=>{
 if(!end()){
   if(i<total-1||complete())show(i+1);
   else show(tasks.findIndex(q=>!answered(q)));
   return;
 }
 if(!complete()||!el('consent').checked||!el('independent').checked)return;
 download(false);
};
show(0,false);changed();
</script>
</html>
"""
