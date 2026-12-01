// API Keys 管理（apikeys 表）

import { $, esc, store, ensureEntityId } from './common.js';

export async function loadApiKeys(){
  const r=await fetch('/api/apikeys'); const d=await r.json();
  const list=d.apikeys||[];
  const tb=$('#akTable tbody');
  tb.innerHTML='';
  $('#akCount').textContent=list.length+' 条';
  list.forEach(a=>{
    const tr=document.createElement('tr');
    const keyPreview=esc((a.key||'').slice(0,16))+'…';
    tr.innerHTML=`<td>${esc(a.provider_name||'')}</td>`+
      `<td class="muted" style="font-family:monospace">${keyPreview}</td>`+
      `<td><button class="danger small" data-id="${a.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('button.danger').forEach(b=>b.onclick=async()=>{
    if(!confirm('确认删除该 API Key？'))return;
    b.disabled=true;
    try{
      const r=await fetch('/api/apikeys/'+b.dataset.id,{method:'DELETE'});
      if(!r.ok){const e=await r.json().catch(()=>{}); alert('删除失败：'+(e?.detail||r.statusText)); b.disabled=false; return;}
      loadApiKeys();
    }catch(e){ alert('请求失败：'+e.message); b.disabled=false; }
  });
}

$('#akSave').onclick=async()=>{
  const providerName=$('#akProvider').value.trim();
  const key=$('#akKey').value.trim();
  if(!providerName){alert('请选择/填写厂商实体');return;}
  if(!key){alert('请填写 API Key');return;}
  let providerId;
  try{ providerId=await ensureEntityId(providerName); }
  catch(e){ alert(e.message); return; }
  const r=await fetch('/api/apikeys',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({provider_id:providerId,key})});
  if(!r.ok){const e=await r.json();alert(e.detail||'保存失败');return;}
  $('#akProvider').value='';$('#akKey').value='';
  loadApiKeys();
};
