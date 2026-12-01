// B站采集视图：搜索公开元数据 + 保存到本地库 + 历史记录
function biliFmtDate(ts) {
  if (!ts) return '-';
  const d = new Date(ts * 1000);   // B站 pubdate 是 Unix 秒
  if (isNaN(d.getTime())) return String(ts);
  return d.toISOString().slice(0, 10);
}

function biliFmtDur(sec) {
  sec = parseInt(sec || 0, 10);
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  const mm = String(m).padStart(2, '0');
  const ss = String(s).padStart(2, '0');
  return h > 0 ? `${h}:${mm}:${ss}` : `${m}:${ss}`;
}

function biliFmtNum(n) {
  n = parseInt(n || 0, 10);
  if (n >= 10000) return (n / 10000).toFixed(1) + '万';
  return String(n);
}

function biliEscape(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => (
    {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]
  ));
}

let biliLastItems = [];

async function biliDoSearch() {
  const kw = document.getElementById('biliKeyword').value.trim();
  const status = document.getElementById('biliStatus');
  if (!kw) { status.textContent = '请输入关键词'; return; }
  const order = document.getElementById('biliOrder').value;
  const ps = document.getElementById('biliPageSize').value || 20;
  status.textContent = '搜索中…';
  try {
    const res = await fetch('/api/bilibili/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keyword: kw, order, page_size: parseInt(ps, 10) }),
    });
    const data = await res.json();
    if (!data.ok) {
      if (data.blocked) {
        status.textContent = '⚠️ ' + (data.error || '被风控');
        document.getElementById('biliResultSec').classList.add('hidden');
      } else {
        status.textContent = '出错：' + (data.error || res.status);
      }
      return;
    }
    biliLastItems = data.items || [];
    status.textContent = `找到 ${data.count} 条（耗时 ${data.elapsed_ms}ms）`;
    biliRenderResults(biliLastItems, kw);
  } catch (e) {
    status.textContent = '请求失败：' + e.message;
  }
}

function biliRenderResults(items, kw) {
  const sec = document.getElementById('biliResultSec');
  sec.classList.remove('hidden');
  sec.dataset.kw = kw || '';
  const tbody = document.querySelector('#biliResultTable tbody');
  tbody.innerHTML = '';
  for (const it of items) {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><a href="${it.url}" target="_blank">${biliEscape(it.title)}</a></td>
      <td>${biliEscape(it.author)}</td>
      <td>${biliFmtNum(it.play)}</td>
      <td>${biliFmtDur(it.duration)}</td>
      <td>${biliFmtDate(it.pubdate)}</td>
      <td><code>${biliEscape(it.bvid)}</code></td>`;
    tbody.appendChild(tr);
  }
}

async function biliSave() {
  if (!biliLastItems.length) return;
  const kw = document.getElementById('biliResultSec').dataset.kw || '';
  const btn = document.getElementById('biliSaveBtn');
  btn.disabled = true;
  const restore = () => { btn.textContent = '💾 保存到本地库'; btn.disabled = false; };
  try {
    const res = await fetch('/api/bilibili/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keyword: kw, items: biliLastItems }),
    });
    const data = await res.json();
    if (data.ok) {
      btn.textContent = `已保存 ${data.saved} 条`;
      setTimeout(restore, 2000);
      biliLoadHistory();
    } else {
      btn.textContent = '保存失败';
      setTimeout(restore, 2000);
    }
  } catch (e) {
    btn.textContent = '保存失败';
    setTimeout(restore, 2000);
  }
}

async function biliLoadHistory() {
  try {
    const res = await fetch('/api/bilibili/history?limit=100');
    const data = await res.json();
    const tbody = document.querySelector('#biliHistTable tbody');
    tbody.innerHTML = '';
    for (const it of (data.items || [])) {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td><a href="${it.url}" target="_blank">${biliEscape(it.title)}</a></td>
        <td>${biliEscape(it.author)}</td>
        <td>${biliFmtNum(it.play)}</td>
        <td>${biliEscape(it.keyword || '')}</td>
        <td>${biliFmtDate(it.pubdate)}</td>
        <td><button class="ghost small" data-del="${it.id}">删</button></td>`;
      tbody.appendChild(tr);
    }
    document.getElementById('biliHistCount').textContent = data.total || 0;
  } catch (e) { /* ignore */ }
}

export function initBilibili() {
  const btn = document.getElementById('biliSearchBtn');
  if (btn) btn.addEventListener('click', biliDoSearch);
  const saveBtn = document.getElementById('biliSaveBtn');
  if (saveBtn) saveBtn.addEventListener('click', biliSave);
  const refresh = document.getElementById('biliRefreshHist');
  if (refresh) refresh.addEventListener('click', biliLoadHistory);
  const tbody = document.querySelector('#biliHistTable tbody');
  if (tbody) tbody.addEventListener('click', async (e) => {
    const id = e.target.getAttribute && e.target.getAttribute('data-del');
    if (id) {
      await fetch('/api/bilibili/history/' + id, { method: 'DELETE' });
      biliLoadHistory();
    }
  });
  biliLoadHistory();
}
