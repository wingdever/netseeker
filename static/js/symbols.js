// 符号表（id / name / description；name 允许重复）。复用通用 name+desc 模态框。
import { $, esc, openNameDescModal } from './common.js';

let _symbolCache = [];   // [{id, name, description}]

export async function loadSymbols() {
  try {
    const r = await fetch('/api/symbols').then(x => x.json()).catch(() => ({ symbols: [] }));
    _symbolCache = r.symbols || [];
    renderSymbols(_symbolCache);
  } catch (e) { /* 忽略渲染期异常 */ }
}

document.addEventListener('DOMContentLoaded', () => {
  const addBtn = $('#symbolAddBtn');
  if (addBtn) {
    addBtn.onclick = () => openNameDescModal({
      title: '➕ 新增符号',
      apiPath: '/api/symbols',
      onSave: loadSymbols,
    });
  }
});

function renderSymbols(list) {
  const tb = $('#symbolTable tbody');
  tb.innerHTML = '';
  $('#symbolCount').textContent = list.length + ' 个';
  list.forEach(o => {
    const tr = document.createElement('tr');
    tr.innerHTML =
      `<td><b>${esc(o.name)}</b></td>` +
      `<td class="muted">${esc(o.description || '')}</td>` +
      `<td><button class="ghost small symbol-edit" data-id="${o.id}">编辑</button> ` +
      `<button class="danger small symbol-del" data-id="${o.id}">删除</button></td>`;
    tb.appendChild(tr);
  });

  tb.querySelectorAll('.symbol-edit').forEach(b => b.onclick = () => {
    const o = _symbolCache.find(x => x.id == b.dataset.id);
    if (!o) return;
    openNameDescModal({
      title: '✏️ 编辑符号',
      name: o.name,
      description: o.description,
      editId: o.id,
      apiPath: '/api/symbols',
      onSave: loadSymbols,
    });
  });

  tb.querySelectorAll('.symbol-del').forEach(b => b.onclick = async () => {
    const o = _symbolCache.find(x => x.id == b.dataset.id);
    if (!confirm('删除符号「' + (o ? o.name : b.dataset.id) + '」？此操作不可撤销。')) return;
    await fetch('/api/symbols/' + b.dataset.id, { method: 'DELETE' });
    loadSymbols();
  });
}

$('#symbolSearch').oninput = (e) => {
  const q = e.target.value.trim().toLowerCase();
  if (!q) { renderSymbols(_symbolCache); return; }
  renderSymbols(_symbolCache.filter(o =>
    o.name.toLowerCase().includes(q) || (o.description || '').toLowerCase().includes(q)
  ));
};
