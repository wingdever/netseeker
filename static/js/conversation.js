// 会话台（对话式知识库问答）— 流式输出版 + 多模型切换

import { $, esc } from './common.js';
import { loadLlmModels } from './llm-picker.js';

let _chat=[];
let _currentModel='';   // 当前选中的模型实体 ID（如 "69"）

// 配置状态
let _chatConfig = {
  answerMode: 'retrieval',      // 'retrieval' | 'llm' | 'llm-direct'
  showThinking: true,
  showCites: true
};

export async function initConversation(){
  await loadLlmModels();
  _loadChatConfig();
  _bindSettingsEvents();
}

// 加载配置（从 localStorage）
function _loadChatConfig() {
  try {
    const saved = localStorage.getItem('chatConfig');
    if (saved) {
      Object.assign(_chatConfig, JSON.parse(saved));
    }
  } catch (e) {}
}

// 保存配置到 localStorage
function _saveChatConfig() {
  try {
    localStorage.setItem('chatConfig', JSON.stringify(_chatConfig));
  } catch (e) {}
}

// 绑定设置按钮事件
function _bindSettingsEvents() {
  // 打开设置模态框
  $('#chatSettingsBtn').onclick = () => {
    // 填充当前配置
    document.querySelectorAll('input[name="answerMode"]').forEach(radio => {
      radio.checked = radio.value === _chatConfig.answerMode;
    });
    $('#showThinking').checked = _chatConfig.showThinking;
    $('#showCites').checked = _chatConfig.showCites;
    $('#chatSettingsModal').classList.remove('hidden');
    document.body.style.overflow = 'hidden';
  };

  // 关闭设置模态框
  $('#chatSettingsCancel').onclick = () => {
    $('#chatSettingsModal').classList.add('hidden');
    document.body.style.overflow = '';
  };
  
  $('#chatSettingsModal').onclick = (e) => {
    if (e.target.id === 'chatSettingsModal') {
      $('#chatSettingsModal').classList.add('hidden');
      document.body.style.overflow = '';
    }
  };

  // 保存设置
  $('#chatSettingsSave').onclick = () => {
    _chatConfig.answerMode = document.querySelector('input[name="answerMode"]:checked')?.value || 'retrieval';
    _chatConfig.showThinking = $('#showThinking').checked;
    _chatConfig.showCites = $('#showCites').checked;
    _saveChatConfig();
    $('#chatSettingsModal').classList.add('hidden');
    document.body.style.overflow = '';
    alert('设置已保存');
  };

  // 清空对话历史
  $('#clearChatBtn').onclick = () => {
    if (!confirm('确定要清空所有对话历史吗？')) return;
    _chat = [];
    renderChat();
  };
}

// 修改 chatSend 函数
export async function chatSend(){
  const q=$('#chatInput').value.trim();
  if(!q) return;
  $('#chatInput').value='';
  _chat.push({role:'user', text:q});
  const idx=_chat.length;
  _chat.push({role:'bot', text:'', thinking:'', matches:[], loading:true, llm:undefined});
  renderChat();

  // 读取当前选中的模型
  const sel=$('#llmModel');
  if(sel) _currentModel=sel.value||'';

  try{
    const body={q};
    
    // 根据配置设置模式
    body.mode = _chatConfig.answerMode;  // 'retrieval' | 'llm' | 'llm-direct'
    
    // LLM 模式需要指定模型
    if ((_chatConfig.answerMode === 'llm' || _chatConfig.answerMode === 'llm-direct') && _currentModel) {
      body.model = _currentModel;
    }
    
    const r=await fetch('/api/chat/stream',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!r.ok || !r.body){ throw new Error('HTTP '+r.status); }
    const reader=r.body.getReader();
    const dec=new TextDecoder();
    let buf='';
    while(true){
      const {value,done}=await reader.read();
      if(done) break;
      buf+=dec.decode(value,{stream:true});
      let pos;
      while((pos=buf.indexOf('\n\n'))>=0){
        const block=buf.slice(0,pos);
        buf=buf.slice(pos+2);
        for(const ln of block.split('\n')){
          if(!ln.startsWith('data:')) continue;
          const payload=ln.slice(5).trim();
          if(!payload || payload==='[DONE]') continue;
          try{ _onEvent(JSON.parse(payload), idx); }catch(e){}
        }
      }
    }
  }catch(e){
    const m=_chat[idx];
    if(!m.text && !m.thinking) m.text='请求失败：'+e.message;
    m.loading=false;
    _updateBot(idx);
  }
}

function _onEvent(ev, idx){
  const m=_chat[idx];
  if(ev.type==='matches'){
    m.matches=ev.matches||[];
    m.loading=false;
  }else if(ev.type==='delta'){
    m.loading=false;
    if(ev.kind==='thinking'){ m.thinking=(m.thinking||'')+ev.text; }
    else{ m.text=(m.text||'')+ev.text; }
  }else if(ev.type==='done'){
    m.llm=ev.llm;
    m.loading=false;
  }else if(ev.type==='error'){
    m.text=ev.message||'未知错误';
    m.loading=false;
  }
  _updateBot(idx);
}

function _msgInner(m){
  let head=m.role==='user'?'你':'助手';
  if(m.role==='bot' && m.llm!==undefined)
    head+=' <span class="chat-mode '+(m.llm?'on':'off')+'">'+(m.llm?'LLM 生成':'检索直答')+'</span>';
  let html='<div class="chat-head">'+head+'</div>';
  if(m.thinking){
    html+='<details class="chat-think"><summary>推理过程</summary><div class="chat-think-body">'+esc(m.thinking)+'</div></details>';
  }
  let body;
  if(m.loading && !m.text){
    body='<span class="chat-typing">'+(m.thinking?'生成中…':'正在检索知识库…')+'</span>';
  }else{
    body=esc(m.text)||'';
    if(m.loading) body+='<span class="cursor">▋</span>';
  }
  html+='<div class="chat-bubble">'+body+'</div>';
  if(m.matches && m.matches.length){
    html+='<div class="chat-cites">';
    m.matches.forEach(c=>{
      const link=c.link?`<a class="link" href="${/^https?:/.test(c.link)?c.link:'//'+c.link}" target="_blank">查看</a>`:'';
      html+=`<div class="cite"><span class="cite-src">${esc(c.source)}</span>${esc(c.title)}${link?' · '+link:''}<div class="muted">${esc(c.snippet||'')}</div></div>`;
    });
    html+='</div>';
  }
  return html;
}

function _buildMsgEl(m, i){
  const d=document.createElement('div');
  d.className='chat-msg '+(m.role==='user'?'me':'bot');
  d.dataset.i=i;
  d.innerHTML=_msgInner(m);
  return d;
}

function _updateBot(idx){
  const log=$('#chatLog');
  const node=log.querySelector('.chat-msg[data-i="'+idx+'"]');
  if(node) node.innerHTML=_msgInner(_chat[idx]);
  log.scrollTop=log.scrollHeight;
}

function renderChat(){
  const log=$('#chatLog');
  if(!_chat.length){
    log.innerHTML='<div class="chat-empty muted">还没有对话。试试问：「硅基流动 免费额度？」「Groq 需要翻墙吗？」「字节火山引擎有哪些免费产品？」</div>';
    return;
  }
  log.innerHTML='';
  _chat.forEach((m,i)=> log.appendChild(_buildMsgEl(m,i)) );
  log.scrollTop=log.scrollHeight;
}

$('#chatSend').onclick=chatSend;
$('#chatInput').addEventListener('keydown',e=>{ if(e.key==='Enter'&&!e.shiftKey){ e.preventDefault(); chatSend(); } });
