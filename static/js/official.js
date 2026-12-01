// 官网登记表（实体主表）+ 待确认队列 + 子产品模态

import { $, esc, store } from './common.js';

let _offCache=[];
let _offExpanded=new Set();

export async function loadOfficial(){
  const r=await fetch('/api/official'); const d=await r.json();
  _offCache=d.official_sites||[];
  renderOfficial(_offCache);
}

function renderOfficial(list){
  const tb=$('#offTable tbody'); tb.innerHTML='';
  $('#offCount').textContent=list.length+' 条';
  list.forEach(o=>{
    const subs=o.subs||[];
    // 实体主行
    const tr=document.createElement('tr');
    const chev=_offExpanded.has(o.entity)?'▾':'▸';
    tr.innerHTML=`<td><span class="toggle" data-t="${encodeURIComponent(o.entity)}">${chev}</span>${o.entity}`+
      `<div style="margin-top:4px"><button class="ghost small add-sub" data-e="${encodeURIComponent(o.entity)}">＋子产品</button></div></td>`+
      `<td class="muted">${(o.domains||[]).join(', ')}</td>`+
      `<td class="muted">${o.note||''}</td>`+
      `<td class="muted">${o.org||''}</td>`+
      `<td class="muted" style="max-width:280px">${o.intro||''}</td>`+
      `<td><button class="danger small del-entity" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
    // 子产品行
    if(_offExpanded.has(o.entity)){
      subs.forEach(s=>{
        const sr=document.createElement('tr'); sr.className='sub-row';
        const nameCell=s.url?`<a class="link" href="${s.url}" target="_blank">${s.name}</a>`:s.name;
        sr.innerHTML=`<td></td>`+
          `<td colspan="4" style="padding-left:30px"><span class="kind-badge">${s.kind||'产品'}</span>${nameCell}`+
          `<span class="muted">${s.intro?(' · '+s.intro):''}</span></td>`+
          `<td><button class="danger small del-sub" data-id="${s.id}">删除</button></td>`;
        tb.appendChild(sr);
      });
    }
  });
  // 事件绑定
  tb.querySelectorAll('.toggle').forEach(el=>el.onclick=()=>{
    const e=decodeURIComponent(el.dataset.t);
    if(_offExpanded.has(e))_offExpanded.delete(e); else _offExpanded.add(e);
    renderOfficial(_offCache);
  });
  tb.querySelectorAll('.add-sub').forEach(b=>b.onclick=()=>openSubModal(decodeURIComponent(b.dataset.e)));
  tb.querySelectorAll('.del-sub').forEach(b=>b.onclick=async()=>{
    if(!confirm('确认删除该子产品？'))return;
    b.disabled=true;
    try{
      const r=await fetch('/api/official/subs/'+b.dataset.id,{method:'DELETE'});
      if(!r.ok){const e=await r.json().catch(()=>{}); alert('删除失败：'+(e?.detail||r.statusText)); b.disabled=false; return;}
      loadOfficial();
    }catch(e){ alert('请求失败：'+e.message); b.disabled=false; }
  });
  tb.querySelectorAll('.del-entity').forEach(b=>b.onclick=async()=>{
    if(!confirm('确认删除该实体？将同时删除其全部子产品、额度、价目等关联记录，不可恢复！'))return;
    b.disabled=true;
    try{
      const r=await fetch('/api/official/'+b.dataset.id,{method:'DELETE'});
      if(!r.ok){const e=await r.json().catch(()=>{}); alert('删除失败：'+(e?.detail||r.statusText)); b.disabled=false; return;}
      loadOfficial();
    }catch(e){ alert('请求失败：'+e.message); b.disabled=false; }
  });
}

$('#offSearch').oninput=(e)=>{
  const q=e.target.value.trim().toLowerCase();
  if(!q){renderOfficial(_offCache);return;}
  renderOfficial(_offCache.filter(o=>{
    if(o.entity.toLowerCase().includes(q) || (o.domains||[]).join(',').toLowerCase().includes(q)) return true;
    if((store.entityAliases[o.entity]||[]).some(a=>a.toLowerCase().includes(q))) return true;
    return (o.subs||[]).some(s=>s.name.toLowerCase().includes(q) || (s.intro||'').toLowerCase().includes(q));
  }));
};

/* ---------------- 待确认队列 ---------------- */
export async function loadPending(){
  const r=await fetch('/api/official/pending'); const d=await r.json();
  renderPending(d.pending||[], d.count||0);
}

function renderPending(list, count){
  const badge=$('#navPendingBadge');
  if(count>0){badge.textContent=count;badge.classList.remove('hidden');}
  else{badge.classList.add('hidden');}
  const panel=$('#pendingPanel'), box=$('#pendList');
  $('#pendCount').textContent=count+' 条';
  if(!list.length){panel.classList.add('hidden');box.innerHTML='';return;}
  panel.classList.remove('hidden');
  box.innerHTML='';
  list.forEach(p=>{
    const item=document.createElement('div'); item.className='pend-item';
    let ttl,meta;
    if(p.ptype==='sub'){
      const link=p.url?`<a class="link" href="${/^https?:/.test(p.url)?p.url:'//'+p.url}" target="_blank">${esc(p.url)}</a>`:'';
      ttl=`<span class="ptype-badge pt-sub">子产品</span>${esc(p.entity)} › ${esc(p.name)} <span class="kind-badge">${esc(p.kind||'产品')}</span>`;
      meta=`${link}${p.intro?(' · '+esc(p.intro)):''}`;
    }else{
      ttl=`<span class="ptype-badge pt-site">新实体</span>${esc(p.entity)}${p.note?(' <span class="kind-badge">'+esc(p.note)+'</span>'):''}`;
      const doms=(p.domains||[]).map(x=>`<span class="tag">${esc(x)}</span>`).join('');
      meta=`${doms}${p.org?('<div>所属 / 资本：'+esc(p.org)+'</div>'):''}${p.intro?('<div>'+esc(p.intro)+'</div>'):''}`;
    }
    item.innerHTML=`<div class="body"><div class="ttl">${ttl}</div><div class="meta">${meta}</div>`+
      `${p.source?('<div class="src">来源：'+esc(p.source)+'</div>'):''}</div>`+
      `<div class="acts"><button class="ok small" data-ok="${p.id}">确认</button>`+
      `<button class="danger small" data-no="${p.id}">驳回</button></div>`;
    box.appendChild(item);
  });
  box.querySelectorAll('button[data-ok]').forEach(b=>b.onclick=async()=>{
    b.disabled=true;
    await fetch('/api/official/pending/'+b.dataset.ok+'/approve',{method:'POST'});
    await loadPending(); await loadOfficial();
  });
  box.querySelectorAll('button[data-no]').forEach(b=>b.onclick=async()=>{
    b.disabled=true;
    await fetch('/api/official/pending/'+b.dataset.no+'/reject',{method:'POST'});
    await loadPending();
  });
}

/* ---------------- 子产品添加模态框 ---------------- */
function openSubModal(entity){
  const eid=store.entityMap[entity];
  if(eid==null){alert('实体不存在，请先在官网登记表创建');return;}
  $('#smEntity').value=entity;
  $('#smEntityId').value=eid;
  $('#smName').value='';$('#smUrl').value='';$('#smKind').value='产品';$('#smIntro').value='';
  $('#subModal').classList.remove('hidden');
  $('#smName').focus();
}
function closeSubModal(){$('#subModal').classList.add('hidden');}
$('#smCancel').onclick=closeSubModal;
$('#subModal').onclick=(e)=>{ if(e.target.id==='subModal') closeSubModal(); };
$('#smSave').onclick=async()=>{
  const entity=$('#smEntity').value.trim();
  const entity_id=+$('#smEntityId').value;
  const name=$('#smName').value.trim();
  if(!entity_id||!name){alert('请填写名称');return;}
  await fetch('/api/official/subs',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({entity_id,name,url:$('#smUrl').value,intro:$('#smIntro').value,kind:$('#smKind').value})});
  closeSubModal();
  _offExpanded.add(entity);
  loadOfficial();
};
$('#saveOff').onclick=async()=>{
  const entity=$('#oentity').value.trim();
  const domains=$('#odomains').value.split(',').map(s=>s.trim()).filter(Boolean);
  if(!entity||!domains.length){alert('请填写实体和至少一个域名');return;}
  await fetch('/api/official',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({entity,domains,note:$('#onote').value,org:$('#oorg').value,intro:$('#ointro').value})});
  $('#oentity').value='';$('#odomains').value='';$('#onote').value='';$('#oorg').value='';$('#ointro').value='';
  loadOfficial();
};
