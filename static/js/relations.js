// 关系表

import { $, esc, openNameDescModal } from './common.js';

let _relationCache=[];        // [{id,name,description,category_ids}]
let _relationRelCache=[];     // [{id,entity_id,relationship_id,to_entity_id,entity_name,relationship_name,to_entity_name}]
let _relationNames={};        // id -> name
let _entityNames={};          // id -> entity 名
let _categoryNames={};        // id -> category 名
let _relationRelCnt={};       // relation_id -> 关联数

export async function loadRelations(){
  try{
    const [r,er,e,cats]=await Promise.all([
      fetch('/api/relations').then(x=>x.json()).catch(()=>({relations:[]})),
      fetch('/api/entity-relations').then(x=>x.json()).catch(()=>({entity_relations:[]})),
      fetch('/api/entities').then(x=>x.json()).catch(()=>({entities:[]})),
      fetch('/api/categories').then(x=>x.json()).catch(()=>({categories:[]})),
    ]);
    _relationCache=r.relations||[];
    _relationRelCache=er.entity_relations||[];
    _relationNames={}; _relationCache.forEach(x=>_relationNames[x.id]=x.name);
    _entityNames={}; (e.entities||[]).forEach(x=>_entityNames[x.id]=x.name);
    _categoryNames={}; (cats.categories||[]).forEach(x=>_categoryNames[x.id]=x.name);
    const cnt={}; _relationRelCache.forEach(o=>{ if(o.relationship_id) cnt[o.relationship_id]=(cnt[o.relationship_id]||0)+1; });
    _relationRelCnt=cnt;
    renderRelations(_relationCache);
    renderEntityRelations();
  }catch(e){}
}

function renderRelations(list){
  const tb=$('#relationTable tbody'); tb.innerHTML='';
  $('#relationCount').textContent=list.length+' 个';
  list.forEach(o=>{
    const rel=_relationRelCnt[o.id]||0;
    const categoryNames = o.category_ids 
      ? o.category_ids.map(cid => _categoryNames[cid] || '').filter(Boolean)
      : [];
    
    const tr=document.createElement('tr');
    tr.innerHTML=`<td><b>${esc(o.name)}</b></td>`+
      `<td class="muted">${esc(o.description||'')}</td>`+
      `<td>
          ${categoryNames.length 
            ? categoryNames.map(cn => `<span class="count-pill">${esc(cn)}</span>`).join(' ')
            : '<span class="muted">—</span>'
          }
      </td>`+
      `<td>${(rel?('<span class="count-pill">'+rel+' 项</span>'):'<span class="muted">—</span>')}</td>`+
      `<td><button class="ghost small relation-edit" data-id="${o.id}">编辑</button> `+
      `<button class="danger small relation-del" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  
  // 绑定编辑按钮事件
  tb.querySelectorAll('.relation-edit').forEach(b => b.onclick = () => {
    const o = _relationCache.find(x => x.id == b.dataset.id);
    if (!o) return;
    
    openNameDescModal({
        title: '✏️ 编辑关系',
        name: o.name,
        description: o.description,
        editId: o.id,
        apiPath: '/api/relations',
        onSave: loadRelations
    });
  });
  
  // 绑定删除按钮事件
  tb.querySelectorAll('.relation-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除关系「'+(_relationNames[b.dataset.id]||b.dataset.id)+'」？\n会同时解除所有基于此关系的实体关联。'))return;
    await fetch('/api/relations/'+b.dataset.id,{method:'DELETE'}); loadRelations();
  });
  
  refreshRelationSelectors();
}

function refreshRelationSelectors(){
    const ropts=_relationCache.map(r=>`<option value="${r.id}">${esc(r.name)}</option>`).join('');
    const eopts=Object.entries(_entityNames).map(([id, name])=>
        `<option value="${id}">${esc(name)}</option>`
    ).join('');
    
    const re=$('#erRelation'), ee=$('#erEntity'), te=$('#erToEntity');
    if(re){ 
        const v=re.value; 
        re.innerHTML='<option value="">（关系类型）</option>'+ropts; 
        re.value=v; 
    }
    if(ee){ 
        const v=ee.value; 
        ee.innerHTML='<option value="">（源实体）</option>'+eopts; 
        ee.value=v; 
    }
    if(te){ 
        const v=te.value; 
        te.innerHTML='<option value="">（目标实体）</option>'+eopts; 
        te.value=v; 
    }
}

$('#relationSearch').oninput=(e)=>{
  const q=e.target.value.trim().toLowerCase();
  if(!q){renderRelations(_relationCache);return;}
  renderRelations(_relationCache.filter(o=>o.name.toLowerCase().includes(q)||(o.description||'').toLowerCase().includes(q)));
};

// 绑定新增按钮事件
document.addEventListener('DOMContentLoaded', () => {
  const addBtn = $('#relationAddBtn');
  if (addBtn) {
    addBtn.onclick = () => openNameDescModal({
        title: '➕ 新增关系',
        apiPath: '/api/relations',
        onSave: loadRelations
    });
  }
});

/* ----- 实体关联 ----- */
function renderEntityRelations() {
    const tb = $('#erTable tbody'); 
    tb.innerHTML = '';
    
    if (!_relationRelCache.length) { 
        tb.innerHTML = '<tr><td colspan="4" class="muted">暂无关联。在上方选择「源实体 ＋ 关系 ＋ 目标实体」后添加。</td></tr>'; 
        refreshRelationSelectors(); 
        return; 
    }
    
    _relationRelCache.forEach(rel => {
        const tr = document.createElement('tr');
        
        const entityName = _entityNames[rel.entity_id] || '未知实体';
        const toEntityName = _entityNames[rel.to_entity_id] || '未知实体';
        
        tr.innerHTML = `
            <td>${esc(entityName)}</td>
            <td>${esc(rel.relationship_name)}</td>
            <td>${esc(toEntityName)}</td>
            <td><button class="danger small er-del" data-id="${rel.id}">删除</button></td>
        `;
        tb.appendChild(tr);
    });
    
    tb.querySelectorAll('.er-del').forEach(b => b.onclick = async () => {
        if (!confirm('删除该实体关联？')) return;
        await fetch('/api/entity-relations/' + b.dataset.id, { method: 'DELETE' });
        loadRelations();
    });
    
    refreshRelationSelectors();
}

$('#erAdd').onclick=async()=>{
  const eid=+$('#erEntity').value, rid=+$('#erRelation').value, teid=+$('#erToEntity').value;
  if(!eid||!rid||!teid){alert('请选择源实体、关系类型和目标实体');return;}
  if(eid===teid){alert('源实体和目标实体不能相同');return;}
  const r=await fetch('/api/entity-relations',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({entity_id:eid,relationship_id:rid,to_entity_id:teid})});
  if(!r.ok){const e=await r.json().catch(()=>({}));alert('添加失败：'+(e.detail||'未知错误'));return;}
  loadRelations();
};