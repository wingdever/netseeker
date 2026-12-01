// 实体库模块
import { $, esc, openNameDescModal } from './common.js';

let _entityList = [];
let _categoryList = [];

export async function loadEntityLib() {
    await loadData();
    bindEvents();
}

async function loadData() {
    try {
        const [entities, categories] = await Promise.all([
            fetch('/api/entities').then(x => x.json()).catch(() => ({ entities: [] })),
            fetch('/api/categories').then(x => x.json()).catch(() => ({ categories: [] }))
        ]);
        
        _entityList = entities.entities || [];
        _categoryList = categories.categories || [];
        
        renderTable();
        renderCategorySelect();
    } catch (e) {
        console.error('加载实体库失败:', e);
    }
}

function bindEvents() {
    // 搜索
    const search = $('#entityLibSearch');
    if (search) {
        search.oninput = () => renderTable();
    }
    
    // 添加按钮
    const addBtn = $('#addEntityBtn');
    if (addBtn) {
        addBtn.onclick = () => openNameDescModal({
            title: '➕ 添加实体',
            apiPath: '/api/entities',
            onSave: loadData
        });
    }
}

// 添加性状渲染函数
function renderTraits(traits) {
    if (!traits || !traits.length) {
        return '<span class="muted">—</span>';
    }
    
    return traits.map(t => {
        return `<span class="trait-tag">
            <b>${esc(t.trait_name)}</b>: ${esc(t.metric)}
            ${t.trait_description ? `<span class="trait-desc">(${t.trait_description})</span>` : ''}
        </span>`;
    }).join('');
}

// 修改 renderTable 函数中的表格渲染
function renderTable() {
    const tb = $('#entityLibTable tbody');
    if (!tb) return;
    
    tb.innerHTML = '';
    
    const search = $('#entityLibSearch')?.value.toLowerCase() || '';
    const filtered = _entityList.filter(e => 
        e.name.toLowerCase().includes(search) ||
        (e.description || '').toLowerCase().includes(search)
    );
    
    const count = $('#entityLibCount');
    if (count) {
        count.textContent = `${filtered.length} 条`;
    }
    
    if (!filtered.length) {
        tb.innerHTML = '<tr><td colspan="6" class="muted">暂无数据</td></tr>';  // 修改 colspan
        return;
    }
    
    filtered.forEach(entity => {
        const tr = document.createElement('tr');
        const categoryNames = entity.categories 
            ? entity.categories.map(c => c.name || '').filter(Boolean)
            : [];
        const traits = renderTraits(entity.traits);
        
        tr.innerHTML = `
            <td>${entity.id}</td>
            <td>${esc(entity.name)}</td>
            <td class="muted">${esc(entity.description || '')}</td>
            <td>
                ${categoryNames.length 
                    ? categoryNames.map(cn => `<span class="count-pill">${esc(cn)}</span>`).join(' ')
                    : '<span class="muted">—</span>'
                }
            </td>
            <td class="trait-col">${traits}</td>
            <td>
                <button class="ghost small" onclick="window.entityLib.edit(${entity.id})">编辑</button>
                <button class="danger small" onclick="window.entityLib.delete(${entity.id})">删除</button>
            </td>
        `;
        tb.appendChild(tr);
    });
}

function renderCategorySelect() {
    const select = $('#entityCategory');
    if (!select) return;
    
    select.innerHTML = '<option value="">（选择类目）</option>' +
        _categoryList.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join('');
}

async function editEntity(id) {
    const entity = _entityList.find(e => e.id === id);
    if (!entity) return;
    
    openNameDescModal({
        title: '✏️ 编辑实体',
        name: entity.name,
        description: entity.description,
        editId: id,
        apiPath: '/api/entities',
        onSave: loadData
    });
}

async function deleteEntity(id) {
    if (!confirm('确定要删除该实体吗？')) return;
    
    try {
        await fetch(`/api/entities/${id}`, { method: 'DELETE' });
        await loadData();
    } catch (e) {
        console.error('删除实体失败:', e);
        alert('删除失败');
    }
}

// 暴露全局方法
window.entityLib = {
    edit: editEntity,
    delete: deleteEntity
};