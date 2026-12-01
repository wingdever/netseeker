// 浏览器视图（SPA 内嵌）：查看抓取到的网页内容
// 原独立页面逻辑迁移至 SPA section，通过 loadBrowserPage(pageId) 触发加载

export async function loadBrowserPage(pageId) {
  const content = document.getElementById('browserContent');
  if (!content) return;
  content.innerHTML = `
    <div class="muted" style="text-align:center;padding:40px">
      <div class="spinner" style="display:inline-block;width:24px;height:24px;border:3px solid var(--line);border-top-color:var(--accent);border-radius:50%;animation:spin 0.8s linear infinite"></div>
      <p style="margin-top:10px">加载中…</p>
    </div>`;
  try {
    const response = await fetch(`/api/pages/${pageId}`);
    const page = await response.json();
    const urlInput = document.getElementById('pageUrl');
    if (urlInput) urlInput.value = page.url || '';
    content.innerHTML = `
      <div class="page-header" style="margin-bottom:14px">
        <h3>${page.title || '无标题'}</h3>
        <p class="muted" style="font-size:12px;margin-top:4px">🔗 ${page.url || ''}</p>
        ${page.meta_description ? `<p class="muted" style="font-size:13px;margin-top:4px">${page.meta_description}</p>` : ''}
      </div>
      <div class="page-content" style="background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:14px">
        <pre style="margin:0;white-space:pre-wrap;word-break:break-word;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;line-height:1.6">${page.content || '暂无内容'}</pre>
      </div>
      <div class="muted" style="font-size:11px;margin-top:8px">
        抓取时间: ${page.crawled_at ? new Date(page.crawled_at).toLocaleString() : '未知'}
      </div>`;
  } catch (error) {
    content.innerHTML = `
      <div style="text-align:center;padding:40px">
        <p style="color:var(--red)">加载失败</p>
        <p class="muted" style="font-size:13px">无法加载该页面，请返回搜索结果页面。</p>
      </div>`;
  }
}

// 初始化：检查 URL 参数中是否有 page_id（从会话台跳转过来时携带）
export function initBrowser() {
  const params = new URLSearchParams(window.location.search);
  const pageId = params.get('page_id');
  if (pageId) {
    // 如果带 page_id 参数，自动切到浏览器视图并加载
    import('./nav.js').then(({ showView, showBrowserTab }) => {
      showBrowserTab('browser-web');
      showView('browser');
      loadBrowserPage(pageId);
    });
  }
}
