// 免费额度表

import { $, esc, entityMatches, ensureEntityId, openEditModal } from './common.js';

let _freeCache=[]; let _freeEditId=0; let _catOptions=[];

// 在 free.js 中渲染性状参数
function renderTraits(traits) {
    if (!traits || !traits.length) {
        return '<span class="muted">—</span>';
    }
    
    return traits.map(t => {
        return `<span class="trait-tag">
            <b>${esc(t.trait_name)}</b>: ${esc(t.parameter)}
            ${t.trait_description ? `<span class="trait-desc">(${t.trait_description})</span>` : ''}
        </span>`;
    }).join('');
}

// 加载类目列表到下拉框
async function loadCategoryOptions(){
  try{
    const r=await fetch('/api/categories'); const d=await r.json();
    _catOptions=d.categories||[];
  }catch(e){ _catOptions=[]; }
  const sel=$('#fcategory'); if(!sel)return;
  sel.innerHTML='<option value="">— 不选 —</option>';
  _catOptions.forEach(c=>{
    const opt=document.createElement('option');
    opt.value=c.id; opt.textContent=c.name;
    sel.appendChild(opt);
  });
}

export async function loadFree(){
  if(!_catOptions.length) await loadCategoryOptions();
  const r=await fetch('/api/free'); const d=await r.json();
  _freeCache=d.free||[]; renderFree(_freeCache);
}

function renderFree(list){
  const tb=$('#freeTable tbody'); tb.innerHTML='';
  $('#freeCount').textContent=list.length+' 条';
  list.forEach(o=>{
    const tr=document.createElement('tr');
    const link=o.url?`<a class="link" href="${/^https?:/.test(o.url)?o.url:'//'+o.url}" target="_blank">链接</a>`:'';
    const cat=o.category_name||'<span class="muted">—</span>';
    // 调用 renderTraits 函数
    const traits = renderTraits(o.traits);
    tr.innerHTML=`<td>${esc(o.name)}</td><td class="muted">${esc(o.entity)}</td>`+
      `<td>${cat}</td>`+
      `<td class="muted">${esc(o.free_note)}</td>`+
      `<td class="muted trait-col">${traits}</td>`+
      `<td>${link}</td>`+
      `<td><button class="ghost small f-edit" data-id="${o.id}">编辑</button> `+
      `<button class="danger small f-del" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  // 绑定编辑按钮事件
  tb.querySelectorAll('.f-edit').forEach(b => b.onclick = () => {
    const o = _freeCache.find(x => x.id == b.dataset.id);
    if (!o) return;
    
    const catOptions = _catOptions.map(c => {
      const selected = c.id == o.category_id ? 'selected' : '';
      return `<option value="${c.id}" ${selected}>${esc(c.name)}</option>`;
    }).join('');
    
    const bodyHtml = `
      <div class="row" style="margin-bottom:10px">
        <div class="grow"><label>产品名</label><input type="text" id="editFname" value="${esc(o.name)}" placeholder="如：智谱清言 GLM-4.7" /></div>
        <div style="width:180px"><label>所属实体</label><input type="text" id="editFprovider" value="${esc(o.entity)}" placeholder="如：智谱" list="entityList" /></div>
        <div style="width:200px"><label>类目</label><select id="editFcategory"><option value="">— 不选 —</option>${catOptions}</select></div>
      </div>
      <div class="row" style="margin-bottom:10px">
        <div class="grow"><label>免费说明 / 额度</label><input type="text" id="editFfreenote" value="${esc(o.free_note || '')}" placeholder="如：GLM-4.7-flash 免费调用" /></div>
        <div class="grow"><label>参考链接</label><input type="text" id="editFurl" value="${esc(o.url || '')}" placeholder="https://…" /></div>
      </div>
    `;
    
    openEditModal('✏️ 编辑免费产品', bodyHtml, async () => {
      const name = $('#editFname').value.trim();
      if (!name) throw new Error('请填写产品名');
      
      const eid = await ensureEntityId($('#editFprovider').value);
      const category_id = parseInt($('#editFcategory').value) || null;
      
      await fetch('/api/free', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: o.id,
          name,
          entity_id: eid,
          free_note: $('#editFfreenote').value,
          url: $('#editFurl').value,
          category_id
        })
      });
      
      loadFree();
    });
  });
  // 绑定删除按钮事件
  tb.querySelectorAll('.f-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('确认删除该免费产品？'))return;
    b.disabled=true;
    try{
      const r=await fetch('/api/free/'+b.dataset.id,{method:'DELETE'});
      if(!r.ok){const e=await r.json().catch(()=>{}); alert('删除失败：'+(e?.detail||r.statusText)); b.disabled=false; return;}
      loadFree();
    }catch(e){ alert('请求失败：'+e.message); b.disabled=false; }
  });
}

$('#freeSearch').oninput=(e)=>{
  const q=e.target.value.trim().toLowerCase();
  if(!q){renderFree(_freeCache);return;}
  renderFree(_freeCache.filter(o=>o.name.toLowerCase().includes(q)||entityMatches(o.entity,q)||o.free_note.toLowerCase().includes(q)||(o.category_name||'').toLowerCase().includes(q)));
};

function resetFreeForm(){
  _freeEditId=0;
  $('#fname').value='';$('#fprovider').value='';$('#fentity_id').value='';$('#ffreenote').value='';$('#furl').value='';
  $('#fcategory').value='';
  $('#freeFormTitle').textContent='➕ 新增免费产品';
  $('#freeCancel').style.display='none';
}
