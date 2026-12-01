// 任务台（合并 新建任务 + 任务结果）

import { $, credClass, credColor, credText, _arr } from './common.js';
import { showView } from './nav.js';

let timer=null;
let currentJobId=null;

export async function start(){
  const topic=$('#topic').value.trim();
  if(!topic){alert('请输入话题/关键词');return;}
  $('#start').disabled=true;
  $('#status').textContent='创建任务中…';
  const r=await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({topic,num_sources:+$('#num').value})});
  const {job_id}=await r.json();
  poll(job_id);
}

function poll(id){
  if(timer)clearInterval(timer);
  timer=setInterval(async ()=>{
    const r=await fetch('/api/jobs/'+id);
    const d=await r.json();
    const j=d.job;
    $('#status').textContent='状态：'+j.status+(j.error?(' · '+j.error):'');
    if(['done','error'].includes(j.status)){
      clearInterval(timer);
      $('#start').disabled=false;
      showView('tasks');
      render(d);
    }
  },1500);
}

function render(d){
  $('#result').classList.remove('hidden');
  currentJobId = d.job.id;
  const j=d.job;
  const v=j.overall_score||0;
  $('#ring').style.setProperty('--p', Math.round(v*100));
  $('#ringVal').textContent=Math.round(v*100)+'%';
  $('#ringVal').style.color=credColor(v);
  $('#resSub').textContent='话题：'+j.topic+' · 来源数：'+j.num_sources+' · 状态：'+j.status;
  $('#jobMeta').textContent='话题：'+j.topic+' · 来源数：'+j.num_sources+' · 状态：'+j.status;

  // sources
  const tb=$('#srcTable tbody'); tb.innerHTML='';
  $('#srcCount').textContent=d.sources.length;
  d.sources.forEach(s=>{
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${s.domain}</td><td><a style="color:var(--accent)" href="${s.url}" target="_blank">${(s.title||s.url).slice(0,80)}</a></td>`+
      `<td><span class="badge ${s.kind==='official'?'b-official':'b-thirdparty'}">${s.kind==='official'?'官方':'第三方'}</span></td>`+
      `<td><span class="badge ${credClass(s.status)}">${s.status}</span></td><td>${s.sentence_count}</td>`;
    tb.appendChild(tr);
  });

  // claims: relevant first, off-topic collapsed separately
  const box=$('#claims'); box.innerHTML='';
  const off=d.claims.filter(c=>c.relevant===0);
  const main=d.claims.filter(c=>c.relevant!==0);
  if(!main.length && !off.length){box.innerHTML='<div class="muted">未能从来源中提取到可对比的说法。</div>';return;}
  main.forEach(c=>box.appendChild(_claimEl(c)));
  if(off.length){
    const det=document.createElement('details'); det.style.marginTop='14px';
    det.innerHTML=`<summary>⚠️ 离题 / 低相关说法（${off.length} 条，已剔除出整体可信度评分）</summary>`;
    const wrap=document.createElement('div'); wrap.style.marginTop='8px';
    off.forEach(c=>wrap.appendChild(_claimEl(c,true)));
    det.appendChild(wrap); box.appendChild(det);
  }

  // off-topic warning banner
  const warn=$('#warn');
  if(d.claims.length && off.length/d.claims.length>=0.5){
    warn.classList.remove('hidden');
    warn.innerHTML='⚠️ <b>本次多数来源与话题无关</b>（'+off.length+'/'+d.claims.length+
      ' 条说法被判定离题）。整体可信度已剔除离题内容，仅作参考；建议更换更精准的搜索词或核查来源。';
  } else { warn.classList.add('hidden'); }
}

function _claimEl(c, isOff){
  const div=document.createElement('div'); div.className='claim'+(isOff?' off':'');
  const col=credColor(c.credibility);
  const off=_arr(c.official_domains);
  const tp=_arr(c.domains).filter(x=>!off.includes(x));
  const extra=c.official_confirmed?`<span class="badge b-official">✅ 官方印证</span> `:'';
  const rel=c.relevance!=null?`<span class="muted"> · 相关性 ${c.relevance.toFixed(2)}</span>`:'';
  const offTags=off.length?`<div class="domains">官方来源：${off.map(x=>`<span class="tag off">${x}</span>`).join('')}</div>`:'';
  div.innerHTML=`<div class="txt">${c.text}</div>`+
    `<div><span class="badge ${c.support_count>=2?'b-done':'b-empty'}">${c.support_count} 个第三方来源</span> ${extra}`+
    `<span class="cred-${c.credibility>=0.6?'hi':c.credibility>=0.15?'mid':'lo'}">${credText(c.credibility)}</span>${rel}</div>`+
    `<div class="bar"><i style="width:${Math.round(c.credibility*100)}%;background:${col}"></i></div>`+
    `<div class="domains">${tp.map(x=>`<span class="tag">${x}</span>`).join('')}</div>`+offTags;
  return div;
}

export async function exportReport(){
  if(!currentJobId){return;}
  $('#exportStatus').textContent='生成报告中…';
  try{
    const r=await fetch('/api/jobs/'+currentJobId+'/report');
    if(!r.ok){$('#exportStatus').textContent='导出失败：'+r.status;return;}
    const md=await r.text();
    const blob=new Blob([md],{type:'text/markdown;charset=utf-8'});
    const a=document.createElement('a');
    a.href=URL.createObjectURL(blob);
    a.download='netseeker-report-'+currentJobId+'.md';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(a.href);
    $('#exportStatus').textContent='已下载 ✓';
  }catch(e){
    $('#exportStatus').textContent='导出出错：'+e.message;
  }
}

$('#start').onclick=start;
$('#exportBtn').onclick=exportReport;
