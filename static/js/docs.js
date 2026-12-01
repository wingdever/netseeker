// 文档库视图：列表 + 详情 + 关联结构化实体/类目
import { $ } from './common.js';

let _docs = [];
let _sel = null;
let _entities = [];
let _categories = [];

export function loadDocs(){
  // 选项（实体 / 类目）供改绑下拉框使用
  fetch('/api/entities').then(r => r.json()).then(d => { _entities = d.entities || []; }).catch(() => {});
  fetch('/api/categories').then(r => r.json()).then(d => { _categories = d.categories || []; }).catch(() => {});
  fetch('/api/docs').then(r => r.json()).then(d => {
    _docs = d.documents || [];
    $('#docCount').textContent = _docs.length + ' 篇';
    renderList();
  }).catch(() => {});
  const sb = $('#docSearch');
  if (sb) sb.oninput = e => renderList(e.target.value);
}

function esc(s){
  return (s || '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

function kindBadge(k){
  if (k === 'official')
    return '<span class="badge" style="background:rgba(78,161,255,.15);color:var(--accent)">官网</span>';
  return '<span class="badge" style="background:rgba(120,120,120,.15);color:var(--muted)">第三方</span>';
}

function renderList(filter=''){
  const f = (filter || '').trim().toLowerCase();
  const list = _docs.filter(d =>
    !f || (d.title||'').toLowerCase().includes(f) ||
    (d.domain||'').toLowerCase().includes(f) ||
    (d.topic||'').toLowerCase().includes(f));
  const el = $('#docList');
  if (!list.length){
    el.innerHTML = '<div style="color:var(--muted);padding:8px">'
      + (f ? '没有匹配的文档。' : '暂无文档。运行一个任务后会自动入库。') + '</div>';
    return;
  }
  el.innerHTML = list.map(d => `
    <div class="doc-item ${_sel===d.id?'active':''}" data-id="${d.id}">
      <div class="t">${esc(d.title || d.domain)}</div>
      <div class="m">${esc(d.domain)} · ${kindBadge(d.kind)} · ${esc(d.topic||'')} · ${esc((d.created_at||'').slice(0,19).replace('T',' '))}</div>
      <div class="s">${esc(d.summary || '')}</div>
    </div>`).join('');
  el.querySelectorAll('.doc-item').forEach(it => it.onclick = () => openDoc(+it.dataset.id));
}

function openDoc(id){
  _sel = id;
  $('#docEmpty').style.display = 'none';
  $('#docDetail').style.display = 'block';
  renderList($('#docSearch').value);
  const d = _docs.find(x => x.id === id);
  if (!d) return;
  fetch('/api/docs/' + id).then(r => r.json()).then(full => renderDetail(full)).catch(() => {});
}

function renderDetail(d){
  const entOpts = ['<option value="-1">（未关联）</option>'].concat(
    _entities.map(e => `<option value="${e.id}" ${d.entity_id===e.id?'selected':''}>${esc(e.entity)}</option>`));
  const catOpts = ['<option value="-1">（未关联）</option>'].concat(
    _categories.map(c => `<option value="${c.id}" ${d.category_id===c.id?'selected':''}>${esc(c.name)}</option>`));
  $('#docDetailBody').innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
      <h3 style="margin:0">${esc(d.title || d.domain)}</h3>
      <button class="ghost small" id="docOpen" onclick="window.open('${esc(d.url)}','_blank')">打开原文 ↗</button>
    </div>
    <div class="m" style="color:var(--muted);margin-bottom:10px">
      ${esc(d.domain)} · ${kindBadge(d.kind)} · 主题：${esc(d.topic||'')} · ${d.job_id==null?'人工录入':'任务 #'+d.job_id}
    </div>
    <div class="sub" style="margin-bottom:4px">📝 摘要（默认抽取式；配置 LLM 后自动升级）</div>
    <div class="doc-summary">${esc(d.summary || '（暂无摘要）')}</div>
    <div class="row" style="margin-top:12px">
      <div class="grow">
        <label class="sub">关联实体</label>
        <select id="docEntity">${entOpts.join('')}</select>
      </div>
      <div class="grow">
        <label class="sub">关联类目</label>
        <select id="docCategory">${catOpts.join('')}</select>
      </div>
      <div style="display:flex;align-items:flex-end">
        <button class="ok small" id="docSave">保存关联</button>
        <button class="ghost small" id="docRegen" style="margin-left:6px">重新摘要</button>
      </div>
    </div>
    <div class="sub" style="margin:12px 0 4px">📄 正文</div>
    <div class="doc-content">${esc(d.content || '')}</div>
  `;
  $('#docSave').onclick = () => saveBind(d.id);
  $('#docRegen').onclick = () => regenSummary(d.id);
}

function saveBind(id){
  const entity_id = +$('#docEntity').value;
  const category_id = +$('#docCategory').value;
  fetch('/api/docs/' + id, {
    method: 'PUT', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({entity_id, category_id}),
  }).then(r => r.json()).then(() => {
    const d = _docs.find(x => x.id === id);
    if (d){ d.entity_id = entity_id < 0 ? null : entity_id; d.category_id = category_id < 0 ? null : category_id; }
    $('#docSave').textContent = '已保存 ✓';
    setTimeout(() => { const b = $('#docSave'); if (b) b.textContent = '保存关联'; }, 1200);
  }).catch(() => alert('保存失败'));
}

function regenSummary(id){
  fetch('/api/docs/' + id + '/regen', {method: 'POST'}).then(r => r.json()).then(() => {
    fetch('/api/docs/' + id).then(r => r.json()).then(full => {
      renderDetail(full);
      const d = _docs.find(x => x.id === id);
      if (d) d.summary = full.summary;
      renderList($('#docSearch').value);
    });
  }).catch(() => alert('重新摘要失败'));
}
