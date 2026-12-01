// 通用工具与共享状态（被各视图模块复用）

export const $ = (s) => document.querySelector(s);

export function esc(s){
  return (s||'').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

// 实体 / 别名 共享缓存（多模块读写）
export const store = {
  entityMap: {},     // 实体名 -> id
  entityList: [],    // [{id, entity, aliases}]
  aliasToEntity: {}, // alias -> 规范实体名
  entityAliases: {}, // 规范实体名 -> [别名...]
};

// 搜索辅助：实体名本身，或其任一别名命中查询串
export function entityMatches(entity, q){
  if(!entity) return false;
  if(entity.toLowerCase().includes(q)) return true;
  return (store.entityAliases[entity]||[]).some(a=>a.toLowerCase().includes(q));
}

// 取实体 id：已知直接返回；未知则先创建该实体再返回 id
export async function ensureEntityId(name){
  name=(name||'').trim();
  if(!name) throw new Error('请填写所属实体');
  if(store.entityMap[name]!=null) return store.entityMap[name];
  const r=await fetch('/api/entities',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({entity:name})});
  if(!r.ok) throw new Error('实体创建失败');
  const d=await r.json();
  store.entityMap[name]=d.id;
  store.entityList.push({id:d.id,entity:name,aliases:[]});
  return d.id;
}

// 拉取实体列表，填充 store 与 #entityList 自动补全
export async function loadEntityOptions(){
  try{
    const r=await fetch('/api/entities'); const d=await r.json();
    store.entityList=(d.entities||[]);
    store.entityMap={};
    store.entityList.forEach(e=>{ store.entityMap[e.entity]=e.id; });
    const list=$('#entityList'); if(!list)return;
    list.innerHTML=store.entityList.map(e=>'<option value="'+esc(e.entity)+'">').join('');
  }catch(e){}
}

// 任务台：可信度配色与文案
export function credClass(s){
  return {done:'b-done',error:'b-error',empty:'b-empty',pending:'b-pending',
          searching:'b-searching',fetching:'b-fetching',verifying:'b-verifying'}[s]||'b-pending';
}
export function credColor(v){ return v>=0.6?'var(--green)':v>=0.15?'var(--amber)':'var(--red)'; }
export function credText(v){ return v>=0.6?'高':v>=0.15?'低/单方':'未交叉验证'; }
export function _arr(x){ if(Array.isArray(x))return x; if(typeof x==='string'){try{const j=JSON.parse(x);return Array.isArray(j)?j:[];}catch(e){return [];}} return []; }

// 通用模态框控制
export function showModal(modalId) {
  const modal = $(`#${modalId}`);
  if (modal) {
    modal.classList.remove('hidden');
    document.body.style.overflow = 'hidden';
  }
}

export function hideModal(modalId) {
  const modal = $(`#${modalId}`);
  if (modal) {
    modal.classList.add('hidden');
    document.body.style.overflow = '';
  }
}

// ============ 通用编辑模态框 ============
export let _editModalConfig = null;

export function openEditModal(title, bodyHtml, saveCallback) {
  $('#editModalTitle').textContent = title;
  $('#editModalBody').innerHTML = bodyHtml;
  _editModalConfig = { saveCallback };
  showModal('editModal');
}

export function closeEditModal() {
  hideModal('editModal');
  _editModalConfig = null;
}

// ============ 通用 Name+Description 模态框 ============
// 用于实体表、类目表、性状表、关系表的添加和编辑

export let _nameDescModalConfig = null;

export function openNameDescModal(options) {
  const { 
    title,          // 模态框标题
    name,           // 当前名称（编辑时用）
    description,    // 当前描述（编辑时用）
    editId,         // 编辑ID，0表示新增
    apiPath,        // API路径，如 '/api/entities'
    onSave          // 保存成功后的回调
  } = options;

  $('#nameDescModalTitle').textContent = title;
  $('#nameDescName').value = name || '';
  $('#nameDescDesc').value = description || '';
  
  _nameDescModalConfig = { editId, apiPath, onSave };
  showModal('nameDescModal');
}

export function closeNameDescModal() {
  hideModal('nameDescModal');
  _nameDescModalConfig = null;
}

async function saveNameDesc() {
  if (!_nameDescModalConfig) return;
  
  const { editId, apiPath, onSave } = _nameDescModalConfig;
  const name = $('#nameDescName').value.trim();
  const description = $('#nameDescDesc').value.trim();
  
  if (!name) {
    alert('请填写名称');
    return;
  }

  const data = { name, description };
  
  try {
    if (editId) {
      // 编辑模式
      await fetch(`${apiPath}/${editId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
      });
    } else {
      // 新增模式
      await fetch(apiPath, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
      });
    }
    
    closeNameDescModal();
    if (onSave) onSave();
  } catch (e) {
    console.error('保存失败:', e);
    alert('保存失败');
  }
}

// 绑定模态框事件
$('#editCancel').onclick = closeEditModal;
$('#editModal').onclick = (e) => {
  if (e.target.id === 'editModal') closeEditModal();
};
$('#editSave').onclick = async () => {
  if (_editModalConfig?.saveCallback) {
    try {
      await _editModalConfig.saveCallback();
      closeEditModal();
    } catch (err) {
      alert(err.message);
    }
  }
};

// 绑定通用 Name+Description 模态框事件
$('#nameDescCancel').onclick = closeNameDescModal;
$('#nameDescModal').onclick = (e) => {
  if (e.target.id === 'nameDescModal') closeNameDescModal();
};
$('#nameDescSave').onclick = saveNameDesc;