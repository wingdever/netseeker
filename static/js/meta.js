// 元工程（项目自述 / 文件浏览器 / 轻量 Markdown 渲染）

import { $, esc } from './common.js';

export async function loadMeta(){
  try{
    const r=await fetch('/api/meta'); const d=await r.json();
    $('#metaOverview').innerHTML=(d.overview||[]).join('')||'<div class="muted">—</div>';
    $('#metaStack').innerHTML=(d.stack||[]).map(x=>`<div>· ${esc(x)}</div>`).join('')||'<div class="muted">—</div>';
    $('#metaGit').innerHTML=(d.git||[]).map(x=>`<div>· ${esc(x)}</div>`).join('')||'<div class="muted">（无 git 记录或不可用）</div>';
    $('#metaMemory').innerHTML=(d.memory||[]).map(x=>`<div>· ${esc(x)}</div>`).join('')||'<div class="muted">—</div>';
    const cfg=d.config||{};
    const parts=[];
    if(cfg.counts) parts.push('数据量：'+Object.entries(cfg.counts).map(([k,v])=>`${k}=${v}`).join('，'));
    $('#metaConfig').innerHTML=parts.length?parts.map(x=>`<div>· ${esc(x)}</div>`).join(''):'<div class="muted">—</div>';
  }catch(e){ $('#metaStack').textContent='加载失败：'+e.message; }
  // 文件浏览器独立加载，不阻塞上方信息
  initFileExplorer().catch(()=>{});
}

/* ----- 项目文件浏览器 + Markdown 渲染 ----- */
let _feReady=false;
async function initFileExplorer(){
  await loadFileList('');
  if(!_feReady){ await openFile('README.md'); _feReady=true; const re=$('#feList').querySelector('.fe-entry[data-name="README.md"]'); if(re) re.classList.add('active'); }
}
async function loadFileList(path){
  const r=await fetch('/api/files?path='+encodeURIComponent(path||''));
  const d=await r.json();
  if(!r.ok){ $('#feList').innerHTML='<div class="fe-loading">加载失败：'+(d.detail||'')+'</div>'; return; }
  renderBreadcrumb(d.path);
  const entries=d.entries||[];
  if(!entries.length){ $('#feList').innerHTML='<div class="fe-loading">（空目录）</div>'; return; }
  $('#feList').innerHTML=entries.map(e=>
    `<div class="fe-entry" data-type="${e.type}" data-name="${esc(e.name)}">
       <span class="ic">${e.type==='dir'?'📁':'📄'}</span>
       <span class="nm">${esc(e.name)}</span>
       <span class="sz">${e.type==='file'&&e.size!=null?fmtSize(e.size):''}</span>
     </div>`).join('');
  $('#feList').querySelectorAll('.fe-entry').forEach(el=>{
    el.onclick=()=>{
      const name=el.dataset.name;
      if(el.dataset.type==='dir'){ loadFileList(path? path+'/'+name : name); }
      else{
        openFile(path? path+'/'+name : name);
        $('#feList').querySelectorAll('.fe-entry').forEach(x=>x.classList.remove('active'));
        el.classList.add('active');
      }
    };
  });
}
async function openFile(path){
  const r=await fetch('/api/file?path='+encodeURIComponent(path));
  const d=await r.json();
  if(!r.ok){ $('#feFileName').textContent=path; $('#feFileMeta').textContent=''; $('#feContent').innerHTML='<div class="fe-loading">加载失败：'+(d.detail||'')+'</div>'; return; }
  $('#feFileName').textContent=d.name;
  const meta=[];
  if(d.size!=null) meta.push(fmtSize(d.size));
  if(d.truncated) meta.push('已截断');
  $('#feFileMeta').textContent=meta.join(' · ');
  if(!d.viewable){ $('#feContent').innerHTML='<pre>⚠️ 该文件类型暂不支持预览'+(d.reason?('：'+esc(d.reason)):'')+'</pre>'; return; }
  if(d.ext==='.md'){ $('#feContent').innerHTML='<div class="md">'+renderMarkdown(d.content)+'</div>'; }
  else{ $('#feContent').innerHTML='<pre>'+esc(d.content)+'</pre>'; }
}
function renderBreadcrumb(path){
  const parts=(path||'').split('/').filter(Boolean);
  let cur='';
  const crumbs=['<span class="crumb" data-p="">🏠 根目录</span>'];
  parts.forEach(p=>{ cur=cur? cur+'/'+p : p; crumbs.push('<span class="sep">/</span><span class="crumb" data-p="'+esc(cur)+'">'+esc(p)+'</span>'); });
  $('#feBreadcrumb').innerHTML=crumbs.join('');
  $('#feBreadcrumb').querySelectorAll('.crumb').forEach(c=>{ c.onclick=()=>loadFileList(c.dataset.p); });
}
function fmtSize(n){ if(n==null)return ''; if(n<1024)return n+' B'; if(n<1048576)return (n/1024).toFixed(1)+' KB'; return (n/1048576).toFixed(1)+' MB'; }

// 轻量 Markdown 渲染（离线，无外部依赖；覆盖 README 用到的语法）
function mdInline(s){
  s=esc(s);
  s=s.replace(/`([^`]+)`/g,(m,c)=>'<code>'+c+'</code>');
  s=s.replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>');
  s=s.replace(/\*([^*]+)\*/g,'<em>$1</em>');
  s=s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,(m,t,u)=>'<a href="'+u+'" target="_blank" rel="noopener">'+t+'</a>');
  return s;
}
function mdRow(l){ return l.trim().replace(/^\|/,'').replace(/\|$/,'').split('|').map(c=>c.trim()); }
function mdIsSep(l){ return /^\s*\|?[\s:|-]+\|?\s*$/.test(l) && l.includes('-'); }
function renderMarkdown(md){
  const lines=md.replace(/\r\n/g,'\n').split('\n');
  let html=''; let i=0;
  while(i<lines.length){
    const line=lines[i];
    if(/^```/.test(line.trim())){
      i++; let code='';
      while(i<lines.length && !/^```/.test(lines[i].trim())){ code+=lines[i]+'\n'; i++; }
      i++; html+='<pre><code>'+esc(code)+'</code></pre>'; continue;
    }
    const h=line.match(/^(#{1,6})\s+(.*)$/);
    if(h){ const lv=h[1].length; html+='<h'+lv+'>'+mdInline(h[2])+'</h'+lv+'>'; i++; continue; }
    if(/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)){ html+='<hr>'; i++; continue; }
    if(/^>\s?/.test(line)){
      let q=''; while(i<lines.length && /^>\s?/.test(lines[i])){ q+=lines[i].replace(/^>\s?/,'')+'\n'; i++; }
      html+='<blockquote>'+renderMarkdown(q)+'</blockquote>'; continue;
    }
    if(line.includes('|') && i+1<lines.length && mdIsSep(lines[i+1])){
      const header=mdRow(line);
      const aligns=mdRow(lines[i+1]).map(c=>{ const t=c.trim(); if(t.startsWith(':')&&t.endsWith(':'))return 'center'; if(t.endsWith(':'))return 'right'; if(t.startsWith(':'))return 'left'; return ''; });
      i+=2; let rows='';
      while(i<lines.length && lines[i].includes('|') && lines[i].trim()!==''){
        const cells=mdRow(lines[i]);
        rows+='<tr>'+cells.map((c,idx)=>'<td'+(aligns[idx]?' style="text-align:'+aligns[idx]+'"':'')+'>'+mdInline(c)+'</td>').join('')+'</tr>'; i++;
      }
      html+='<table><thead><tr>'+header.map((c,idx)=>'<th'+(aligns[idx]?' style="text-align:'+aligns[idx]+'"':'')+'>'+mdInline(c)+'</th>').join('')+'</tr></thead><tbody>'+rows+'</tbody></table>';
      continue;
    }
    if(/^\s*[-*+]\s+/.test(line)){
      let items=''; while(i<lines.length && /^\s*[-*+]\s+/.test(lines[i])){ items+='<li>'+mdInline(lines[i].replace(/^\s*[-*+]\s+/,''))+'</li>'; i++; }
      html+='<ul>'+items+'</ul>'; continue;
    }
    if(/^\s*\d+\.\s+/.test(line)){
      let items=''; while(i<lines.length && /^\s*\d+\.\s+/.test(lines[i])){ items+='<li>'+mdInline(lines[i].replace(/^\s*\d+\.\s+/,''))+'</li>'; i++; }
      html+='<ol>'+items+'</ol>'; continue;
    }
    if(line.trim()===''){ i++; continue; }
    let para='';
    while(i<lines.length && lines[i].trim()!=='' &&
          !/^(#{1,6})\s/.test(lines[i]) && !/^>\s?/.test(lines[i]) &&
          !/^\s*[-*+]\s+/.test(lines[i]) && !/^\s*\d+\.\s+/.test(lines[i]) &&
          !/^```/.test(lines[i].trim()) &&
          !(lines[i].includes('|') && i+1<lines.length && mdIsSep(lines[i+1])) ){
      para+=(para?'\n':'')+lines[i]; i++;
    }
    html+='<p>'+mdInline(para).replace(/\n/g,'<br>')+'</p>';
  }
  return html;
}
