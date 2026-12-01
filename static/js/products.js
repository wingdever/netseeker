// 产品表（聚合 free + paid，按实体）

import { $, esc } from './common.js';

let _prodFree=[], _prodPaid=[];

export async function loadProducts(){
  try{
    const [fr,pr]=await Promise.all([fetch('/api/free'),fetch('/api/paid')]);
    const fd=await fr.json(), pd=await pr.json();
    _prodFree=fd.free||[]; _prodPaid=pd.paid||[];
    renderProducts(_prodFree,_prodPaid);
  }catch(e){}
}

function renderProducts(free,paid){
  const map={};
  const push=(arr,type)=>arr.forEach(o=>{
    const e=o.entity||'(未指定)';
    if(!map[e]) map[e]={free:[],paid:[]};
    map[e][type].push(o);
  });
  push(free,'free'); push(paid,'paid');
  const ents=Object.keys(map).sort();
  const q=($('#prodSearch').value||'').trim().toLowerCase();
  const f=q?ents.filter(e=>e.toLowerCase().includes(q)||map[e].free.some(o=>o.name.toLowerCase().includes(q))||map[e].paid.some(o=>o.name.toLowerCase().includes(q))):ents;
  $('#prodCount').textContent=f.length+' 个实体';
  const tb=$('#prodTable tbody'); tb.innerHTML='';
  if(!f.length){ tb.innerHTML='<tr><td colspan="3" class="muted">无数据</td></tr>'; return; }
  f.forEach(e=>{
    const g=map[e];
    const fl=g.free.map(o=>`<div>${esc(o.name)}${o.free_note?(' · '+esc(o.free_note)):''}</div>`).join('')||'<span class="muted">—</span>';
    const pl=g.paid.map(o=>{
      const tiers=(o.prices||[]).map(t=>esc(t.label)+'：'+esc(t.price)).join(' / ');
      return `<div>${esc(o.name)}${tiers?(' · '+tiers):''}</div>`;
    }).join('')||'<span class="muted">—</span>';
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${esc(e)}</td><td class="muted">${fl}</td><td class="muted">${pl}</td>`;
    tb.appendChild(tr);
  });
}

$('#prodSearch').addEventListener('input', ()=>renderProducts(_prodFree,_prodPaid));
