// 主入口：导入全部子模块（触发各自顶层事件绑定），编排导航与启动加载
import { initNav, showView } from './nav.js';
import { loadEntityOptions } from './common.js';
import { loadEntityLib } from './entitylib.js';
import { loadCreds } from './creds.js';
import { loadOfficial, loadPending } from './official.js';
import { loadFree } from './free.js';
import { loadPaid } from './paid.js';
import { loadAliases } from './aliases.js';
import { loadRelations } from './relations.js';
import { loadDbSchema } from './database.js';
import { refreshImpBadge } from './importer.js';
import { initSettings } from './settings.js';
import './conversation.js';
import { initConversation } from './conversation.js';
import './tasks.js';
import { initBilibili } from './bilibili.js';
import { initBrowser } from './browser.js';

// ---------------- 启动 ----------------
initNav();
initSettings();
loadCreds();
loadOfficial();
loadPending();
loadFree();
loadPaid();
loadEntityOptions();
loadRelations();
loadAliases();
loadDbSchema();      // 预填操作台下拉
refreshImpBadge();  // 预填 CSV 导入徽标
initConversation();  // 加载 LLM 模型列表到会话台下拉框
showView('conversation');   // 默认首页：会话台
initBilibili();           // 加载 B站采集视图（搜索/历史）
initBrowser();            // 初始化浏览器视图（检测 page_id 参数自动加载）
