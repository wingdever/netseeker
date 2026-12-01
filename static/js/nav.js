// 视图切换 / 实体表子标签 / 两栏布局 / 侧边栏导航绑定

import { $, loadEntityOptions } from './common.js';
import { loadEntityLib } from './entitylib.js';
import { loadOfficial, loadPending } from './official.js';
import { loadCreds } from './creds.js';
import { loadProducts } from './products.js';
import { loadFree } from './free.js';
import { loadPaid } from './paid.js';
import { loadApiKeys } from './apikeys.js';
import { loadImport } from './importer.js';
import { loadDbSchema } from './database.js';
import { loadAliases } from './aliases.js';
import { loadCategories } from './categories.js';
import { loadTraits } from './traits.js';
import { loadCatTraits } from './cattraits.js';
import { loadSymbols } from './symbols.js';
import { loadMeta } from './meta.js';
import { loadDocs } from './docs.js';
import { loadGraph } from './graph.js';

let _entSub='entitylib';
let _dataTab='sql';

// 数据台子标签：SQL / EXCEL(快捷CRUD) / CSV
export function showDataTab(tab){
  _dataTab=tab;
  document.querySelectorAll('#dataTabs button').forEach(b=>b.classList.toggle('active', b.dataset.dtab===tab));
  document.querySelectorAll('[data-dtab-pane]').forEach(p=>p.classList.toggle('hidden', p.dataset.dtabPane!==tab));
}

export function showView(name){
  document.querySelectorAll('.nav button').forEach(b=>b.classList.toggle('active', b.dataset.view===name));
  document.querySelectorAll('[id^="view-"]').forEach(s=>s.classList.add('hidden'));
  $('#view-'+name).classList.remove('hidden');
  window.scrollTo(0,0);
}

export function showEntitySub(sub){
  _entSub=sub;
  document.querySelectorAll('#entSubTabs button').forEach(b=>b.classList.toggle('active', b.dataset.sub===sub));
  ['entitylib','official','creds','products','free','paid','apikeys'].forEach(s=>{
    const el=document.getElementById('sub-'+s);
    if(el) el.classList.toggle('hidden', s!==sub);
  });
  if(sub==='entitylib'){ loadEntityLib(); }
  else if(sub==='official'){ loadOfficial(); loadPending(); }
  else if(sub==='creds'){ loadCreds(); }
  else if(sub==='products'){ loadProducts(); }
  else if(sub==='free'){ loadFree(); loadEntityOptions(); }
  else if(sub==='paid'){ loadPaid(); loadEntityOptions(); }
  else if(sub==='apikeys'){ loadApiKeys(); loadEntityOptions(); }
}

// 两栏布局：左侧菜单切换右侧内容（方法表/元工程）
function setupTwoPane(menuId){
  const menu=$('#'+menuId);
  if(!menu) return;
  const content=menu.parentElement.querySelector('.tp-content');
  if(!content) return;
  menu.querySelectorAll('.tp-item').forEach(el=>{
    el.onclick=()=>{
      const tab=el.dataset.tab;
      menu.querySelectorAll('.tp-item').forEach(x=>x.classList.toggle('active', x===el));
      content.querySelectorAll('.tp-pane').forEach(p=>p.classList.toggle('hidden', p.id!==tab));
    };
  });
}

let _browserTab='browser-web';

export function showBrowserTab(tab){
  _browserTab=tab;
  document.querySelectorAll('#browserTabs button').forEach(b=>b.classList.toggle('active', b.dataset.btab===tab));
  document.querySelectorAll('[data-btab-pane]').forEach(p=>p.classList.toggle('hidden', p.dataset.btabPane!==tab));
}

export function initNav(){
  document.querySelectorAll('#nav button').forEach(b=>b.onclick=()=>{
    const v=b.dataset.view; showView(v);
    if(v==='data'){ loadImport(); loadDbSchema(); }
    if(v==='aliases'){ loadAliases(); loadEntityOptions(); }
    if(v==='categories'){ loadCategories(); }
    if(v==='traits'){ loadTraits(); }
    if(v==='symbols'){ loadSymbols(); }
    if(v==='cattraits'){ loadCatTraits(); }
    if(v==='meta'){ loadMeta(); }
    if(v==='docs'){ loadDocs(); }
    if(v==='graph'){ loadGraph(); }
    if(v==='browser'){ /* 子标签状态由 showBrowserTab 管理 */ }
    if(v==='entities'){ showEntitySub(_entSub||'official'); }
  });
  document.querySelectorAll('#entSubTabs button').forEach(b=>b.onclick=()=>showEntitySub(b.dataset.sub));
  document.querySelectorAll('#dataTabs button').forEach(b=>b.onclick=()=>showDataTab(b.dataset.dtab));
  document.querySelectorAll('#browserTabs button').forEach(b=>b.onclick=()=>showBrowserTab(b.dataset.btab));
  $('#toNew').onclick=()=>{ showView('tasks'); window.scrollTo({top:0,behavior:'smooth'}); };
  setupTwoPane('methodMenu');
  setupTwoPane('metaMenu');
  // 进入实体表时刷新待确认队列徽标
  document.querySelector('#nav button[data-view="entities"]').addEventListener('click', loadPending);

  // 浏览器子标签：返回 / 刷新按钮
  const backBtn=document.getElementById('browserBack');
  if(backBtn) backBtn.onclick=()=>{
    if(window.history.length>1) window.history.back();
  };
  const refreshBtn=document.getElementById('browserRefresh');
  if(refreshBtn) refreshBtn.onclick=()=>{
    const params=new URLSearchParams(window.location.search);
    const pageId=params.get('page_id');
    if(pageId) loadBrowserPage(pageId);
  };
}
