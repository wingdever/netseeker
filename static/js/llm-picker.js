// LLM 模型切换器：加载模型列表 + 下拉选择 + 切换持久化

import { $ } from './common.js';

export async function loadLlmModels(){
  const sel=$('#llmModel');
  if(!sel) return;
  try{
    const r=await fetch('/api/llm/models');
    if(!r.ok) return;
    const data=await r.json();

    // 按 provider 分组生成 optgroup
    const groups={};
    for(const m of (data.models||[])){
      const pid=m.provider_id||'default';
      if(!groups[pid]) groups[pid]={label:m.provider||pid, items:[]};
      groups[pid].items.push(m);
    }

    sel.innerHTML='';
    for(const pid of Object.keys(groups)){
      const g=groups[pid];
      const og=document.createElement('optgroup');
      og.label=g.label;
      for(const m of g.items){
        const opt=document.createElement('option');
        opt.value=m.key;
        opt.textContent=m.model_name;
        opt.selected=!!m.active;
        og.appendChild(opt);
      }
      sel.appendChild(og);
    }

    // 确保有选中项
    if(!sel.value && sel.options.length>0){
      sel.selectedIndex=0;
    }
  }catch(e){
    sel.innerHTML='<option>加载模型失败</option>';
  }

  // 切换时持久化到后端
  sel.onchange=async()=>{
    const key=sel.value;
    if(!key) return;
    try{
      const r=await fetch('/api/llm/switch',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({key})
      });
      if(r.ok){
        const data=await r.json();
        // 可选：显示当前模型提示
        const tip=$('#llmTip');
        if(tip && data.active){
          tip.textContent='当前模型：'+data.active.provider+' / '+data.active.model_name;
          tip.classList.remove('hidden');
          clearTimeout(window._llmTipTimer);
          window._llmTipTimer=setTimeout(()=>tip.classList.add('hidden'),3000);
        }
      }
    }catch(e){}
  };
}
