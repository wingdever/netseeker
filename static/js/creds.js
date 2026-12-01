// 凭证管理（凭证库）

import { $ } from './common.js';

export async function loadCreds(){
  const r=await fetch('/api/credentials'); const d=await r.json();
  const tb=$('#credTable tbody'); tb.innerHTML='';
  d.credentials.forEach(c=>{
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${c.domain}</td><td class="muted">${c.note||''}</td>`+
      `<td><button class="danger small" data-d="${c.domain}">删除</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('button.danger').forEach(b=>b.onclick=async()=>{
    if(!confirm('确认删除该凭证？'))return;
    b.disabled=true;
    try{
      const r=await fetch('/api/credentials/'+b.dataset.d,{method:'DELETE'});
      if(!r.ok){const e=await r.json().catch(()=>{}); alert('删除失败：'+(e?.detail||r.statusText)); b.disabled=false; return;}
      loadCreds();
    }catch(e){ alert('请求失败：'+e.message); b.disabled=false; }
  });
}

$('#saveCred').onclick=async()=>{
  const domain=$('#cdomain').value.trim().toLowerCase();
  let cookies={},headers={};
  try{cookies=JSON.parse($('#ccookies').value||'{}');}catch(e){alert('Cookies 不是合法 JSON');return;}
  try{headers=JSON.parse($('#cheaders').value||'{}');}catch(e){alert('Headers 不是合法 JSON');return;}
  if(!domain){alert('请填写域名');return;}
  await fetch('/api/credentials',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({domain,cookies,headers,note:$('#cnote').value})});
  $('#cdomain').value='';$('#ccookies').value='';$('#cheaders').value='';$('#cnote').value='';
  loadCreds();
};
