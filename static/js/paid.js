// 付费价目表

import { $, esc, ensureEntityId, openEditModal } from './common.js';

let _paidCache=[]; let _paidEditId=0;

function tierRow(t){
  t=t||{label:'',price:'',note:''};
  const row=document.createElement('div'); row.className='tier-row';
  row.innerHTML=`<input type="text" class="t-label" placeholder="档位（如：连续包月）" value="${esc(t.label)}" style="width:30%" />`+
    `<input type="text" class="t-price" placeholder="价格（如：25元/月）" value="${esc(t.price)}" style="width:24%" />`+
    `<input type="text" class="t-note" placeholder="说明（可选）" value="${esc(t.note)}" style="width:38%" />`+
    `<button class="ghost small tier-del" type="button">✕</button>`;
  row.querySelector('.tier-del').onclick=()=>row.remove();
  return row;
}

export async function loadPaid(){
  const r=await fetch('/api/paid'); const d=await r.json();
  _paidCache=d.paid||[]; renderPaid(_paidCache);
}

function renderPaid(list){
  const tb=$('#paidTable tbody'); tb.innerHTML='';
  $('#paidCount').textContent=list.length+' 条';
  list.forEach(o=>{
    const tr=document.createElement('tr');
    const link=o.url?`<a class="link" href="${/^https?:/.test(o.url)?o.url:'//'+o.url}" target="_blank">链接</a>`:'';
    const tiers=(o.prices||[]).map(t=>`<div><b>${esc(t.label)}</b>：${esc(t.price)}${t.note?('（'+esc(t.note)+'）'):''}</div>`).join('')||'<span class="muted">—</span>';
    tr.innerHTML=`<td>${esc(o.name)}</td><td class="muted">${esc(o.entity)}</td>`+
      `<td class="muted" style="max-width:320px">${tiers}</td><td>${link}</td>`+
      `<td><button class="ghost small p-edit" data-id="${o.id}">编辑</button> `+
      `<button class="danger small p-del" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
  });
  // 绑定编辑按钮事件
  tb.querySelectorAll('.p-edit').forEach(b => b.onclick = () => {
    const o = _paidCache.find(x => x.id == b.dataset.id);
    if (!o) return;
    
    const tierRows = (o.prices || []).map((t, i) => `
      <div class="tier-row" style="display:flex;gap:8px;margin-bottom:6px">
        <input type="text" class="edit-t-label" value="${esc(t.label || '')}" placeholder="档位（如：连续包月）" style="flex:1" />
        <input type="text" class="edit-t-price" value="${esc(t.price || '')}" placeholder="价格（如：25元/月）" style="flex:1" />
        <input type="text" class="edit-t-note" value="${esc(t.note || '')}" placeholder="说明（可选）" style="flex:1" />
        <button class="ghost small edit-tier-del" type="button">✕</button>
      </div>
    `).join('') || `
      <div class="tier-row" style="display:flex;gap:8px;margin-bottom:6px">
        <input type="text" class="edit-t-label" placeholder="档位（如：连续包月）" style="flex:1" />
        <input type="text" class="edit-t-price" placeholder="价格（如：25元/月）" style="flex:1" />
        <input type="text" class="edit-t-note" placeholder="说明（可选）" style="flex:1" />
        <button class="ghost small edit-tier-del" type="button">✕</button>
      </div>
    `;
    
    const bodyHtml = `
      <div class="row" style="margin-bottom:10px">
        <div class="grow"><label>产品名</label><input type="text" id="editPname" value="${esc(o.name)}" placeholder="如：B站大会员" /></div>
        <div style="width:180px"><label>所属实体</label><input type="text" id="editPprovider" value="${esc(o.entity)}" placeholder="如：哔哩哔哩" list="entityList" /></div>
      </div>
      <div class="row" style="margin-bottom:10px">
        <div class="grow"><label>参考链接 / 价目出处</label><input type="text" id="editPurl" value="${esc(o.url || '')}" placeholder="https://…" /></div>
        <div class="grow"><label>备注</label><input type="text" id="editPnote" value="${esc(o.note || '')}" placeholder="可选" /></div>
      </div>
      <label>价目档位</label>
      <div id="editPaidTiers" style="margin:6px 0 4px">${tierRows}</div>
      <button class="ghost small" id="editPaidAddTier" type="button">＋ 添加一行价目</button>
    `;
    
    openEditModal('✏️ 编辑付费产品', bodyHtml, async () => {
      const name = $('#editPname').value.trim();
      if (!name) throw new Error('请填写产品名');
      
      const eid = await ensureEntityId($('#editPprovider').value);
      const prices = [...$('#editPaidTiers').querySelectorAll('.tier-row')].map(row => ({
        label: row.querySelector('.edit-t-label').value.trim(),
        price: row.querySelector('.edit-t-price').value.trim(),
        note: row.querySelector('.edit-t-note').value.trim(),
      }));
      
      await fetch('/api/paid', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: o.id,
          name,
          entity_id: eid,
          url: $('#editPurl').value,
          prices,
          note: $('#editPnote').value
        })
      });
      
      loadPaid();
    });
    
    // 绑定动态添加/删除价目行事件
    setTimeout(() => {
      $('#editPaidAddTier').onclick = () => {
        $('#editPaidTiers').innerHTML += `
          <div class="tier-row" style="display:flex;gap:8px;margin-bottom:6px">
            <input type="text" class="edit-t-label" placeholder="档位（如：连续包月）" style="flex:1" />
            <input type="text" class="edit-t-price" placeholder="价格（如：25元/月）" style="flex:1" />
            <input type="text" class="edit-t-note" placeholder="说明（可选）" style="flex:1" />
            <button class="ghost small edit-tier-del" type="button">✕</button>
          </div>
        `;
        document.querySelectorAll('.edit-tier-del').forEach(delBtn => {
          delBtn.onclick = () => delBtn.parentElement.remove();
        });
      };
      
      document.querySelectorAll('.edit-tier-del').forEach(delBtn => {
        delBtn.onclick = () => delBtn.parentElement.remove();
      });
    }, 10);
  });
  // 绑定删除按钮事件
  tb.querySelectorAll('.p-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('确认删除该付费产品？'))return;
    b.disabled=true;
    try{
      const r=await fetch('/api/paid/'+b.dataset.id,{method:'DELETE'});
      if(!r.ok){const e=await r.json().catch(()=>{}); alert('删除失败：'+(e?.detail||r.statusText)); b.disabled=false; return;}
      loadPaid();
    }catch(e){ alert('请求失败：'+e.message); b.disabled=false; }
  });
}

$('#paidSearch').oninput=(e)=>{
  const q=e.target.value.trim().toLowerCase();
  if(!q){renderPaid(_paidCache);return;}
  renderPaid(_paidCache.filter(o=>o.name.toLowerCase().includes(q)||entityMatches(o.entity,q)));
};

function resetPaidForm(){
  _paidEditId=0;
  $('#pname').value='';$('#pprovider').value='';$('#pentity_id').value='';$('#purl').value='';$('#pnote').value='';
  $('#paidTiers').innerHTML=''; $('#paidTiers').appendChild(tierRow());
  $('#paidFormTitle').textContent='➕ 新增付费产品';
  $('#paidCancel').style.display='none';
}
