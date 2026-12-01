// 类目表

import { $, esc, openNameDescModal } from './common.js';

let _catCache=[];            // [{id,name,description,parent_ids,child_ids}]
let _catRelCache=[];        // [{id,parent_id,child_id,relation_type,parent_name,child_name}]
let _catNames={};           // id -> name
let _catBindCnt={};         // id -> 绑定数量（实体+免费+付费）

export async function loadCategories(){
  try{
    const [c,r,e,f,p]=await Promise.all([
      fetch('/api/categories').then(x=>x.json()).catch(()=>({categories:[]})),
      fetch('/api/category-relations').then(x=>x.json()).catch(()=>({relations:[]})),
      fetch('/api/entities').then(x=>x.json()).catch(()=>({entities:[]})),
      fetch('/api/free').then(x=>x.json()).catch(()=>({free:[]})),
      fetch('/api/paid').then(x=>x.json()).catch(()=>({paid:[]})),
    ]);
    _catCache=c.categories||[];
    _catRelCache=r.relations||[];
    _catNames={}; _catCache.forEach(x=>_catNames[x.id]=x.name);
    const cnt={}; const bump=id=>{ if(id) cnt[id]=(cnt[id]||0)+1; };
    (e.entities||[]).forEach(o=>bump(o.category_id));
    (f.free||[]).forEach(o=>bump(o.category_id));
    (p.paid||[]).forEach(o=>bump(o.category_id));
    _catBindCnt=cnt;
    renderCategories(_catCache);
    renderCatRels();
  }catch(e){}
}

function renderCatTraits(traits){
  if(!traits||!traits.length) return '<span class="muted">—</span>';
  return traits.map(t=>{
    const val = t.metric_range ? `: ${esc(t.metric_range)}` : '';
    return `<span class="trait-tag"><b>${esc(t.trait_name)}</b>${val}</span>`;
  }).join(' ');
}

function renderCategories(list){
  const tb=$('#catTable tbody'); tb.innerHTML='';
  $('#catCount').textContent=list.length+' 个';
  list.forEach(o=>{
    const parents=(o.parent_ids||[]).map(id=>_catNames[id]||('#'+id)).join('、');
    const children=(o.child_ids||[]).map(id=>_catNames[id]||('#'+id)).join('、');
    const bind=_catBindCnt[o.id]||0;
    const tr=document.createElement('tr');
    tr.innerHTML=`<td><b>${esc(o.name)}</b></td>`+
      `<td class="muted">${esc(o.description||'')}</td>`+
      `<td class="muted">${parents||'—'}</td>`+
      `<td class="muted">${children||'—'}</td>`+
      `<td>${(bind?('<span class="count-pill">'+bind+' 项</span>'):'<span class="muted">—</span>')}</td>`+
      `<td class="trait-col">${renderCatTraits(o.traits)}</td>`+
      `<td><button class="ghost small cat-edit" data-id="${o.id}">编辑</button> `+
      `<button class="danger small cat-del" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  
  // 绑定编辑按钮事件
  tb.querySelectorAll('.cat-edit').forEach(b => b.onclick = () => {
    const o = _catCache.find(x => x.id == b.dataset.id);
    if (!o) return;
    
    openNameDescModal({
        title: '✏️ 编辑类目',
        name: o.name,
        description: o.description,
        editId: o.id,
        apiPath: '/api/categories',
        onSave: loadCategories
    });
  });
  
  // 绑定删除按钮事件
  tb.querySelectorAll('.cat-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除类目「'+(_catNames[b.dataset.id]||b.dataset.id)+'」？\n会同时解除其上的继承关系，并把绑定的实体/产品置空。'))return;
    await fetch('/api/categories/'+b.dataset.id,{method:'DELETE'}); loadCategories();
  });
  refreshCatSelectors();
}

function refreshCatSelectors(){
  const opts=_catCache.map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('');
  const pe=$('#catParent'), ce=$('#catChild');
  if(pe){ const v=pe.value; pe.innerHTML='<option value="">（选择父类目）</option>'+opts; pe.value=v; }
  if(ce){ const v=ce.value; ce.innerHTML='<option value="">（选择子类目）</option>'+opts; ce.value=v; }
}

$('#catSearch').oninput=(e)=>{
  const q=e.target.value.trim().toLowerCase();
  if(!q){renderCategories(_catCache);return;}
  renderCategories(_catCache.filter(o=>o.name.toLowerCase().includes(q)||(o.description||'').toLowerCase().includes(q)));
};

// 绑定新增按钮事件
document.addEventListener('DOMContentLoaded', () => {
  const addBtn = $('#catAddBtn');
  if (addBtn) {
    addBtn.onclick = () => openNameDescModal({
        title: '➕ 新增类目',
        apiPath: '/api/categories',
        onSave: loadCategories
    });
  }
});

/* ----- 继承关系 ----- */
function renderCatRels(){
  const tb=$('#catRelTable tbody'); tb.innerHTML='';
  if(!_catRelCache.length){ tb.innerHTML='<tr><td colspan="3" class="muted">暂无继承关系。在上方选择「父类目 → 子类目」后添加。</td></tr>'; return; }
  _catRelCache.forEach(rel=>{
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${esc(rel.parent_name)}</td><td>${esc(rel.child_name)}</td>`+
      `<td><button class="danger small rel-del" data-id="${rel.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('.rel-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除该继承关系？'))return;
    await fetch('/api/category-relations/'+b.dataset.id,{method:'DELETE'}); loadCategories();
  });
  refreshCatSelectors();
}

$('#catAddRel').onclick=async()=>{
  const pid=+$('#catParent').value, cid=+$('#catChild').value;
  if(!pid||!cid){alert('请选择父类目与子类目');return;}
  if(pid===cid){alert('父类目与子类目不能相同');return;}
  const r=await fetch('/api/category-relations',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({parent_id:pid,child_id:cid,relation_type:'inherit'})});
  if(!r.ok){const e=await r.json().catch(()=>({}));alert('添加失败：'+(e.detail||'未知错误'));return;}
  loadCategories();
};