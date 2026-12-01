// 数据库操作台（SQL 控制台 + 快捷 CRUD）

import { $, esc } from './common.js';

let _dbSchema = [];        // [{name, columns:[{name,type,notnull,pk}], rowcount}]
let _dbHist = [];          // 历史 SQL
let _dbPendingSql = null;  // 等待二次确认的写入 SQL
let _qcEditRid = null;     // 快捷 CRUD 编辑中的 rowid

export async function loadDbSchema(){
  try{
    const r = await fetch('/api/db/schema'); const d = await r.json();
    _dbSchema = d.tables || [];
    const opts = _dbSchema.map(t=>{
      const n = (t.rowcount==null)?'?':t.rowcount;
      return `<option value="${esc(t.name)}">${esc(t.name)} (${n})</option>`;
    }).join('');
    const qc=$('#qcTable'), qv=$('#dbQuickTable');
    const c=qc.value, v=qv.value;
    qc.innerHTML='<option value="">选择表…</option>'+opts; qc.value=c;
    qv.innerHTML='<option value="">快速查看表…</option>'+opts; qv.value=v;
  }catch(e){}
}

/* ----- SQL 控制台 ----- */
async function dbRun(confirm){
  const sql=$('#sqlInput').value.trim();
  if(!sql){ alert('请输入 SQL'); return; }
  const limit=+$('#dbLimit').value||200;
  if(!confirm) pushDbHist(sql);
  $('#dbMeta').classList.add('hidden');
  $('#dbResultWrap').classList.add('hidden');
  $('#dbConfirm').classList.add('hidden');
  try{
    const r=await fetch('/api/db/query',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({sql, confirm:!!confirm, limit})});
    const d=await r.json();
    if(!r.ok){ $('#dbMeta').textContent='错误：'+(d.detail||'未知错误'); $('#dbMeta').classList.remove('hidden'); return; }
    if(d.need_confirm){
      _dbPendingSql=sql;
      $('#dbConfirmMsg').textContent=d.message;
      $('#dbConfirm').classList.remove('hidden');
      return;
    }
    if(d.write){
      $('#dbMeta').textContent=`✅ 写入完成 · 影响 ${d.affected} 行 · 语句 ${d.statements} 条 · 末行 id ${d.lastrowid==null?'-':d.lastrowid} · ${d.elapsed_ms} ms`;
      $('#dbMeta').classList.remove('hidden');
      loadDbSchema();
      if($('#qcTable').value) loadQcRows();
    }else{
      renderDbResult(d.columns, d.rows, d);
    }
    }catch(e){ $('#dbMeta').textContent='请求失败：'+e.message; $('#dbMeta').classList.remove('hidden'); }
}
function renderDbResult(cols, rows, d){
  const tbl=$('#dbResult'), wrap=$('#dbResultWrap'), meta=$('#dbMeta');
  if(!cols || !cols.length){
    wrap.classList.add('hidden');
    meta.textContent=`✅ 执行完成 · 返回 ${d.rowcount} 行（无结果列，可能是非 SELECT）· ${d.elapsed_ms} ms`;
    meta.classList.remove('hidden'); return;
  }
  const h='<thead><tr>'+cols.map(c=>`<th>${esc(c)}</th>`).join('')+'</tr></thead>';
  let b;
  if(!rows.length){ b=`<tr><td colspan="${cols.length}" class="muted">无数据</td></tr>`; }
  else{ b=rows.map(rw=>'<tr>'+cols.map(c=>`<td title="${esc(rw[c])}">${esc(rw[c])}</td>`).join('')+'</tr>').join(''); }
  tbl.innerHTML=h+'<tbody>'+b+'</tbody>';
  wrap.classList.remove('hidden');
  let m=`✅ 查询完成 · 返回 ${d.returned} 行`;
  if(d.truncated) m+=`（上限 ${$('#dbLimit').value}，共 ${d.rowcount} 行，已截断）`;
  m+=` · ${d.elapsed_ms} ms`;
  meta.textContent=m; meta.classList.remove('hidden');
}
function pushDbHist(sql){
  _dbHist.unshift(sql); _dbHist=_dbHist.slice(0,30);
  const box=$('#dbHist');
  box.innerHTML=_dbHist.map((s,i)=>`<div class="hist-item" data-i="${i}">${esc(s).slice(0,200)}</div>`).join('');
  box.querySelectorAll('.hist-item').forEach(el=>el.onclick=()=>{ $('#sqlInput').value=_dbHist[+el.dataset.i]; });
}
$('#dbQuickView').onclick=()=>{
  const t=$('#dbQuickTable').value, n=+$('#dbQuickLimit').value||50;
  if(!t){ alert('请选择要查看的表'); return; }
  $('#sqlInput').value=`SELECT rowid AS _rid, * FROM "${t}" LIMIT ${n};`;
  dbRun(false);
};
document.querySelectorAll('.preset').forEach(p=>p.onclick=()=>{ $('#sqlInput').value=p.dataset.sql; });
$('#dbRun').onclick=()=>dbRun(false);
$('#dbClear').onclick=()=>{ $('#sqlInput').value=''; $('#sqlInput').focus(); };
$('#dbConfirmYes').onclick=()=>{
  if(_dbPendingSql){ $('#sqlInput').value=_dbPendingSql; dbRun(true); }
  $('#dbConfirm').classList.add('hidden'); _dbPendingSql=null;
};
$('#dbConfirmNo').onclick=()=>{ $('#dbConfirm').classList.add('hidden'); _dbPendingSql=null; };

/* ----- 快捷 CRUD ----- */
function qcCols(){ const t=$('#qcTable').value; const s=_dbSchema.find(x=>x.name===t); return s?s.columns:[]; }
function qcVal(c, raw){ return (raw==='' && !c.notnull) ? null : raw; }   // 非必填留空 => NULL

async function loadQcRows(){
  const t=$('#qcTable').value;
  if(!t){ $('#qcRows').innerHTML=''; $('#qcHead').innerHTML=''; $('#qcSchema').textContent=''; $('#qcRowCount').textContent='0 行'; return; }
  const cols=qcCols();
  $('#qcSchema').textContent='字段：'+cols.map(c=>c.name+(c.pk?'★'+(c.notnull?'':''):'')+(c.notnull?'(必填)':'')).join(' · ');
  $('#qcHead').innerHTML='<th>rowid</th>'+cols.map(c=>`<th>${esc(c.name)}</th>`).join('')+'<th></th>';
  const r=await fetch('/api/db/query',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({sql:`SELECT rowid AS _rid, * FROM "${t}" LIMIT 500`, confirm:false, limit:500})});
  const d=await r.json();
  if(!r.ok){ $('#qcRows').innerHTML=`<tr><td colspan="${cols.length+2}" class="muted">加载失败：${esc(d.detail||'')}</td></tr>`; return; }
  const rows=d.rows||[];
  $('#qcRowCount').textContent=(d.truncated?('前 '+rows.length+' / 共 '+d.rowcount):(d.rowcount))+' 行';
  if(!rows.length){ $('#qcRows').innerHTML=`<tr><td colspan="${cols.length+2}" class="muted">空表</td></tr>`; return; }
  const dataCols=cols.map(c=>c.name);
  $('#qcRows').innerHTML=rows.map(rw=>{
    const rid=rw['_rid'];
    const cells=dataCols.map(c=>`<td title="${esc(rw[c])}">${esc(rw[c])}</td>`).join('');
    return `<tr class="qc-row"><td class="qc-pk">${esc(rid)}</td>${cells}`+
      `<td><button class="ghost small qc-edit" data-rid="${rid}">编辑</button> `+
      `<button class="danger small qc-del" data-rid="${rid}">删除</button></td></tr>`;
  }).join('');
  $('#qcRows').querySelectorAll('.qc-edit').forEach(b=>b.onclick=()=>openQcModal(+b.dataset.rid));
  $('#qcRows').querySelectorAll('.qc-del').forEach(b=>b.onclick=async()=>{
    if(!confirm('删除 rowid='+b.dataset.rid+' 的此行？'))return;
    await qcDelete(+b.dataset.rid);
  });
}
function openQcAdd(){
  const t=$('#qcTable').value; if(!t){alert('请先选择表');return;}
  const cols=qcCols().filter(c=>!(c.pk && /integer/i.test(c.type)));   // 自增主键不填
  $('#qcModalTitle').textContent='＋ 新增到 '+t;
  $('#qcFields').innerHTML=cols.map(c=>
    `<div class="qc-field"><label>${esc(c.name)}<span class="pk-tag">${c.notnull?'必填':''}</span></label>`+
    `<input type="text" data-col="${esc(c.name)}" placeholder="${esc(c.type||'')}" /></div>`).join('');
  $('#qcModal').classList.remove('hidden');
  _qcEditRid=null;
}
async function openQcModal(rid){
  const t=$('#qcTable').value, cols=qcCols();
  const r=await fetch('/api/db/query',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({sql:`SELECT rowid AS _rid, * FROM "${t}" WHERE rowid=?`, params:[rid], confirm:false, limit:1})});
  const d=await r.json(); const row=(d.rows||[])[0];
  if(!row){alert('未找到该行');return;}
  $('#qcModalTitle').textContent='✎ 编辑 '+t+' (rowid='+rid+')';
  $('#qcFields').innerHTML=cols.map(c=>{
    const val=row[c.name]==null?'':row[c.name];
    return `<div class="qc-field"><label>${esc(c.name)}<span class="pk-tag">${c.pk?'主键':(c.notnull?'必填':'')}</span></label>`+
      `<input type="text" data-col="${esc(c.name)}" value="${esc(val)}" /></div>`;
  }).join('');
  $('#qcModal').classList.remove('hidden');
  _qcEditRid=rid;
}
async function qcExec(sql, params, kind){
  const r=await fetch('/api/db/query',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({sql, params:params||[], confirm:true})});
  const d=await r.json();
  if(!r.ok){ alert((kind==='insert'?'新增':(kind==='update'?'保存':'操作'))+'失败：'+(d.detail||'未知错误')); return false; }
  $('#qcModal').classList.add('hidden');
  await loadQcRows(); await loadDbSchema();
  return true;
}
async function qcDelete(rid){
  const t=$('#qcTable').value;
  const r=await fetch('/api/db/query',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({sql:`DELETE FROM "${t}" WHERE rowid=?`, params:[rid], confirm:true})});
  const d=await r.json();
  if(!r.ok){ alert('删除失败：'+(d.detail||'')); return; }
  loadQcRows(); loadDbSchema();
}
$('#qcSave').onclick=async()=>{
  const t=$('#qcTable').value, rid=_qcEditRid, cols=qcCols();
  const inputs=[...$('#qcFields').querySelectorAll('input[data-col]')];
  if(rid==null){
    const names=[], vals=[], ph=[];
    cols.forEach(c=>{
      if(c.pk && /integer/i.test(c.type)) return;   // 跳自增主键
      const inp=inputs.find(i=>i.dataset.col===c.name);
      const v=inp?inp.value:'';
      if(v!=='' || c.notnull){ names.push('"'+c.name+'"'); vals.push(qcVal(c,v)); ph.push('?'); }
    });
    if(!names.length){ alert('请至少填写一个字段'); return; }
    await qcExec(`INSERT INTO "${t}" (${names.join(',')}) VALUES (${ph.join(',')})`, vals, 'insert');
  }else{
    const sets=[], vals=[];
    cols.forEach(c=>{
      const inp=inputs.find(i=>i.dataset.col===c.name);
      const v=inp?inp.value:'';
      sets.push('"'+c.name+'"=?'); vals.push(qcVal(c,v));
    });
    vals.push(rid);
    await qcExec(`UPDATE "${t}" SET ${sets.join(',')} WHERE rowid=?`, vals, 'update');
  }
};
$('#qcCancel').onclick=()=>$('#qcModal').classList.add('hidden');
$('#qcModal').onclick=(e)=>{ if(e.target.id==='qcModal') $('#qcModal').classList.add('hidden'); };
$('#qcTable').onchange=loadQcRows;
$('#qcRefresh').onclick=()=>{ loadQcRows(); loadDbSchema(); };
$('#qcAdd').onclick=openQcAdd;
