// 关联表：实体性状关联 + 类目性状关联（两个子页）

import { $, esc } from './common.js';

let _ctCatCache=[];      // [{id,name,description}]
let _ctTraitCache=[];    // [{id,name,description}]
let _ctRelCache=[];      // [{id,category_id,trait_id,category_name,trait_name,trait_description}]
let _ctSelCat=0;

// 实体性状关联
let _etCache=[];         // [{id,entity_id,trait_id,metric,entity_name,trait_name}]
let _etEntityNames={};   // id -> 实体名

let _relSub='entity';    // 当前子页：entity | category

export async function loadCatTraits(){
  try{
    const [c,t,ctr,et,e]=await Promise.all([
      fetch('/api/categories').then(x=>x.json()).catch(()=>({categories:[]})),
      fetch('/api/traits').then(x=>x.json()).catch(()=>({traits:[]})),
      fetch('/api/category-traits').then(x=>x.json()).catch(()=>({category_traits:[]})),
      fetch('/api/entity-traits').then(x=>x.json()).catch(()=>({entity_traits:[]})),
      fetch('/api/entities').then(x=>x.json()).catch(()=>({entities:[]})),
    ]);
    _ctCatCache=(c.categories||[]).map(o=>({id:o.id,name:o.name,description:o.description||''}));
    _ctTraitCache=t.traits||[];
    _ctRelCache=ctr.category_traits||[];
    _etCache=et.entity_traits||[];
    _etEntityNames={}; (e.entities||[]).forEach(x=>_etEntityNames[x.id]=x.entity);
    if(!_ctSelCat && _ctCatCache.length) _ctSelCat=_ctCatCache[0].id;
    showRelSub(_relSub);
  }catch(e){}
}

// ---------- 子页切换 ----------
function showRelSub(sub){
  _relSub=sub;
  document.querySelectorAll('#relSubTabs button').forEach(b=>b.classList.toggle('active', b.dataset.sub===sub));
  ['entity','category'].forEach(s=>{
    const el=document.getElementById('sub-'+s);
    if(el) el.classList.toggle('hidden', s!==sub);
  });
  if(sub==='entity'){ refreshEtSelectors(); renderEntityTraits(); }
  else { $('#ctCat').value=_ctSelCat||''; refreshCtSelectors(); renderCtTraits(); }
}

// ---------- 子页①：实体性状关联 ----------
function renderEntityTraits(){
  const tb=$('#etTable tbody'); tb.innerHTML='';
  if(!_etCache.length){ tb.innerHTML='<tr><td colspan="4" class="muted">暂无关联。在上方选择「实体 ＋ 性状」并填写指标后添加。</td></tr>'; refreshEtSelectors(); return; }
  _etCache.forEach(rel=>{
    const tr=document.createElement('tr');
    const en=_etEntityNames[rel.entity_id]||'未知实体';
    tr.innerHTML=`<td>${esc(en)}</td><td>${esc(rel.trait_name)}</td>`+
      `<td><input class="et-metric" data-id="${rel.id}" value="${esc(rel.metric||'')}" style="width:200px" /></td>`+
      `<td><button class="danger small et-del" data-id="${rel.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('.et-metric').forEach(inp=>inp.onchange=async()=>{
    await fetch('/api/entity-traits/'+inp.dataset.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({metric:inp.value})});
    loadCatTraits();
  });
  tb.querySelectorAll('.et-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除该实体性状关联？'))return;
    await fetch('/api/entity-traits/'+b.dataset.id,{method:'DELETE'});
    loadCatTraits();
  });
  refreshEtSelectors();
}

function refreshEtSelectors(){
  const topts=_ctTraitCache.map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('');
  const eopts=Object.entries(_etEntityNames).map(([id,name])=>`<option value="${id}">${esc(name)}</option>`).join('');
  const te=$('#etTrait'), ee=$('#etEntity');
  if(te){ const v=te.value; te.innerHTML='<option value="">（选择性状）</option>'+topts; te.value=v; }
  if(ee){ const v=ee.value; ee.innerHTML='<option value="">（选择实体）</option>'+eopts; ee.value=v; }
}

$('#etAdd').onclick=async()=>{
  const eid=+$('#etEntity').value, tid=+$('#etTrait').value;
  if(!eid||!tid){alert('请选择实体与性状');return;}
  const r=await fetch('/api/entity-traits',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({entity_id:eid,trait_id:tid,metric:$('#etMetric').value})});
  if(!r.ok){const e=await r.json().catch(()=>({}));alert('添加失败：'+(e.detail||'未知错误'));return;}
  $('#etMetric').value='';
  loadCatTraits();
};

// 绑定子页切换
document.querySelectorAll('#relSubTabs button').forEach(b=>b.onclick=()=>showRelSub(b.dataset.sub));

// ---------- 子页②：类目性状关联（原关联表逻辑） ----------
function refreshCtSelectors(){
  const ce=$('#ctCat');
  if(ce){ const v=ce.value; ce.innerHTML='<option value="">（选择类目）</option>'+_ctCatCache.map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join(''); ce.value=v||_ctSelCat||''; }
  const te=$('#ctTrait');
  if(te){
    const used=new Set(_ctRelCache.filter(o=>o.category_id==_ctSelCat).map(o=>o.trait_id));
    te.innerHTML='<option value="">（选择性状）</option>'+_ctTraitCache.filter(x=>!used.has(x.id)).map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('');
  }
}

$('#ctCat').onchange=(e)=>{ _ctSelCat=+e.target.value; renderCtTraits(); };

function renderCtTraits() {
  const list = _ctRelCache.filter(o => o.category_id == _ctSelCat);
  $('#ctCount').textContent = list.length + ' 个性状';
  const tb = $('#ctTable tbody'); tb.innerHTML = '';
  if (!_ctSelCat) { tb.innerHTML = '<tr><td colspan="4" class="muted">请先选择上方类目。</td></tr>'; refreshCtSelectors(); return; }
  if (!list.length) { tb.innerHTML = '<tr><td colspan="4" class="muted">该类目尚未关联任何性状。在下方选择性状后「＋ 关联」。</td></tr>'; refreshCtSelectors(); return; }
  list.forEach(o => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td><b>${esc(o.trait_name)}</b></td>` +
      `<td class="muted">${esc(o.trait_description || '')}</td>` +
      `<td><input class="ct-range" data-id="${o.id}" value="${esc(o.metric_range || '')}" style="width:160px" placeholder="取值范围" /></td>` +
      `<td><button class="danger small ct-del" data-id="${o.id}">移除</button></td>`;
    tb.appendChild(tr);
  });
  tb.querySelectorAll('.ct-range').forEach(inp => inp.onchange = async () => {
    await fetch('/api/category-traits/' + inp.dataset.id, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ metric_range: inp.value }) });
    loadCatTraits();
  });
  tb.querySelectorAll('.ct-del').forEach(b => b.onclick = async () => {
    if (!confirm('移除该性状关联？')) return;
    await fetch('/api/category-traits/' + b.dataset.id, { method: 'DELETE' }); loadCatTraits();
  });
  refreshCtSelectors();
}

$('#ctAdd').onclick=async()=>{
  const cid=+($('#ctCat').value), tid=+($('#ctTrait').value);
  if(!cid||!tid){alert('请选择类目与性状');return;}
  const r=await fetch('/api/category-traits',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({category_id:cid,trait_id:tid})});
  if(!r.ok){const e=await r.json().catch(()=>({}));alert('关联失败：'+(e.detail||'未知错误'));return;}
  loadCatTraits();
};
