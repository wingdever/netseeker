// 性状表（仅性状定义；实体/类目性状关联已迁入「关联表」）

import { $, esc, openNameDescModal } from './common.js';

let _traitCache=[];        // [{id,name,description}]
let _traitRelCnt={};      // trait_id -> 实体关联数（列表“实体关联数”列）
let _traitNames={};        // id -> name

export async function loadTraits(){
  try{
    const [t,r]=await Promise.all([
      fetch('/api/traits').then(x=>x.json()).catch(()=>({traits:[]})),
      fetch('/api/entity-traits').then(x=>x.json()).catch(()=>({entity_traits:[]})),
    ]);
    _traitCache=t.traits||[];
    _traitNames={}; _traitCache.forEach(x=>_traitNames[x.id]=x.name);
    const cnt={}; (r.entity_traits||[]).forEach(o=>{ if(o.trait_id) cnt[o.trait_id]=(cnt[o.trait_id]||0)+1; });
    _traitRelCnt=cnt;
    renderTraits(_traitCache);
  }catch(e){}
}

document.addEventListener('DOMContentLoaded', () => {
  const addBtn = $('#traitAddBtn');
  if (addBtn) {
    addBtn.onclick = () => openNameDescModal({
      title: '➕ 新增性状',
      apiPath: '/api/traits',
      onSave: loadTraits
    });
  }
});

function renderTraits(list){
  const tb=$('#traitTable tbody'); tb.innerHTML='';
  $('#traitCount').textContent=list.length+' 个';
  list.forEach(o=>{
    const rel=_traitRelCnt[o.id]||0;
    const tr=document.createElement('tr');
    tr.innerHTML=`<td><b>${esc(o.name)}</b></td>`+
      `<td class="muted">${esc(o.description||'')}</td>`+
      `<td>${(rel?('<span class="count-pill">'+rel+' 项</span>'):'<span class="muted">—</span>')}</td>`+
      `<td><button class="ghost small trait-edit" data-id="${o.id}">编辑</button> `+
      `<button class="danger small trait-del" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
  });

  tb.querySelectorAll('.trait-edit').forEach(b => b.onclick = () => {
    const o = _traitCache.find(x => x.id == b.dataset.id);
    if (!o) return;
    openNameDescModal({
      title: '✏️ 编辑性状',
      name: o.name,
      description: o.description,
      editId: o.id,
      apiPath: '/api/traits',
      onSave: loadTraits
    });
  });

  tb.querySelectorAll('.trait-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除性状「'+(_traitNames[b.dataset.id]||b.dataset.id)+'」？\n会同时解除所有实体对该性状的关联。'))return;
    await fetch('/api/traits/'+b.dataset.id,{method:'DELETE'}); loadTraits();
  });
}

$('#traitSearch').oninput=(e)=>{
  const q=e.target.value.trim().toLowerCase();
  if(!q){renderTraits(_traitCache);return;}
  renderTraits(_traitCache.filter(o=>o.name.toLowerCase().includes(q)||(o.description||'').toLowerCase().includes(q)));
};
