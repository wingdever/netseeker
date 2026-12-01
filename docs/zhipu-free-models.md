# 智谱免费模型清单

> 来源：[智谱 BigModel 开放平台](https://open.bigmodel.cn/) | 更新日期：2026-07-23

## 免费模型一览

| 模型 | 类型 | 上下文 | 说明 |
|------|------|--------|------|
| GLM-4.7-Flash | 大语言模型 | 128K | 最新免费文本模型，支持深度思考、工具调用 |
| GLM-4-Flash-250414 | 大语言模型 | 128K | 通用免费文本模型，多语言支持 |
| GLM-4.6V-Flash | 多模态大语言模型 | 128K | 免费视觉模型，视觉推理、工具调用 |
| GLM-4.1V-Thinking-Flash | 多模态大语言模型 | 64K | 免费视觉模型，复杂场景理解、多步骤分析 |
| GLM-4V-Flash | 多模态大语言模型 | 16K | 免费视觉模型，图像理解、多语言支持 |
| Cogview-3-Flash | 生图模型 | — | 免费文生图模型，支持多分辨率 AI 绘画 |
| CogVideoX-Flash | 视频模型 | — | 免费视频生成模型，支持文生视频/图生视频 |

> **注意**：GLM-4.5-Flash 已标记为「即将下线」，仍可用但不建议新接入。

## API 接入

- **Base URL**：`https://open.bigmodel.cn/api/paas/v4`
- **接口**：OpenAI 兼容 `/chat/completions`（对话类）、`/images/generations`（Cogview）、`/videos/generations`（CogVideoX）
- **认证**：Bearer Token，在 [API 密钥页](https://open.bigmodel.cn/usercenter/apikeys) 创建
- **模型 ID**：`glm-4.7-flash`、`glm-4-flash-250414`、`glm-4.6v-flash`、`glm-4.1v-thinking-flash`、`glm-4v-flash`、`cogview-3-flash`、`cogvideox-flash`

### 对话示例

```bash
curl https://open.bigmodel.cn/api/paas/v4/chat/completions \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "glm-4.7-flash",
    "messages": [{"role": "user", "content": "你好"}]
  }'
```

### 文生图示例

```bash
curl https://open.bigmodel.cn/api/paas/v4/images/generations \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "cogview-3-flash",
    "prompt": "一只猫坐在月亮上"
  }'
```

## 数据库映射

| free_products.id | 名称 | 类目 |
|------------------|------|------|
| 2 | GLM-4.7-flash | 大语言模型(28) |
| 6 | GLM-4-Flash-250414 | 大语言模型(28) |
| 7 | GLM-4.6V-Flash | 多模态大语言模型(33) |
| 8 | GLM-4.1V-Thinking-Flash | 多模态大语言模型(33) |
| 9 | GLM-4V-Flash | 多模态大语言模型(33) |
| 40 | Cogview-3-Flash | 生图模型(25) |
| 41 | CogVideoX-Flash | 视频模型(27) |

实体：智谱（official_sites id=21，entity_id=21）
