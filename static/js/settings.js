// 设置面板：缓存清理 + 版本信息

import { $ } from './common.js';

let _busy = false;

export function initSettings(){
  const btn = $('#btnSettings');
  const modal = $('#settingsModal');
  const cancel = $('#settingsCancel');
  const clearCache = $('#btnClearCache');
  const statusEl = $('#cacheStatus');

  if(!btn || !modal) return;

  // 打开设置面板
  btn.onclick = () => {
    modal.classList.remove('hidden');
    statusEl.textContent = '';
  };

  // 关闭
  cancel.onclick = () => modal.classList.add('hidden');
  modal.onclick = (e) => { if(e.target === modal) modal.classList.add('hidden'); };

  // 强制更新缓存
  clearCache.onclick = async () => {
    if(_busy) return;
    _busy = true;
    clearCache.disabled = true;
    statusEl.textContent = '正在清理...';
    statusEl.className = 'settings-status';

    try{
      // 1. 清除 Cache Storage（如果存在 Service Worker 缓存）
      if('caches' in window){
        const keys = await caches.keys();
        await Promise.all(keys.map(k => caches.delete(k)));
      }

      // 2. 注销所有 Service Worker
      if('serviceWorker' in navigator){
        const regs = await navigator.serviceWorker.getRegistrations();
        await Promise.all(regs.map(r => r.unregister()));
      }

      // 3. 清除 localStorage 中可能的缓存标记
      // (保留业务数据，只清除已知的缓存 key)
      const cacheKeys = ['netseeker_cache_ver', 'netseeker_sw_ver'];
      cacheKeys.forEach(k => { try{ localStorage.removeItem(k); }catch(e){} });

      statusEl.textContent = '✅ 缓存已清理，正在刷新页面...';
      statusEl.className = 'settings-status ok';

      // 4. 硬刷新页面（绕过缓存）
      setTimeout(() => {
        // 使用 location.reload(true) 在部分浏览器中可绕过缓存
        // 更可靠的方式：在 URL 上加时间戳强制重新加载
        const url = new URL(window.location.href);
        url.searchParams.set('_t', Date.now().toString());
        window.location.href = url.toString();
      }, 800);

    }catch(e){
      statusEl.textContent = '❌ 清理失败：' + e.message;
      statusEl.className = 'settings-status err';
      clearCache.disabled = false;
      _busy = false;
    }
  };
}
