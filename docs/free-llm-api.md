# 免费大语言模型 API（LLM API）总览

> 整理时间：2026-07-23
> 目的：盘点到 2026 年仍可获取的「免费」大语言模型 API，按国内直连 / 海外分类，并给出接入本项目（OpenAI 兼容客户端）的建议。
> 注：免费额度与政策变动频繁，以各厂商官方页面为准；本文为研究快照，非长期承诺。

## 一、结论与选型建议

本项目的 LLM 客户端做成 **OpenAI 兼容** 统一接口，因此优先选择带 ✅ 的厂商最省事（一个 `base_url` + `api_key` 即可调用）。

- 🥇 **硅基流动 SiliconFlow**：一个 key 通用 Qwen / DeepSeek / GLM / Llama 等几十款模型，国内直连，部分小模型**永久免费**。最适合作为默认驱动。
- 🥈 **智谱 GLM-4-Flash**：Flash 系列**永久免费**，中文能力强，是最稳的兜底方案。
- 🌐 海外首选 **OpenRouter / Groq**：一个 key 多模型、免信用卡；但需科学上网。

## 二、国内直连（无需翻墙，推荐）

| 厂商 | 代表模型 | 免费额度 | OpenAI 兼容 | 备注 |
|---|---|---|---|---|
| 硅基流动 SiliconFlow | Qwen、DeepSeek、GLM、Llama 等几十款 | 注册送额度 + 部分小模型永久免费 | ✅ | 聚合平台，一个 key 通用多家模型，最适合本项目 |
| 智谱 GLM | GLM-4-Flash / GLM-4-Flash-250414 | Flash 系列永久免费 | ✅ | 最稳的兜底，中文强 |
| DeepSeek | deepseek-chat / deepseek-reasoner | 新号送额度 | ✅ | 性价比高、代码强 |
| 阿里通义百炼 | Qwen-Turbo / Plus / Max | 每模型 100 万 tokens（180 天） | ✅ | 模型丰富 |
| 字节火山引擎 | Doubao 豆包系列 | 每模型 50 万 tokens | ✅ | 国内延迟低 |
| 腾讯混元 | Hunyuan-lite 等 | Hunyuan-lite 永久免费 | ✅ | 与本项目同源厂商 |
| 月之暗面 Kimi | moonshot-v1 | 注册送 15 元额度 | ✅ | 长上下文 |
| 百度千帆 | ERNIE-Speed / ERNIE-Lite | 部分模型免费 | ✅ | |

## 三、海外（需科学上网）

| 厂商 | 代表模型 | 免费额度 | OpenAI 兼容 | 备注 |
|---|---|---|---|---|
| Groq | Llama 3.3 70B、Mixtral | 免费档，速度极快 | ✅ | 延迟最低 |
| OpenRouter | 多家模型 `:free` 后缀 | 一个 key 通用，含免费模型 | ✅ | 聚合，无需信用卡 |
| Google Gemini | Gemini 2.5 Flash | 每天较高免费额度 | ⚠️ 需兼容层 | 能力强 |
| NVIDIA NIM | Nemotron、Llama 等 | 注册送 credits | ✅ | |
| Mistral | mistral-small 等 | 免费档 | ✅ | |
| Cerebras | Llama | 免费档，超快 | ✅ | |

## 四、OpenAI 兼容接入示例（Python）

绝大多数上述厂商的调用方式与 OpenAI 完全一致，仅需切换 `base_url` 与 `api_key`：

```python
from openai import OpenAI

client = OpenAI(
    api_key="你的_API_Key",
    base_url="https://api.siliconflow.cn/v1",  # 硅基流动；其他厂商改此处
)

resp = client.chat.completions.create(
    model="Qwen/Qwen2.5-7B-Instruct",        # 换成目标模型
    messages=[{"role": "user", "content": "你好，介绍一下你自己"}],
)
print(resp.choices[0].message.content)
```

本项目 `core/llm.py` 即采用该模式，通过环境变量 `NETSEEKER_LLM_API_KEY` / `NETSEEKER_LLM_BASE_URL` / `NETSEEKER_LLM_MODEL` 配置，默认回落到抽取式摘要。

## 五、注意事项

1. **额度会变动**：免费档通常限速率（RPM / TPM）且可能随时调整，生产用途请预估成本。
2. **密钥安全**：API Key 属于敏感凭据，不要写入代码仓库；用环境变量或密钥管理。
3. **合规**：调用第三方 API 需遵守其服务条款与内容政策。
4. **科学上网**：海外厂商需网络可达，国内聚合平台（硅基流动 / 智谱等）可直连。

## 六、参考来源

- https://siliconflow.cn/ （硅基流动）
- https://open.bigmodel.cn/ （智谱）
- https://platform.deepseek.com/ （DeepSeek）
- https://bazaarlink.ai/blog/best-free-llm-api-2026
- https://yangmao.ai/zh/top-free-llm-apis-2026/
- https://freeai.help/blog/2026-free-llm-api-guide-15-models
- https://klymentiev.com/blog/free-llm-api
- https://freellm.net/models/ （免费 LLM 模型目录）
- https://cloud.tencent.com/developer/article/2626756 （腾讯云：2026 大模型 API 免费额度汇总）
- https://juejin.cn/post/7664387452488810537 （2026-07 大模型 API 免费额度盘点）
- https://segmentfault.com/a/1190000048018486 （免费大模型 API 怎么选）
