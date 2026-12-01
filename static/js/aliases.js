// 实体别名
import { $, esc, store, ensureEntityId } from './common.js';

export async function loadAliases(){
  try{
    const [a, e]=await Promise.all([
      fetch('/api/aliases').then(x=>x.json()).catch(()=>({aliases:[]})),
      fetch('/api/entities').then(x=>x.json()).catch(()=>({entities:[]})),
    ]);
    
    // 更新实体名称映射
    store.aliasToEntity={}; 
    store.entityAliases={};
    (a.aliases||[]).forEach(alias=>{
      store.aliasToEntity[alias.alias]=alias.entity;
      (store.entityAliases[alias.entity]=store.entityAliases[alias.entity]||[]).push(alias.alias);
    });
    
    // 更新实体列表
    store.entityList=(e.entities||[]);
    store.entityMap={};
    store.entityList.forEach(entity=>{ 
      store.entityMap[entity.name]=entity.id; 
    });
    
    renderAliases(a.aliases||[]);
  }catch(e){}
}

function renderAliases(list){
  const tb=$('#aliasTable tbody'); tb.innerHTML='';
  if(!list.length){
    tb.innerHTML='<tr><td colspan="3" class="muted">暂无别名，先添加一条吧。</td></tr>';
    return;
  }
  list.forEach(a=>{
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${esc(a.entity)}</td><td class="muted">${esc(a.alias)}</td>`+
      `<td><button class="danger small a-del" data-eid="${a.entity_id}" data-a="${encodeURIComponent(a.alias)}">删除</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('.a-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除别名「'+decodeURIComponent(b.dataset.a)+'」？'))return;
    await fetch('/api/aliases?entity_id='+b.dataset.eid+'&alias='+b.dataset.a,{method:'DELETE'});
    loadAliases();
  });
}

$('#aliasAdd').onclick=async()=>{
  const entity=$('#aEntity').value.trim();
  const alias=$('#aAlias').value.trim();
  if(!entity||!alias){alert('请填写规范实体名与别名');return;}
  if(entity===alias){alert('别名不能与规范名相同');return;}
  let eid;
  try{ eid=await ensureEntityId(entity); }catch(err){ alert(err.message); return; }
  const r=await fetch('/api/aliases',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({entity_id:eid,alias})});
  if(!r.ok){const e=await r.json().catch(()=>({}));alert(e.detail||'添加失败');return;}
  $('#aAlias').value='';
  loadAliases();
};
