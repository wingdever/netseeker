// CSV 导入

import { $, esc } from './common.js';

export async function refreshImpBadge(){
  try{
    const r=await fetch('/api/import/state'); const d=await r.json();
    $('#impRefuseN').textContent=d.refuse||0;
    const b=$('#impBadge');
    if(d.pending>0){
      b.textContent=d.pending+' 条待确认（'+(d.label||d.target_table||'')+'）';
      b.style.display='';
    }else{
      b.textContent='0 条待确认';
      b.style.display='none';
    }
  }catch(e){}
}

export async function loadImport(){
  try{
    const r=await fetch('/api/import/preview');
    if(!r.ok){ const e=await r.json().catch(()=>({})); showImpWarn(e.detail||'解析失败'); return; }
    const d=await r.json();
    hideImpWarn();
    $('#impInfo').textContent=`目标表：${d.label}（${d.target_table}） · 共 ${d.rows.length} 条`;
    renderImport(d.rows);
    await refreshImpBadge();
  }catch(e){ showImpWarn('请求失败：'+e.message); }
}

function showImpWarn(m){ const w=$('#impWarn'); w.textContent=m; w.classList.remove('hidden'); }
function hideImpWarn(){ $('#impWarn').classList.add('hidden'); }

function impStatusBadge(s){
  const map={ok:['b-official','可导入'],exists:['b-empty','已存在'],error:['b-error','解析失败']};
  const [c,t]=map[s]||['b-empty',s];
  return `<span class="badge ${c}">${t}</span>`;
}

function renderImport(rows){
  const tb=$('#impTable tbody'); tb.innerHTML='';
  $('#impBadge').textContent=rows.length+' 条待确认';
  if(!rows.length){
    tb.innerHTML='<tr><td colspan="5" class="muted">暂无待导入数据。把 pending.csv 放到 netseeker/imports/ 后点「解析 pending.csv」。</td></tr>';
    return;
  }
  rows.forEach(r=>{
    const tr=document.createElement('tr');
    const res=Object.entries(r.resolved||{}).map(([k,v])=>`${k}: ${v}`).join(' · ');
    const raw=Object.entries(r.raw||{}).map(([k,v])=>`${k}=${v}`).join(' · ');
    tr.innerHTML=`<td>${r.line}</td>`+
      `<td>${res||'<span class="muted">—</span>'}</td>`+
      `<td>${impStatusBadge(r.status)}</td>`+
      `<td class="muted" style="font-size:12px">${esc(raw)}</td>`+
      `<td><button class="ok small imp-ok" data-line="${r.line}" ${r.status==='error'?'disabled':''}>确认</button> `+
      `<button class="danger small imp-no" data-line="${r.line}">驳回</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('.imp-ok').forEach(b=>b.onclick=async()=>{
    b.disabled=true;
    const res=await fetch('/api/import/row',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({line:+b.dataset.line,action:'accept'})});
    const d=await res.json().catch(()=>({}));
    if(!res.ok || d.status==='error'){ alert('确认失败：'+(d.message||res.status)); b.disabled=false; return; }
    loadImport();
  });
  tb.querySelectorAll('.imp-no').forEach(b=>b.onclick=async()=>{
    b.disabled=true;
    const res=await fetch('/api/import/row',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({line:+b.dataset.line,action:'reject'})});
    const d=await res.json().catch(()=>({}));
    if(!res.ok){ alert('驳回失败：'+(d.message||res.status)); b.disabled=false; return; }
    loadImport();
  });
}

$('#impRefresh').onclick=loadImport;
$('#impAcceptAll').onclick=async()=>{
  if(!confirm('确认全部「可导入」的候选（已存在的将跳过，不覆盖）？'))return;
  const r=await fetch('/api/import/bulk',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({action:'accept',only_ok:true})});
  const d=await r.json().catch(()=>({}));
  loadImport();
};
$('#impRejectAll').onclick=async()=>{
  if(!confirm('驳回全部候选？它们会流入 refuse.csv。'))return;
  await fetch('/api/import/bulk',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({action:'reject'})});
  loadImport();
};
