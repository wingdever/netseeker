// 图谱台：基于开源 vis-network 的力导向可视化（vendored 到 /static/npm/vis-network）
// 不再手写 Canvas 力模拟；拖拽/缩放/平移/稳定布局均由 vis-network 提供。
import { $, esc } from './common.js';

const PALETTE = ['#4f8cff', '#ff7a59', '#36c2a6', '#f5b955', '#a878ff',
                 '#ff6b9d', '#5ad1e0', '#9bd45a', '#ff9f40', '#7d8cff'];
const VIS_JS = '/static/npm/vis-network/vis-network.min.js';

let _state = null;

// 入口：由 nav.js 在切换到「图谱台」视图时调用
export async function loadGraph(){
  const container = $('#graphCanvas');
  if(!container) return;
  if(!_state){
    _state = _createState(container);
  }
  if(!_state.loaded){
    await _refresh(_state);
  }
}

// 确保 vis-network 全局可用（HTML 已用 <script> 预载；此处兜底动态加载）
async function _ensureVis(){
  if(window.vis && window.vis.Network && window.vis.DataSet) return;
  await new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = VIS_JS;
    s.onload = () => (window.vis && window.vis.Network
      ? resolve() : reject(new Error('vis-network 已加载但缺少 Network')));
    s.onerror = () => reject(new Error('vis-network 脚本加载失败'));
    document.head.appendChild(s);
  });
}

async function _refresh(st){
  const status = $('#graphStatus');
  const hint = $('#graphHint');
  status.textContent = '加载中…';
  if(hint) hint.textContent = '';
  try{
    await _ensureVis();
  }catch(e){
    status.textContent = '⚠ ' + e.message;
    st.loaded = true;
    return;
  }
  try{
    const r = await fetch('/api/kg/graph');
    const d = await r.json();
    if(!d.ok){
      let msg;
      if(d.reason === 'neo4j_auth_failed'){
        msg = '⚠ Neo4j 认证失败（请检查 .env 中的 NEO4J_USER / NEO4J_PASSWORD）';
      }else if(d.reason === 'neo4j_unreachable'){
        msg = '⚠ Neo4j 未连接（请先启动 Neo4j：systemctl start neo4j）';
      }else{
        msg = '⚠ 加载失败：' + (d.error || d.reason || '');
      }
      status.textContent = msg;
      if(st.network){ st.network.destroy(); st.network = null; }
      st.loaded = true;
      return;
    }
    _buildModel(st, d.nodes || [], d.edges || []);
    status.textContent = `节点 ${d.stats.node_count} · 关系 ${d.stats.edge_count}`;
    st.loaded = true;
    _initNetwork(st);
  }catch(e){
    status.textContent = '⚠ 请求失败：' + e.message;
    st.loaded = true;
  }
}

// 悬停 tooltip（HTML）
function _tooltip(n){
  const p = n.props || {};
  const ignore = ['name', 'entity', 'type'];
  const keys = Object.keys(p).filter(k => !ignore.includes(k) && p[k] != null).slice(0, 6);
  const rows = keys.map(k => `<b>${esc(k)}</b>: ${esc(String(p[k]))}`).join('<br>');
  const labels = (n.labels || []).join(', ') || '—';
  return `<div style="max-width:240px">
    <b>${esc(n.name || n.id)}</b><br>
    <span style="opacity:.7">类型: ${esc(n.type || '—')} ｜ 标签: ${esc(labels)}</span>
    ${rows ? '<hr style="margin:4px 0">' + rows : ''}
  </div>`;
}

// 把后端数据建模为 vis 的 nodes/edges（按 type 配色、按度数定大小）
function _buildModel(st, rawNodes, rawEdges){
  const typeColor = {};
  const types = [];
  const degree = {};
  rawNodes.forEach(n => { degree[n.id] = 0; });
  rawEdges.forEach(e => {
    if(degree[e.source] != null) degree[e.source]++;
    if(degree[e.target] != null) degree[e.target]++;
  });
  st.nodesData = rawNodes.map(n => {
    const type = n.type || 'Entity';
    if(!(type in typeColor)){
      typeColor[type] = PALETTE[types.length % PALETTE.length];
      types.push(type);
    }
    return {
      id: n.id,
      label: n.name || n.id,
      title: _tooltip(n),
      value: 1 + (degree[n.id] || 0),
      color: {
        background: typeColor[type],
        border: typeColor[type],
        highlight: { background: typeColor[type], border: '#ffd166' },
      },
      _type: type,
      _raw: n,
    };
  });
  const ids = new Set(st.nodesData.map(n => n.id));
  st.edgesData = rawEdges
    .filter(e => ids.has(e.source) && ids.has(e.target))
    .map((e, i) => ({
      id: 'e' + i,
      from: e.source,
      to: e.target,
      label: e.label || '',
      color: { color: '#8a93a6', opacity: 0.5, highlight: '#ffd166' },
      font: { color: '#cfd6e4', size: 10, strokeWidth: 0, background: 'rgba(20,24,33,.65)' },
    }));
  st.typeColor = typeColor;
  st.types = types;
}

// 创建/重建 vis Network
function _initNetwork(st){
  const nodes = new vis.DataSet(st.nodesData);
  const edges = new vis.DataSet(st.edgesData);
  const options = {
    autoResize: true,
    nodes: {
      shape: 'dot',
      borderWidth: 2,
      font: { color: '#e8ecf3', size: 12, face: 'system-ui, sans-serif' },
      scaling: { min: 8, max: 30 },
    },
    edges: {
      arrows: { to: { enabled: true, scaleFactor: 0.6 } },
      smooth: { enabled: true, type: 'continuous' },
      color: { color: '#8a93a6', opacity: 0.5, highlight: '#ffd166' },
      font: { color: '#cfd6e4', size: 10, strokeWidth: 0, background: 'rgba(20,24,33,.65)' },
    },
    physics: {
      stabilization: { enabled: true, iterations: 200 },
      barnesHut: {
        gravitationalConstant: -8000,
        centralGravity: 0.2,
        springLength: 120,
        springConstant: 0.04,
        damping: 0.4,
      },
    },
    interaction: {
      hover: true,
      tooltipDelay: 150,
      navigationButtons: false,
      keyboard: false,
      multiselect: false,
    },
  };
  st.nodesDS = nodes;
  st.edgesDS = edges;
  if(st.network){ st.network.destroy(); }
  st.network = new vis.Network(st.container, { nodes, edges }, options);
  _applyLabels(st);
  _bindVisEvents(st);
  _renderLegend(st);
}

// 标签开关
function _applyLabels(st){
  if(!st.network) return;
  st.nodesDS.update(st.nodesData.map(n => ({
    id: n.id, label: st.showLabels ? (n.label || n.id) : '',
  })));
  st.edgesDS.update(st.edgesData.map(e => ({
    id: e.id, label: st.showLabels ? (e.label || '') : '',
  })));
}

// 点击/双击事件
function _bindVisEvents(st){
  const net = st.network;
  net.on('click', (params) => {
    if(params.nodes.length){
      _select(st, params.nodes[0]);
    }else{
      _clearHighlight(st);
      const info = $('#graphInfo');
      if(info) info.classList.add('hidden');
    }
  });
  net.on('doubleClick', (params) => {
    if(!params.nodes.length){ _resetView(st); }
  });
}

// ---------------- 选中 / 高亮 ----------------
function _select(st, id){
  const node = st.nodesDS.get(id);
  if(!node) return;
  _highlightNeighbors(st, id);
  _showInfo(st, id);
}

function _highlightNeighbors(st, id){
  const neighbors = new Set([id, ...st.network.getConnectedNodes(id)]);
  const edgeSet = new Set(st.network.getConnectedEdges(id));
  st.nodesDS.update(st.nodesData.map(n => {
    const on = neighbors.has(n.id);
    return {
      id: n.id,
      color: {
        background: n.color.background,
        border: on ? '#ffd166' : n.color.border,
        opacity: on ? 1 : 0.15,
      },
    };
  }));
  st.edgesDS.update(st.edgesData.map(e => {
    const on = edgeSet.has(e.id);
    return {
      id: e.id,
      color: { color: on ? '#ffd166' : '#8a93a6', opacity: on ? 0.95 : 0.06 },
    };
  }));
}

function _clearHighlight(st){
  if(!st.network) return;
  st.nodesDS.update(st.nodesData.map(n => ({
    id: n.id,
    color: { background: n.color.background, border: n.color.border, opacity: 1 },
  })));
  st.edgesDS.update(st.edgesData.map(e => ({
    id: e.id, color: { color: '#8a93a6', opacity: 0.5 },
  })));
}

function _showInfo(st, id){
  const el = $('#graphInfo');
  if(!el) return;
  const node = st.nodesDS.get(id);
  if(!node) return;
  const raw = node._raw || {};
  const props = raw.props || {};
  const ignore = ['name', 'entity', 'type'];
  const keys = Object.keys(props).filter(k => !ignore.includes(k) && props[k] != null);
  const propHtml = keys.length
    ? keys.map(k => `<div style="margin:2px 0"><span style="opacity:.6">${esc(k)}:</span> ${esc(String(props[k]))}</div>`).join('')
    : '<div class="muted">无附加属性</div>';
  const neighborIds = st.network.getConnectedNodes(id);
  const neighborHtml = neighborIds.length
    ? neighborIds.map(nid => {
        const nn = st.nodesDS.get(nid);
        if(!nn) return '';
        return `<span style="display:inline-block;margin:2px;padding:2px 6px;border-radius:6px;background:${nn.color.background};color:#fff;cursor:pointer" data-nid="${esc(String(nid))}">${esc(nn.label || nid)}</span>`;
      }).join('')
    : '<span class="muted">无</span>';
  el.classList.remove('hidden');
  el.innerHTML =
    `<div style="font-weight:600;margin-bottom:6px">${esc(node.label || id)}</div>
     <div class="muted" style="margin-bottom:8px">类型：${esc(raw.type || '—')} ｜ 度数：${neighborIds.length}</div>
     <div style="border-top:1px solid var(--border);padding-top:8px;margin-bottom:8px">${propHtml}</div>
     <div style="border-top:1px solid var(--border);padding-top:8px"><b>邻居（${neighborIds.length}）：</b><div style="margin-top:6px">${neighborHtml}</div></div>
     <div id="graphDeleteFooter" style="margin-top:10px;border-top:1px solid var(--border);padding-top:8px">
       <button id="graphDeleteBtn" style="background:#c0392b;color:#fff;border:none;padding:5px 10px;border-radius:6px;cursor:pointer">🗑️ 删除结点</button>
       <span class="muted" style="margin-left:6px">从 Neo4j 永久删除（含关系）</span>
     </div>`;
  el.querySelectorAll('[data-nid]').forEach(sp => {
    sp.onclick = () => { _select(st, sp.dataset.nid); };
  });
  const delBtn = el.querySelector('#graphDeleteBtn');
  if(delBtn) delBtn.onclick = () => _confirmDelete(st, id);
}

// 删除二次确认（替换信息面板底部按钮区）
function _confirmDelete(st, id){
  const el = $('#graphInfo');
  const footer = el && el.querySelector('#graphDeleteFooter');
  if(!footer) return;
  footer.innerHTML =
    `<div style="color:#ff8a8a;margin-bottom:6px">确认从 Neo4j 永久删除该结点及其全部关系？此操作不可撤销。</div>
     <button id="graphDeleteYes" style="background:#c0392b;color:#fff;border:none;padding:5px 10px;border-radius:6px;cursor:pointer">确认删除</button>
     <button id="graphDeleteNo" class="ghost" style="margin-left:6px">取消</button>`;
  footer.querySelector('#graphDeleteYes').onclick = () => _deleteNode(st, id);
  footer.querySelector('#graphDeleteNo').onclick = () => _showInfo(st, id);
}

// 调用后端永久删除结点，并同步视图
async function _deleteNode(st, id){
  const status = $('#graphStatus');
  if(status) status.textContent = '删除中…';
  try{
    const r = await fetch('/api/kg/node/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    const d = await r.json();
    if(!d.ok){
      alert('删除失败：' + (d.error || d.reason || ''));
      if(status) status.textContent = '⚠ 删除失败';
      _showInfo(st, id);
      return;
    }
    // 从视图移除结点；DETACH DELETE 已在库内删掉关系，这里同步视图边
    const rmEdges = st.edgesDS.getIds().filter(eid => {
      const e = st.edgesDS.get(eid);
      return e && (e.from === id || e.to === id);
    });
    st.edgesDS.remove(rmEdges);
    st.nodesDS.remove(id);
    st.nodesData = st.nodesData.filter(n => n.id !== id);
    st.edgesData = st.edgesData.filter(e => e.from !== id && e.to !== id);
    _renderLegend(st);
    if(status) status.textContent = `节点 ${st.nodesData.length} · 关系 ${st.edgesData.length}`;
    const info = $('#graphInfo');
    if(info) info.classList.add('hidden');
  }catch(e){
    alert('删除请求失败：' + e.message);
    if(status) status.textContent = '⚠ 删除请求失败';
    _showInfo(st, id);
  }
}

// ---------------- 搜索 ----------------
function _search(st, term){
  term = (term || '').trim().toLowerCase();
  st.searchTerm = term;
  if(!st.network) return;
  if(!term){ _clearHighlight(st); return; }
  const matches = new Set(
    st.nodesData
      .filter(n => (n.label + ' ' + (n._type || '')).toLowerCase().includes(term))
      .map(n => n.id)
  );
  st.nodesDS.update(st.nodesData.map(n => {
    const on = matches.has(n.id);
    return {
      id: n.id,
      color: {
        background: n.color.background,
        border: on ? '#ffffff' : n.color.border,
        opacity: on ? 1 : 0.12,
      },
    };
  }));
  st.edgesDS.update(st.edgesData.map(e => {
    const on = matches.has(e.from) && matches.has(e.to);
    return { id: e.id, color: { color: '#8a93a6', opacity: on ? 0.5 : 0.04 } };
  }));
  if(matches.size){ st.network.fit({ nodes: [...matches], animation: true }); }
}

// ---------------- 重置视图 ----------------
function _resetView(st){
  _clearHighlight(st);
  const info = $('#graphInfo');
  if(info) info.classList.add('hidden');
  if(st.network){ st.network.fit({ animation: true }); }
}

// ---------------- 图例 ----------------
function _renderLegend(st){
  const el = $('#graphLegend');
  if(!el) return;
  if(!st.types || !st.types.length){ el.innerHTML = '<span class="muted">暂无数据</span>'; return; }
  el.innerHTML = st.types.map(t => {
    const cnt = st.nodesData.filter(n => n._type === t).length;
    return `<div style="display:flex;align-items:center;gap:6px">
       <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${st.typeColor[t]}"></span>
       ${esc(t)} <span style="opacity:.6">(${cnt})</span>
     </div>`;
  }).join('');
}

// ---------------- 状态与工具栏事件 ----------------
function _createState(container){
  const st = {
    container,
    network: null, nodesDS: null, edgesDS: null,
    nodesData: [], edgesData: [], typeColor: {}, types: [],
    selected: null, searchTerm: '', showLabels: true, loaded: false,
  };
  $('#graphSearch').addEventListener('input', (e) => _search(st, e.target.value));
  $('#graphRefresh').addEventListener('click', () => { st.loaded = false; _refresh(st); });
  $('#graphReset').addEventListener('click', () => _resetView(st));
  $('#graphToggleLabels').addEventListener('click', (e) => {
    st.showLabels = !st.showLabels;
    e.target.classList.toggle('active', st.showLabels);
    _applyLabels(st);
  });
  return st;
}
