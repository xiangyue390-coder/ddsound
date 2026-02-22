# LanguageVoice — 实施级产品需求文档

> 版本: v0.2 | 日期: 2026-02-22 | 状态: Draft
> 项目路径: `/Users/xiangyue/LanguageVoice`

---

## 0. 文档说明

本文档面向 AI agent team 实施，包含精确的行为规格、约束条件、边界情况和验证标准。**不包含代码示例**，避免误导实施者。实施者应自行阅读 VoiceBox 源码理解现有模式后再编码。

**VoiceBox 源码参考：** https://github.com/jamiepine/voicebox
**本地安装：** /Applications/Voicebox.app/Contents/MacOS/voicebox-server

---

## 1. 产品定义

### 1.1 一句话

用户克隆声线，AI 用该声线以目标语言进行教学交互（翻译朗读、自由对话），帮助用户沉浸式学习第二语言。

### 1.2 核心功能（按优先级）

| 优先级 | 功能 | 说明 |
|--------|------|------|
| P0 | 声线克隆 | 上传 2-30s 音频 → 创建 voice profile（VoiceBox 已有，直接复用） |
| P0 | 翻译朗读 | 用户输入文字 → LLM 翻译为目标语言 → 克隆声线朗读译文 |
| P0 | 自由对话 | 用户语音输入 → STT → LLM 用目标语言回复 → TTS 朗读回复 |
| P1 | 教学风格自定义 | 用户编写 system prompt 指令，控制 LLM 教学方式 |

### 1.3 不做

- 发音纠正/评分
- 结构化课程体系
- 学习进度追踪
- 留存机制
- Android 端
- 多用户/账号系统
- 付费功能

---

## 2. 技术基座：VoiceBox 复用清单

### 2.1 直接复用（不改或仅改配置）

以下模块从 VoiceBox 直接 fork，不修改业务逻辑：

| VoiceBox 模块 | 文件路径 | 功能 |
|--------------|---------|------|
| Voice Profile CRUD | `backend/profiles.py`, `backend/main.py` 相关端点 | 创建/编辑/删除声线，上传样本，导出导入 |
| TTS 生成核心 | `backend/tts.py`, `backend/backends/mlx_backend.py`, `backend/backends/pytorch_backend.py` | Qwen3-TTS 推理 |
| 音频处理工具 | `backend/utils/audio.py` | 音频验证（2-30s，RMS≥0.01，振幅<0.99）、归一化（目标 -20dB，peak 0.85）、格式转换 |
| 双层缓存 | `backend/utils/cache.py` | voice prompt 内存+磁盘缓存，MD5 哈希键 |
| 模型管理 | `backend/main.py` 中 `/models/*` 端点 | 模型下载、加载、卸载、进度 SSE |
| Generation 历史 | `backend/main.py` 中 `/history/*` 端点 | 生成记录 CRUD |
| 后端协议层 | `backend/backends/__init__.py` | TTSBackend / STTBackend 协议定义和工厂函数 |
| 数据库基础设施 | `backend/database.py` | SQLAlchemy + Alembic + SQLite |
| 前端 API Client | `app/src/lib/api/client.ts` | 动态 baseURL 的 HTTP 请求层 |
| 前端 Server Store | `app/src/stores/serverStore.ts` | local/remote 模式切换，serverUrl 持久化 |
| 前端 Voice Profile UI | `app/src/components/VoiceProfiles.tsx`, `VoicesTab.tsx` | 声线管理界面 |
| Tauri 桌面壳 | `tauri/src-tauri/` | Tauri 2.0 配置、bundled server 管理 |

### 2.2 需要修改的现有文件

| 文件 | 修改内容 | 修改原因 |
|------|---------|---------|
| `backend/models.py` | 所有 language 字段的正则验证，从 `^(zh\|en\|ja\|ko\|de\|fr\|ru\|pt\|es\|it)$` 扩展为包含 `yue` | 粤语支持 |
| `backend/main.py` | 注册新增的路由（chat、translate、settings） | 新功能端点 |
| `backend/transcribe.py` | STT 后端选择逻辑，支持 Qwen3-ASR | 粤语 STT + 质量提升 |
| `backend/backends/__init__.py` | get_stt_backend() 工厂函数增加 Qwen3-ASR 选项 | STT 引擎扩展 |
| `backend/server.py` | 启动参数增加 LLM 配置（base_url, api_key, model）+ 模型预加载逻辑 | LLM 集成 + 冷启动优化 |
| `app/src/components/Sidebar.tsx` | 添加"对话"和"翻译朗读"导航项 | 新页面入口 |
| `app/src/stores/serverStore.ts` | 默认 mode 改为 `'remote'`，local 作为 fallback | Mac 默认云端 |

### 2.3 需要新建的文件

| 文件 | 功能 |
|------|------|
| `backend/chat.py` | LLM 对话逻辑：调用 OpenAI 兼容 API，管理对话历史，构建 system prompt |
| `backend/translate.py` | 翻译逻辑：调用 LLM 翻译文本，编排翻译→TTS 流程 |
| `backend/llm.py` | LLM 客户端封装：OpenAI 兼容 API 调用，配置管理 |
| `backend/backends/qwen3_asr_backend.py` | Qwen3-ASR STT 后端，实现 STTBackend 协议 |
| `app/src/components/Chat/` | 对话页面 UI 组件 |
| `app/src/components/TranslateSpeak/` | 翻译朗读页面 UI 组件 |
| `app/src/components/TeachingSettings/` | 教学设置 UI 组件 |
| `app/src/stores/chatStore.ts` | 对话状态管理 |
| `app/src/stores/teachingStore.ts` | 教学设置状态管理 |
| `app/src/lib/api/chat.ts` | 对话 API 调用函数 |
| `app/src/lib/api/translate.ts` | 翻译 API 调用函数 |
| `mobile/` | React Native iOS 项目（全新） |
| `deploy/Dockerfile` | 云端部署镜像 |
| `deploy/docker-compose.yml` | 编排配置 |

---

## 3. 后端新增端点：行为规格

### 3.1 POST /translate-and-speak

**用途：** 用户输入任意语言文本，翻译为目标语言，用克隆声线朗读。

**请求参数：**

| 字段 | 类型 | 必填 | 约束 | 说明 |
|------|------|------|------|------|
| text | string | 是 | 1-5000 字符 | 原文 |
| source_language | string | 否 | 合法语言代码或 null | 源语言，null 时 LLM 自动检测 |
| target_language | string | 是 | 合法语言代码 | 目标语言 |
| profile_id | string | 是 | 有效 UUID | 声线 profile |
| model_size | string | 否 | "1.7B" 或 "0.6B"，默认 "1.7B" | TTS 模型大小 |

**合法语言代码：** zh, en, ja, ko, de, fr, ru, pt, es, it, yue

**处理流程（严格顺序）：**

1. 验证 profile_id 存在 → 不存在返回 404
2. 调用 LLM API 翻译文本（使用 backend/llm.py 封装的客户端）
   - LLM 指令：将 {text} 从 {source_language} 翻译为 {target_language}，只返回翻译结果，不要解释
   - source_language 为 null 时：指令改为"检测语言并翻译为 {target_language}"
3. 获取翻译结果文本
4. 调用 VoiceBox 已有的 TTS 生成流程（与 /generate 端点相同逻辑）：
   - 加载 voice prompt → TTS 生成 → 保存 WAV → 创建 Generation 记录
5. 返回响应

**响应字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| original_text | string | 原文 |
| translated_text | string | 译文 |
| audio_path | string | 音频路径（通过 GET /audio/{generation_id} 获取） |
| generation_id | string | 关联的 Generation 记录 ID |
| duration | float | 音频时长（秒） |

**错误情况：**

| 条件 | HTTP 状态码 | detail |
|------|-----------|--------|
| profile 不存在 | 404 | "Profile not found" |
| LLM API 调用失败 | 502 | "Translation service unavailable: {错误信息}" |
| LLM API 超时 | 504 | "Translation service timeout" |
| TTS 模型未下载 | 202 | 与 VoiceBox /generate 相同的下载中响应格式 |
| text 为空或超长 | 422 | Pydantic 验证错误（FastAPI 自动处理） |

**LLM API 超时阈值：** 30 秒

---

### 3.2 POST /chat（SSE 流式端点）

**用途：** 与 AI 语言老师进行对话。采用 Server-Sent Events 流式响应，降低用户感知延迟。

**请求参数：**

| 字段 | 类型 | 必填 | 约束 | 说明 |
|------|------|------|------|------|
| message | string | 是 | 1-2000 字符 | 用户消息 |
| target_language | string | 是 | 合法语言代码 | 目标语言 |
| native_language | string | 是 | 合法语言代码 | 用户母语 |
| profile_id | string | 是 | 有效 UUID | 声线 profile |
| conversation_id | string | 否 | 有效 UUID 或 null | 对话 ID，null 创建新对话 |
| teaching_style | string | 否 | 最大 1000 字符 | 教学风格指令（覆盖全局设置） |
| model_size | string | 否 | "1.7B" 或 "0.6B"，默认 "1.7B" | TTS 模型大小 |

**响应格式：** `Content-Type: text/event-stream`（SSE）

**SSE 事件流（按顺序发射）：**

| 事件类型 | data 内容 | 说明 |
|---------|-----------|------|
| `conversation` | `{"conversation_id": "uuid"}` | 首个事件，返回对话 ID（新建或已有） |
| `text_delta` | `{"delta": "こん"}` | LLM 流式文本片段，前端实时拼接显示 |
| `text_done` | `{"full_text": "こんにちは！...", "message_id": "uuid"}` | LLM 文本生成完毕 |
| `audio_done` | `{"generation_id": "uuid", "duration": 2.3}` | TTS 音频生成完毕，前端可开始播放 |
| `error` | `{"code": 502, "detail": "..."}` | 错误事件 |

**处理流程（流式）：**

1. 验证 profile_id 存在 → 不存在发射 error 事件并结束
2. 创建/加载对话 → 发射 `conversation` 事件
3. 保存用户消息到 Message 表（role="user"）
4. 构建 LLM 请求（system prompt + 历史 + 用户消息）
5. **流式调用 LLM API**（使用 `stream=True`）→ 逐 token 发射 `text_delta` 事件
6. LLM 完成 → 发射 `text_done` 事件，保存完整回复到 Message 表
7. **在同一 SSE 连接内启动 TTS 生成**（用完整回复文本）→ 保存音频 → 创建 Generation → 发射 `audio_done` 事件（注意：TTS 不是独立的后台任务，而是在同一个 SSE 响应生成器中顺序执行。SSE 连接保持打开直到 TTS 完成并发射 audio_done。分句 TTS 模式下，第一句可在 LLM 仍在生成后续文本时并行开始 TTS）
8. 更新 Message 记录的 audio_path 和 generation_id
9. 关闭 SSE 连接

**分句 TTS（长回复优化）：**

当 LLM 回复超过 100 个字符时，启用分句 TTS：
- 分句算法：用正则表达式按终结标点分割文本。匹配模式：`[。！？.!?]+` — 即遇到一个或多个终结标点时切分。切分后去除空白句子。不需要 NLTK 或其他 NLP 库，简单正则足够覆盖中/英/日/韩/粤语场景
- 每个句子独立 TTS 生成
- 第一句生成完毕立即发射 `audio_chunk` 事件，前端可开始播放
- 后续句子依次生成，依次发射 `audio_chunk`
- 所有句子完成后发射 `audio_done`（包含合并后的完整音频 generation_id）

分句 TTS 的 SSE 事件补充：

| 事件类型 | data 内容 | 说明 |
|---------|-----------|------|
| `audio_chunk` | `{"chunk_index": 0, "generation_id": "uuid", "duration": 1.2, "text": "こんにちは！"}` | 单句音频就绪 |
| `audio_done` | `{"generation_id": "uuid-merged", "duration": 5.1, "chunk_count": 3}` | 全部音频就绪 |

**前端音频播放队列（必须实现）：**

不能直接用 `new Audio(url).play()` 播放每个 chunk——多段音频会重叠或断裂。必须实现一个播放队列机制：

- 维护一个 FIFO 队列（数组），收到 `audio_chunk` 事件时将 audio URL 压入队列
- 队列消费者逻辑：
  - 当前无正在播放的音频 → 从队列头取出并播放
  - 当前音频播放完毕（`onended` 回调）→ 从队列头取出下一段并播放
  - 队列为空且当前播放完毕 → 进入空闲状态，等待新 chunk 入队
- 第一个 chunk 入队时立即触发播放（不等待后续 chunk）
- 收到 `audio_done` → 标记流结束，队列消费完毕后显示"重新播放完整音频"按钮
- 预加载优化：当前 chunk 播放中时，可提前 fetch 队列中下一个 chunk 的音频数据，减少衔接间隙

**Chunk 衔接消除咔哒声（必须）：**

分句 TTS 的每个 chunk 独立推理生成，前一段末尾采样值与后一段开头采样值几乎不可能对齐，波形阶跃会产生可听的"咔哒"声（click/pop）。

解决方案：使用 Web Audio API 的 GainNode 对每个 chunk 做微量淡入淡出：
- 每个 chunk 播放时，头部 5ms 线性淡入（gain 0→1），尾部 5ms 线性淡出（gain 1→0）
- 5ms 人耳完全感知不到音量变化，但足以消除波形阶跃
- 实现方式：通过 AudioContext + GainNode + linearRampToValueAtTime 控制，不能用简单的 `new Audio()` — 播放队列本身就应基于 Web Audio API 构建
- iOS 端（React Native）使用 expo-audio 的等效处理：在后端生成侧做首尾 fade 更可靠（见下方后端补充）

**后端补充（可选但推荐）：** 在 TTS 生成每个 chunk 后，对 WAV 音频数据的首尾各 5ms 采样做线性衰减处理（乘以 0→1 和 1→0 的斜坡），这样即使前端不做处理也不会有 click。此逻辑加在分句 TTS 的音频后处理步骤中，完整音频（非分句）不需要。

**SSE 错误处理约束：**

SSE 响应一旦以 HTTP 200 开始发送，后端无法再更改 HTTP 状态码。因此所有流中错误必须通过 SSE 事件传递，不能抛 HTTPException。

**错误分两类：**

**A. 流开始前的错误**（可用 HTTP 状态码）：
- 在发射第一个 SSE 事件之前，如果 profile_id 无效或请求参数不合法，直接返回 HTTP 4xx JSON 响应（不进入 SSE 模式）

**B. 流开始后的错误**（只能用 SSE error 事件）：
- LLM 流式过程中断、TTS 生成失败等，必须发射 `error` 事件然后关闭连接
- 事件格式：`event: error\ndata: {"code": 502, "detail": "Chat service unavailable: connection reset"}\n\n`
- 前端收到 `error` 事件后：停止打字指示器，在消息气泡中显示错误提示（Toast 或内联），标记该消息为失败状态，允许用户重试

**错误码定义：**

| 条件 | code | detail | 阶段 |
|------|------|--------|------|
| profile 不存在 | 404 | "Profile not found" | 流前（HTTP 404） |
| 参数验证失败 | 422 | Pydantic 错误 | 流前（HTTP 422） |
| conversation 不存在 | 404 | "Conversation not found" | 流前（HTTP 404） |
| LLM API 失败 | 502 | "Chat service unavailable: {错误信息}" | 流中（SSE error） |
| LLM API 超时 | 504 | "Chat service timeout" | 流中（SSE error） |
| TTS 生成失败 | 500 | "TTS generation failed: {错误信息}" | 流中（SSE error） |
| TTS 模型未下载 | 202 | "Model downloading" | 流前（HTTP 202） |

**对话历史上限：** 最近 50 条消息。超过时，保留 system prompt + 最近 50 条。

**SSE 心跳与超时保护：**

LLM 生成 + 分句 TTS 可能持续较长时间（10-30 秒甚至更久）。在此期间如果没有数据传输，Nginx（默认 proxy_read_timeout=60s）或浏览器可能误判连接超时并断开。

- **后端心跳：** 在 SSE 流中，如果距上一次事件发射超过 15 秒，自动发送 SSE 注释行 `: heartbeat\n\n`（SSE 规范中以冒号开头的行是注释，客户端 EventSource 会忽略但保持连接活跃）
- **心跳时机：** 主要发生在 TTS 生成阶段（LLM 流式输出通常不会有 15 秒间隙，但 TTS 分句生成每句可能需要数秒）
- **Nginx 配置（deploy/nginx.conf）：** 必须设置 `proxy_read_timeout 300s`（5 分钟）和 `proxy_buffering off`（SSE 不能缓冲）

**前端断线重连：**

在 `app/src/stores/chatStore.ts` 中：
- 如果 SSE 连接意外断开（非 `audio_done` 或 `error` 事件后的正常关闭），且消息处于 loading 状态：
  - UI 显示"连接中断，正在重试..."提示
  - 自动重试一次（重发 POST /chat 请求，同一个 conversation_id）
  - 重试仍失败 → 显示"连接失败，请检查网络"，提供手动重试按钮
- 不自动无限重试（防止风暴）

**fallback：** 如果客户端不支持 SSE（如简单 curl 测试），增加查询参数 `?stream=false`，回退到同步 JSON 响应（与原始设计一致，返回完整 JSON）。

---

### 3.3 GET /chat/conversations

**用途：** 列出所有对话。

**查询参数：**

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| limit | int | 否 | 20 | 每页数量，最大 100 |
| offset | int | 否 | 0 | 偏移量 |

**响应：** 对话列表，按 updated_at 降序。每条包含：id, profile_id, target_language, native_language, teaching_style, message_count（消息数）, last_message_preview（最新消息前 100 字符）, created_at, updated_at。

---

### 3.4 GET /chat/conversations/{conversation_id}

**用途：** 获取对话详情和消息列表。

**查询参数：**

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| limit | int | 否 | 50 | 消息数量 |
| before_id | string | 否 | null | 分页游标，返回此消息之前的消息 |

**响应：** 对话元数据 + 消息数组。消息按 created_at 升序。每条消息包含：id, role, content, audio_path（可 null）, generation_id（可 null）, created_at。

**不存在返回 404。**

---

### 3.5 LLM System Prompt 模板

语言老师模板内容（纯文本，非代码）：

> 你是一位友好耐心的语言老师。用户的母语是 {native_language}，正在学习 {target_language}。
>
> 规则：
> - 主要用 {target_language} 与用户交流
> - 用户听不懂时用 {native_language} 简要解释
> - 保持对话自然、口语化
> - 不要进行发音纠正
> - 根据用户水平自动调整难度
>
> 用户的教学偏好：{teaching_style}

其中 {native_language} 和 {target_language} 用语言全名（如 "English", "日本語", "粤语"）而非代码。

需要一个语言代码到全名的映射：zh→中文, en→English, ja→日本語, ko→한국어, de→Deutsch, fr→Français, ru→Русский, pt→Português, es→Español, it→Italiano, yue→粤語。

**粤语特殊处理（target_language="yue" 时追加规则）：**

当目标语言是粤语时，system prompt 额外追加以下指令：

> 重要：你必须使用粤语口语书面化形式回复，而不是标准书面中文。例如：
> - 用"唔"而非"不"
> - 用"嘅"而非"的"
> - 用"咩"而非"什么"
> - 用"点解"而非"为什么"
> - 用"冇"而非"没有"
> - 用"佢"而非"他/她"
> - 用"嗰个"而非"那个"
> - 用"啲"而非"一些"
>
> 这是为了让 TTS 引擎生成地道的粤语发音。如果你用标准书面中文回复，TTS 会读成普通话而非粤语。

这条规则的原因：Qwen3-TTS 的粤语推理效果高度依赖输入文本是否为粤语口语书面化。标准书面中文输入会导致 TTS 输出偏向普通话，而非粤语。LLM 必须先把内容"转写"为粤语口语形式，TTS 才能读出地道粤语。

**翻译端点同理：** `/translate-and-speak` 当 target_language="yue" 时，翻译的 LLM 指令也需要明确要求用粤语口语书面化形式翻译，而非标准书面中文。

---

### 3.6 PUT /settings/teaching

**用途：** 保存全局教学设置。

**请求参数：**

| 字段 | 类型 | 必填 | 约束 | 说明 |
|------|------|------|------|------|
| native_language | string | 否 | 合法语言代码 | 母语 |
| target_language | string | 否 | 合法语言代码 | 目标语言 |
| teaching_style | string | 否 | 最大 1000 字符 | 教学风格 |
| llm_base_url | string | 否 | 合法 URL | LLM API 地址 |
| llm_api_key | string | 否 | 非空字符串 | LLM API 密钥 |
| llm_model | string | 否 | 非空字符串 | LLM 模型名称 |

**行为：** 部分更新（PATCH 语义）。只更新传入的字段，未传入的保持不变。

**存储：** TeachingSettings 表中只有一行记录（全局设置）。首次写入时创建，之后更新。

**llm_api_key 存储：** 明文存储（MVP 阶段，不做加密）。

**GET /settings/teaching：** 返回当前设置。api_key 返回时脱敏（只显示前 4 位 + 后 4 位）。

---

### 3.7 POST /transcribe（修改现有端点）

**修改内容：** 增加可选参数 `engine`。

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| file | UploadFile | 是 | — | 音频文件 |
| language | string | 否 | null（自动检测） | 语言代码 |
| engine | string | 否 | "auto" | STT 引擎："auto", "whisper", "qwen3-asr" |

**engine="auto" 行为：**
- 如果 language="yue"（粤语）：使用 Qwen3-ASR
- 否则：使用 Qwen3-ASR（默认优先，因为质量更好）
- 如果 Qwen3-ASR 不可用（模型未下载）：fallback 到 Whisper

---

## 4. 数据模型新增

### 4.1 Conversation 表

| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| id | String | PK, UUID 自动生成 | 对话 ID |
| profile_id | String | FK → profiles.id, NOT NULL | 使用的声线 |
| target_language | String | NOT NULL | 目标语言代码 |
| native_language | String | NOT NULL | 母语代码 |
| teaching_style | Text | 可 NULL | 该对话的教学风格指令 |
| created_at | DateTime | 自动生成 | 创建时间 |
| updated_at | DateTime | 自动更新 | 最后更新时间 |

### 4.2 Message 表

| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| id | String | PK, UUID 自动生成 | 消息 ID |
| conversation_id | String | FK → conversations.id, NOT NULL | 所属对话 |
| role | String | NOT NULL, "user" 或 "assistant" | 角色 |
| content | Text | NOT NULL | 文字内容 |
| audio_path | String | 可 NULL | 音频文件路径（仅 assistant 消息有） |
| generation_id | String | FK → generations.id, 可 NULL | 关联的 TTS 生成记录 |
| created_at | DateTime | 自动生成 | 创建时间 |

### 4.3 TeachingSettings 表

| 列 | 类型 | 约束 | 说明 |
|----|------|------|------|
| id | String | PK, 固定值 "default" | 单行记录 |
| native_language | String | 默认 "en" | 母语 |
| target_language | String | 默认 "zh" | 目标语言 |
| teaching_style | Text | 可 NULL | 教学风格指令 |
| llm_base_url | String | 可 NULL | LLM API 地址 |
| llm_api_key | String | 可 NULL | LLM API 密钥 |
| llm_model | String | 可 NULL | LLM 模型名称 |
| created_at | DateTime | 自动生成 | |
| updated_at | DateTime | 自动更新 | |

### 4.4 SQLite 并发安全（必须）

**问题：** FastAPI 是异步框架，SSE 流式端点会长时间持有连接。在此期间如果其他请求同时写数据库（如保存对话记录和 TTS 历史并发写入），SQLite 默认模式下会产生 `database is locked` 错误。

**必须在 backend/database.py 中做两件事：**

1. **启用 WAL 模式（Write-Ahead Logging）：** 在创建 engine 时通过 `connect_args` 或 `pool_events` 执行 `PRAGMA journal_mode=WAL`。WAL 模式允许读写并发，大幅减少锁冲突。
2. **设置 `check_same_thread=False`：** SQLite 默认只允许创建它的线程访问，但 FastAPI 的异步执行可能跨线程。连接参数必须包含 `check_same_thread=False`。
3. **设置忙等待超时：** `PRAGMA busy_timeout=5000`（5 秒），避免在短暂锁冲突时立即报错。

**验证方法：** 启动后端后，用两个终端同时发送请求（一个 POST /chat，一个 POST /translate-and-speak），确认不出现 `database is locked`。

### 4.5 数据库迁移

使用 Alembic（VoiceBox 已有配置）创建迁移脚本，新增以上三张表。不修改现有表结构（除了 language 正则验证在 Pydantic 模型层修改，不影响数据库列）。

**Alembic + SQLite 批量迁移模式（必须）：**

SQLite 不支持标准的 ALTER TABLE 操作（如 DROP COLUMN、修改字段约束、重命名列等）。如果不配置批量模式，未来任何 schema 变更都会导致 Alembic 迁移报错。

必须在 `alembic/env.py` 中配置 `render_as_batch=True`：
- 在 `run_migrations_online()` 函数的 `context.configure()` 调用中添加该参数
- 同样在 `run_migrations_offline()` 中添加
- 该模式让 Alembic 用"创建新表→拷贝数据→删除旧表→重命名新表"的方式执行 ALTER TABLE，绕过 SQLite 限制

**迁移脚本生成后的强制自查（必须）：**

即便配置了 `render_as_batch=True`，手写或 autogenerate 的迁移脚本中仍可能出现直接使用全局 `op` 命令修改表结构的代码（如 `op.add_column()`、`op.drop_column()`、`op.alter_column()`）。这些操作在 SQLite 中不稳定或直接报错。

**规则：** 每个迁移脚本中，所有涉及修改已有表结构的操作（添加列、删除列、修改列、添加外键等）必须包裹在 `with op.batch_alter_table('table_name') as batch_op:` 上下文中，通过 `batch_op` 对象执行操作。严禁直接使用全局 `op.add_column()`、`op.drop_column()` 等命令修改 SQLite 表。

**例外：** `op.create_table()` 和 `op.drop_table()` 是创建/删除整张表，不涉及 ALTER TABLE，可以直接使用全局 `op`。

**验证方法：** 迁移脚本生成后，检查文件中是否存在 `op.add_column`、`op.drop_column`、`op.alter_column`、`op.create_foreign_key` 等直接调用。如果存在且不在 `batch_alter_table` 上下文内，必须修正。

### 4.5 TeachingSettings 种子数据（必须）

TeachingSettings 表是单行记录模式（id="default"）。**必须在 Alembic 迁移脚本中或 init_db 函数中硬编码插入这条初始记录**，否则新安装的用户打开页面时，前端 `GET /settings/teaching` 会因找不到记录而报错。

种子数据：

| 字段 | 初始值 |
|------|--------|
| id | "default" |
| native_language | "en" |
| target_language | "zh" |
| teaching_style | null |
| llm_base_url | "https://api.chr1.com/v1" |
| llm_api_key | "sk-yANfIyHAqkMxQu84grf9dunBVZRpoQ9oR4UPYMk8PtJl8L6D" |
| llm_model | "gemini-2.5-flash" |

**插入方式选择：** 推荐在 `backend/database.py` 的 `init_db()` 函数中（在 `create_all()` 之后），检查 TeachingSettings 是否存在，不存在则插入种子数据。这比 Alembic data migration 更可靠，因为每次应用启动都会执行。

### 4.6 Pydantic 版本约束

**后端统一使用 Pydantic V2。** VoiceBox 的 requirements.txt 依赖 `pydantic>=2.0`。

实施者必须注意以下 V1 → V2 差异，**严禁使用 V1 语法**：

| 场景 | Pydantic V1（禁止） | Pydantic V2（使用） |
|------|---------------------|---------------------|
| 模型转 dict | `.dict()` | `.model_dump()` |
| 模型转 JSON | `.json()` | `.model_dump_json()` |
| 从 dict 构建 | `.parse_obj(data)` | `.model_validate(data)` |
| 从 JSON 构建 | `.parse_raw(json_str)` | `.model_validate_json(json_str)` |
| Schema 导出 | `.schema()` | `.model_json_schema()` |
| 字段验证器 | `@validator` | `@field_validator` |
| 根验证器 | `@root_validator` | `@model_validator` |
| Config 类 | `class Config:` | `model_config = ConfigDict(...)` |
| Optional 字段 | `Optional[str] = None` | `Optional[str] = None`（相同，但注意 V2 的 strict mode） |

**在 backend/models.py 文件头部添加注释标注 Pydantic 版本**，作为实施者提示。

---

## 5. LLM 客户端封装（backend/llm.py）

### 5.1 职责

- 封装 OpenAI 兼容 API 调用
- 从 TeachingSettings 读取配置（base_url, api_key, model）
- 也支持从环境变量读取配置（优先级：API 参数 > 数据库设置 > 环境变量）
- 同时支持从 server.py 启动参数传入

### 5.2 配置优先级

1. 数据库 TeachingSettings 中的值（用户在 UI 设置的）
2. 环境变量：`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`
3. server.py 启动参数：`--llm-base-url`, `--llm-api-key`, `--llm-model`

如果三层都没有配置，相关端点返回 503 "LLM not configured"。

### 5.3 默认配置值（MVP）

| 配置项 | 默认值 |
|--------|--------|
| LLM_BASE_URL | https://api.chr1.com/v1 |
| LLM_API_KEY | sk-yANfIyHAqkMxQu84grf9dunBVZRpoQ9oR4UPYMk8PtJl8L6D |
| LLM_MODEL | gemini-2.5-flash |

这些值应作为环境变量默认值或写入 TeachingSettings 的初始种子数据。用户可在 UI 中修改。API 提供方（api.chr1.com）兼容 OpenAI 格式，支持多种模型可选。

### 5.4 行为约束

- 使用 `openai` Python SDK（AsyncOpenAI）
- 请求超时：30 秒
- 不做重试（MVP 阶段，让错误直接暴露）
- 错误向上抛出，由端点统一处理为 502/504

---

## 6. Qwen3-ASR 集成（backend/backends/qwen3_asr_backend.py）

### 6.1 依赖

- pip 包名：`qwen-asr`（注意不是 qwen3-asr）
- MLX 版本（Apple Silicon）：`mlx-qwen3-asr`（moona3k 的 MLX 移植）
- 模型：Qwen/Qwen3-ASR-1.7B（默认）, Qwen/Qwen3-ASR-0.6B

### 6.2 实现要求

- 实现 VoiceBox 已有的 STTBackend 协议（load_model, transcribe, unload_model, is_loaded）
- transcribe 方法签名和返回值类型与 Whisper 后端完全一致：接收 audio_path 和可选 language，返回 string
- 平台检测：Apple Silicon 用 MLX 版本，其他用 PyTorch 版本（复用 VoiceBox 的 platform_detect.py 逻辑）

### 6.3 音频格式处理与万能适配器

**核心问题：** 不同客户端上传的音频格式不同：
- 桌面端浏览器（MediaRecorder）：通常生成 `audio/webm`（Opus 编码）
- iOS（expo-audio）：可能生成 `audio/x-caf`、`audio/m4a`（AAC 编码）
- 用户手动上传：可能是 `mp3`、`flac`、`ogg` 等任意格式

但 Qwen3-ASR 严格要求 **16kHz Mono WAV（PCM）** 输入。

**方案：在 backend/utils/audio.py 中新增 normalize_to_wav() 函数**

该函数作为所有音频输入的统一预处理入口：

- 输入：任意音频文件流（UploadFile 的 bytes 或文件路径）
- 输出：16kHz Mono WAV 文件路径（临时文件）
- 处理步骤：
  1. 检测输入格式（通过 file header magic bytes 或 librosa 自动检测）
  2. 解码音频（librosa.load 支持 wav/mp3/flac/ogg；webm/m4a/caf 需要 ffmpeg）
  3. 重采样到 16kHz
  4. 转为 Mono
  5. 保存为 WAV（PCM 16-bit）到临时文件
  6. 返回临时文件路径

**ffmpeg 依赖：** librosa 底层依赖 soundfile，但 soundfile 不支持 webm/m4a/caf。需要确保系统安装了 ffmpeg，librosa 会自动调用。Docker 镜像中必须包含 ffmpeg（`apt-get install ffmpeg`）。

**调用位置：**
- `POST /transcribe` 端点在调用 STT 之前，先将上传文件通过 normalize_to_wav() 转换
- `POST /profiles/{id}/samples` 端点在保存样本之前同理（VoiceBox 已有 validate_reference_audio，需要在之前加一步格式转换）

**VoiceBox 已有的 load_audio() 默认输出 24kHz**，normalize_to_wav() 与其不同（输出 16kHz），二者并存：
- load_audio()：给 TTS 用（24kHz）
- normalize_to_wav()：给 STT 用（16kHz）+ 通用格式适配

### 6.4 语言代码映射

Qwen3-ASR 的语言代码可能与 VoiceBox 不同。需要确认映射：
- VoiceBox 用 "zh" → Qwen3-ASR 用 "zh"
- VoiceBox 用 "yue" → Qwen3-ASR 用 "yue"
- 其他语言代码需验证兼容性

### 6.5 工厂函数修改

`backend/backends/__init__.py` 中 `get_stt_backend()` 修改：
- 增加参数 `engine: str = "auto"`
- engine="auto" 时默认返回 Qwen3-ASR 后端
- engine="whisper" 时返回 Whisper 后端
- Qwen3-ASR 后端加载失败时 fallback 到 Whisper，记录 warning 日志

---

## 6.5 GPU 推理并发控制与显存管理

### 6.5.1 问题

Qwen3-TTS 1.7B + Qwen3-ASR 1.7B 同时加载时，静态显存占用可控。但存在两个风险：

1. **并发竞争：** 多个请求同时推理（如用户同时在手机和电脑上操作，或 TTS 和 STT 同时触发），会导致显存 OOM 或推理错乱
2. **KV Cache 泄漏：** Qwen3 系列模型推理时产生 KV Cache，长时间运行不清理会导致显存缓慢增长

**注意：** 云端 GPU 不限定为 4090，可能是任何支持 CUDA 的 GPU（如 A100、H100、L40S 等）。方案必须是 GPU 型号无关的。

### 6.5.2 方案：asyncio.Semaphore

在 `backend/backends/__init__.py` 中增加推理信号量：

- TTS 推理信号量：并发上限 1（TTS 生成是 GPU 密集型，不允许并行）
- STT 推理信号量：并发上限 1（同理）
- TTS 和 STT 使用各自独立的信号量（允许 TTS 和 STT 同时各跑一个）

**信号量必须是全局单例（严禁在请求 handler 中创建局部信号量）：**

- `tts_semaphore` 和 `stt_semaphore` 必须在模块级别初始化（`backend/backends/__init__.py` 中的模块全局变量），或在 FastAPI `app.state` 上挂载（`app.state.tts_semaphore`）
- 所有 API 请求必须竞争同一把锁。如果每个请求 handler 内部各自 `asyncio.Semaphore(1)`，并发控制完全失效，多请求同时推理将导致 GPU OOM
- 推荐方式：在 `backend/backends/__init__.py` 中定义模块级变量，各端点文件 import 使用；或在 FastAPI lifespan 中初始化并挂到 `app.state`

**行为：**
- 当信号量已满时，后续请求排队等待（asyncio 自动处理）
- 排队超过 60 秒的请求返回 503 "Server busy, please try again"
- 日志记录排队事件：WARNING 级别，包含等待时间

### 6.5.3 显存管理与 KV Cache 清理

**每次推理完成后：**
- 调用 PyTorch 的 CUDA 缓存清理（`torch.cuda.empty_cache()`）释放未使用的显存
- 这不会卸载模型权重，只清理临时的推理缓存（KV Cache、中间激活等）

**定期显存健康检查（/debug/config 增加字段）：**

| 字段 | 说明 |
|------|------|
| gpu_name | string — GPU 型号名称 |
| gpu_vram_total_mb | float — 总显存（MB） |
| gpu_vram_used_mb | float — 已用显存（MB） |
| gpu_vram_free_mb | float — 可用显存（MB） |
| gpu_vram_usage_percent | float — 显存使用率（%） |
| tts_semaphore_available | int — TTS 信号量当前可用数 |
| stt_semaphore_available | int — STT 信号量当前可用数 |
| tts_queue_length | int — TTS 排队请求数 |
| stt_queue_length | int — STT 排队请求数 |
| inference_count_since_start | int — 启动以来的总推理次数 |

**显存保护阈值：**
- 如果显存使用率 > 90%：日志记录 WARNING，在 `/health` 中标记 `vram_pressure: true`
- 如果显存使用率 > 95%：拒绝新的推理请求（返回 503 "GPU memory pressure, please retry later"），并尝试 `torch.cuda.empty_cache()`
- 阈值可通过环境变量 `VRAM_WARNING_THRESHOLD`（默认 0.9）和 `VRAM_CRITICAL_THRESHOLD`（默认 0.95）配置

**MLX 后端（Apple Silicon）：** MLX 使用统一内存，没有 CUDA 的 KV Cache 问题，但仍应在推理完成后调用 `mx.metal.clear_cache()`（如果可用）。显存监控字段在 MLX 模式下返回系统内存使用情况。

---

## 6.6 模型预加载（Warm-up）

### 问题

Qwen3-TTS 1.7B 从磁盘加载到 GPU 需要 20-30 秒。如果不预加载，第一个用户请求会触发加载，加上推理时间，极大概率超过信号量的 60 秒排队超时限制，直接返回 503。

VoiceBox 的现有行为：模型通过 `POST /models/load` 手动触发加载，或在第一次 `/generate` 请求时懒加载。这对语言学习产品的体验不可接受。

### 方案

**服务启动时自动预加载 TTS 和 STT 模型。**

在 `backend/server.py` 或 `backend/main.py` 的 FastAPI `startup` 事件（或 `lifespan`）中：

1. 检查 TTS 模型是否已下载到本地缓存 → 已下载则立即加载
2. 检查 STT 模型是否已下载 → 已下载则立即加载
3. 如果模型未下载：记录 WARNING 日志，不阻塞启动，但在 `/health` 端点中标记 `models_ready: false`
4. 预加载完成后记录 INFO 日志，包含加载耗时

**预加载期间的请求处理：**
- `/health` 返回 `{"status": "warming_up", "models_ready": false}` 而非 `{"status": "ok"}`
- 其他需要模型的端点（/generate, /chat, /translate-and-speak, /transcribe）：返回 503 `"Server is warming up, models are loading. Please retry in {estimated_seconds} seconds"`
- 客户端（前端）在连接云端时，先轮询 `/health` 直到 `models_ready: true`，再启用功能按钮

**预加载配置（环境变量）：**

| 变量 | 默认值 | 说明 |
|------|--------|------|
| PRELOAD_TTS | true | 启动时预加载 TTS 模型 |
| PRELOAD_STT | true | 启动时预加载 STT 模型 |
| PRELOAD_TTS_SIZE | "1.7B" | 预加载的 TTS 模型大小 |
| PRELOAD_STT_ENGINE | "auto" | 预加载的 STT 引擎 |

**本地开发时可设 PRELOAD_TTS=false 跳过预加载，加速启动。**

---

## 6.7 Voice Profile 生命周期与删除策略

### 6.7.1 核心原则

**音频文件与 Profile 生命周期解耦。** 已生成的音频文件是独立的产物，不因 Profile 删除而消失。

### 6.7.2 删除 Profile 时的行为

当用户删除一个 Voice Profile 时：

1. **Profile 记录**：从 profiles 表中删除
2. **Profile 样本音频**：删除 `data/profiles/{profile_id}/` 目录下所有文件
3. **Voice prompt 缓存**：清除 `data/cache/combined_{profile_id}_*.wav`
4. **已生成的音频文件**：**保留**。`data/generations/` 下已生成的 WAV 不删除
5. **Generation 历史记录**：**保留**。generations 表中的记录不删除，profile_id 自动置 NULL（通过外键 ON DELETE SET NULL）
6. **对话记录**：**保留**。conversations 和 messages 表记录不删除
7. **对话中的旧音频**：**可正常播放**（音频文件还在）

### 6.7.3 删除后的功能限制

| 操作 | Profile 存在 | Profile 已删除 |
|------|-------------|---------------|
| 播放已有消息音频 | 正常 | **正常**（文件还在） |
| 查看对话历史 | 正常 | **正常** |
| 在该对话中发送新消息 | 正常 | **报错 404**（/chat 端点验证 profile_id） |
| 创建新对话选择该 Profile | 正常 | **不显示**（前端 profile 列表已无此项） |

### 6.7.4 前端处理

- 对话列表中，如果关联的 profile 已删除，显示 profile 名称为 "[已删除的声线]"
- 进入该对话后，禁用发送按钮，显示提示"关联的声线已删除，请创建新对话"
- 旧消息的播放按钮正常可用

### 6.7.5 数据库外键

Conversation 和 Generation 表的 profile_id 外键设置 **`ON DELETE SET NULL`**（不是 CASCADE DELETE）。profile 删除时，关联记录的 profile_id 自动置 NULL，数据保留。这避免了悬挂引用（dangling foreign key），在关系模型中更规范。

因此 Conversation 和 Generation 表的 profile_id 列必须是 **nullable**（允许 NULL）。

前端通过 `profile_id IS NULL` 判断关联声线已删除，显示"[已删除的声线]"。profiles.py 的删除逻辑只需删除 profile 记录和样本文件，外键 SET NULL 由数据库自动处理。

---

## 7. 粤语支持：端到端行为

### 7.1 粤语 TTS

- 语言代码：`yue`
- Qwen3-TTS 支持粤语作为中文方言之一
- 调用 TTS generate 时：language="yue"，instruct 参数可附加 "speak in Cantonese"
- 质量可能不理想（已知 GitHub issue #141），接受现状

### 7.2 粤语 STT

- Qwen3-ASR 支持粤语（22 种中文方言之一）
- Whisper 对粤语支持弱
- 当 language="yue" 时，自动选择 Qwen3-ASR
- Qwen3-ASR 支持 language=None 自动检测（准确率 97.9%），也可显式指定 language="yue"

### 7.3 粤语对话

用户设置 target_language="yue" 时：
- LLM system prompt 中 target_language 显示为 "粤語"
- **LLM 回复必须用粤语口语书面化形式**（唔、嘅、咩、冇、佢等），而非标准书面中文（见 3.5 节粤语特殊处理）
- TTS 用 language="yue" 朗读
- STT 用 Qwen3-ASR + language="yue" 识别用户粤语输入
- **关键依赖链：** LLM 输出粤语口语文本 → TTS 读出地道粤语。如果 LLM 输出标准中文，TTS 会读成普通话

---

## 8. 前端修改：桌面端（Fork VoiceBox）

### 8.1 serverStore 修改

- 默认 mode 从 `'local'` 改为 `'remote'`
- 默认 serverUrl 改为云端地址（可配置）
- 当 remote 连接失败时，自动 fallback 到 local（127.0.0.1:17493）
- UI 中保留手动切换 local/remote 的开关

### 8.2 新增路由/页面

在 VoiceBox 已有的路由系统中新增：

| 路由 | 组件 | 说明 |
|------|------|------|
| /chat | Chat/ | 对话主页面 |
| /chat/:conversationId | Chat/ | 特定对话 |
| /translate | TranslateSpeak/ | 翻译朗读页面 |
| /settings/teaching | TeachingSettings/ | 教学设置 |

### 8.3 Sidebar 修改

在 VoiceBox 已有的 Sidebar 中添加导航项，插入位置在现有项之前（对话和翻译是主要功能）：

1. **对话**（/chat）— 新增，放在最上方
2. **翻译朗读**（/translate）— 新增
3. 声线管理 — VoiceBox 已有
4. 历史记录 — VoiceBox 已有
5. 设置 — VoiceBox 已有（扩展教学设置子页面）
6. 模型管理 — VoiceBox 已有

### 8.4 对话页面 UI 规格

**布局：** 经典聊天界面，上方消息列表 + 下方输入区。

**顶部栏：**
- 声线选择下拉框（显示已有 voice profile 列表）
- 目标语言选择下拉框
- 新建对话按钮

**消息列表：**
- 用户消息：右对齐，显示文字
- 助手消息：左对齐，显示文字 + 播放按钮
- 播放按钮点击：通过 GET /audio/{generation_id} 获取 WAV 并播放
- 消息按时间升序排列
- 滚动到底部自动加载

**输入区：**
- 文字输入框 + 发送按钮
- 录音按钮（按住录音，松开发送）
  - 录音使用浏览器 MediaRecorder API（VoiceBox 已有录音能力）
  - 录音结束后调用 POST /transcribe → 获取文字 → 自动发送到 POST /chat

**音频自动播放解锁（Audio Priming，移动端必须）：**

iOS Safari / Chrome 以及所有移动浏览器对自动播放有严格限制：`Audio.play()` 必须在用户手势（click/touch）的同步调用栈内首次触发。如果用户点击"发送"后经过 5 秒 LLM 思考才收到第一个 `audio_chunk`，浏览器会因失去用户手势关联而**静默拒绝播放**（无报错、无异常，极难 debug）。

**解决方案：** 在用户点击"发送"按钮或"松开录音"的**瞬间**（click/touchend 事件处理函数内），同步执行以下操作：
- 创建或复用一个 `AudioContext` 实例
- 播放一个 0.1 秒的静音音频 buffer（全零 PCM 数据）
- 这会"解锁"该 AudioContext 的播放权限，后续异步播放不再受限

该逻辑同时适用于桌面端 Tauri（内嵌 WebView）和 iOS React Native（如使用 WebView 播放）。React Native 原生 expo-audio 不受此限制，但仍建议统一处理。

**打字机效果平滑度控制：**

SSE 推送的 `text_delta` 速率极不稳定（LLM burst 可达每秒上百 token），直接渲染会导致页面闪烁和滚动跳动。

要求实现**字符展示缓冲区**：
- `text_delta` 到达后先压入缓冲区（字符串拼接）
- 渲染定时器以固定速率从缓冲区取字符并追加到 UI（每秒 15-20 个字符，即每 50-66ms 追加一个字符）
- 如果缓冲区积压过多（>200 字符），适当加速渲染（每秒 40 字符）以防延迟过大
- 收到 `text_done` 事件后，立即 flush 缓冲区中所有剩余字符
- 配合 CSS `scroll-behavior: smooth` 和自动滚动锁定底部（用户手动上滚时暂停自动滚动）

**流式交互行为（匹配 SSE 端点）：**
- 用户点击发送 → 立即播放静音片段（Audio Priming）→ 显示空的助手消息气泡 + 打字指示器
- 收到 `text_delta` → 压入缓冲区 → 定时器平滑渲染到气泡中
- 收到 `text_done` → flush 缓冲区，文字最终化
- 收到 `audio_chunk`（第一个）→ 通过已解锁的 AudioContext 自动播放
- 收到后续 `audio_chunk` → 压入音频播放队列，无缝衔接
- 收到 `audio_done` → 显示"重新播放"按钮
- 收到 `error` → 显示错误提示（Toast），移除打字指示器，标记消息为失败

**状态管理（chatStore）：**
- conversations: 对话列表
- currentConversationId: 当前对话 ID
- messages: 当前对话的消息列表
- isLoading: 是否在等待 LLM 回复
- isRecording: 是否在录音

### 8.5 翻译朗读页面 UI 规格

**布局：** 上下分栏。

**上栏：**
- 声线选择下拉框
- 目标语言选择下拉框
- 文本输入区（textarea，最大 5000 字符）
- "翻译并朗读"按钮

**下栏（翻译结果，初始隐藏）：**
- 原文显示
- 译文显示（可编辑，编辑后可重新生成语音）
- 播放按钮
- 重新生成按钮

**行为：**
- 点击"翻译并朗读" → 调用 POST /translate-and-speak → 显示结果 + 自动播放
- 编辑译文后点击重新生成 → 调用 POST /generate（VoiceBox 已有端点，直接传编辑后的译文）

### 8.6 教学设置页面 UI 规格

**位置：** 在 VoiceBox 已有的设置页面中新增 tab 或子页面。

**字段：**
- 母语选择（下拉框，11 种语言）
- 目标语言选择（下拉框，11 种语言）
- 教学风格（textarea，占位符提示示例）
- LLM API 地址（输入框）
- LLM API 密钥（密码输入框）
- LLM 模型名称（输入框）
- 保存按钮

**预设教学风格模板（下拉可选）：**
- 日常对话："像朋友一样用目标语言和我聊天"
- 情景模拟："扮演不同角色和我进行场景对话"
- 朗读教学："给我读文章并逐句解释"
- 自定义：用户自由编写

---

## 9. 移动端：React Native iOS

### 9.1 技术选型

- React Native + Expo（managed workflow）
- 音频录制：expo-audio
- 状态管理：Zustand（与桌面端保持一致）
- HTTP 请求：fetch（与桌面端 API client 逻辑可共享）

### 9.2 固定行为

- iOS 端**只走云端**，没有本地推理选项
- 不需要 Tauri
- serverUrl 固定为云端地址，不提供 local/remote 切换

### 9.3 页面结构

底部 Tab Bar 导航：

| Tab | 对应页面 | 说明 |
|-----|---------|------|
| 对话 | ChatScreen | 与桌面端功能一致 |
| 翻译 | TranslateScreen | 翻译朗读 |
| 声线 | ProfilesScreen | 声线管理（创建、上传样本） |
| 设置 | SettingsScreen | 教学设置 + LLM 配置 |

### 9.4 共享代码策略

桌面端和移动端可共享：
- API 调用函数（纯 TypeScript，无 DOM/Tauri 依赖）
- Zustand store 定义（纯逻辑）
- 类型定义

不共享：
- UI 组件（React DOM vs React Native）
- 音频录制/播放实现
- 导航/路由

建议将共享代码提取到 `shared/` 目录或 monorepo 的共享 package。

### 9.5 Shared 目录纯净性约束（必须）

**`shared/` 目录中的所有代码严禁使用以下 API：**

| 禁止类别 | 具体禁止项 | 原因 |
|---------|-----------|------|
| 浏览器 API | `window`, `document`, `localStorage`, `sessionStorage`, `navigator`, `DOM` 操作 | React Native 中不存在 |
| Node.js 原生模块 | `fs`, `path`, `os`, `child_process`, `crypto`（Node 版） | React Native 中不存在 |
| Tauri API | `@tauri-apps/*` 任何导入 | 移动端无 Tauri 运行时 |
| Web 专属库 | `react-dom`, `react-router-dom` 等 DOM 绑定库 | 与 React Native 不兼容 |

**允许使用：**
- 纯 TypeScript 类型定义和逻辑
- `fetch`（React Native 和浏览器均原生支持）
- 跨平台第三方库（如 `zustand`、`zod`）
- `Platform` 判断（如需条件逻辑，通过依赖注入而非直接引用平台 API）

**验证方法：** `shared/` 目录完成后，在 CI 或手动检查中 grep 以上禁止项，确保零匹配。实施者完成 shared/ 代码后必须执行此检查。

---

## 10. 云端部署

### 10.1 部署目标

将 VoiceBox 后端（FastAPI + Qwen3-TTS + Qwen3-ASR）部署到 GPU 云服务器，供 iOS 端和 Mac 端（默认模式）使用。

### 10.2 推荐平台

**MVP 阶段：RunPod**
- RTX 4090，$0.35-0.39/小时
- 足够运行 Qwen3-TTS 1.7B + Qwen3-ASR 1.7B
- 支持 Docker 部署

### 10.3 Docker 镜像规格

- 基础镜像：nvidia/cuda + Python 3.12
- 安装：VoiceBox backend 依赖 + qwen-asr + openai SDK
- 暴露端口：8000
- 启动命令：FastAPI server，--host 0.0.0.0 --port 8000
- 环境变量：LLM_BASE_URL, LLM_API_KEY, LLM_MODEL
- 数据目录：挂载持久卷到 /data

### 10.4 API 访问保护

**问题：** 云端后端暴露在公网上，LLM API key 明文存在数据库中，GPU 算力和 LLM 额度可能被扫描器盗刷。

**方案：强制 API Secret Header**

- 环境变量 `LANGUAGEVOICE_SECRET`：在 Docker 启动时配置，随机生成的长字符串
- 所有 API 请求必须携带 Header：`X-LanguageVoice-Secret: {secret_value}`
- 缺少或不匹配时返回 401 Unauthorized

**实现方式：** FastAPI middleware，在所有端点之前校验。

**豁免端点（不需要 secret）：**
- `GET /health` — 健康检查需要公开

**客户端配置：**
- 桌面端：在 serverStore 中增加 `apiSecret` 字段，随 serverUrl 一起配置
- iOS 端：在设置中配置，或编译时内置
- 所有 API 请求的 HTTP header 中附加 `X-LanguageVoice-Secret`

**当 LANGUAGEVOICE_SECRET 环境变量未设置时：** 不启用 header 校验（向后兼容本地开发模式）。

**CORS：** 保持 allow_origins=["*"]（MVP 阶段）

---

## 11. 项目结构

```
/Users/xiangyue/LanguageVoice/
├── app/                          # macOS 桌面端前端（Fork VoiceBox /app）
├── tauri/                        # Tauri 桌面壳（Fork VoiceBox /tauri）
├── backend/                      # 后端（Fork VoiceBox /backend + 扩展）
├── mobile/                       # iOS React Native（新建）
├── shared/                       # 桌面端和移动端共享代码（新建）
│   ├── types/                    # TypeScript 类型定义
│   ├── api/                      # API 调用函数
│   └── stores/                   # Zustand store 逻辑
├── deploy/                       # 云端部署配置（新建）
│   ├── Dockerfile
│   └── docker-compose.yml
├── Makefile                      # Fork VoiceBox Makefile，扩展
└── README.md
```

---

## 11.1 实施防护规则（Implementation Guardrails）

以下规则面向 AI agent 实施者，防止常见的实现陷阱。

### 11.1.1 文件 IO 原子写入

**所有音频写盘操作必须使用原子写入模式：**

- 先用 `tempfile.NamedTemporaryFile(delete=False)` 写入临时文件
- 确认写入完整（文件关闭无异常）后，用 `os.replace(temp_path, target_path)` 原子移动到目标路径
- `os.replace` 是 POSIX 原子操作，保证目标路径要么是完整的旧文件，要么是完整的新文件，不会出现半截文件

**原因：** TTS 推理过程中如果发生中断（信号量超时、GPU OOM、进程被杀），直接写目标路径会留下损坏的 WAV 文件。下游播放时会报错或产生噪音。

**适用位置：**
- `backend/tts.py` 或 backends 中的 `save_audio()` 调用
- `backend/profiles.py` 中保存 voice prompt 合并音频
- 任何 WAV 文件写盘操作

### 11.1.2 Pydantic V2 模型配置

**所有新增的 Pydantic 模型必须配置 `extra='ignore'`：**

- Pydantic V2 默认 `extra='forbid'`，会在收到未知字段时返回 422
- 前后端版本迭代不同步时（如前端先上线了新字段，或旧版客户端传了已废弃字段），`extra='forbid'` 会导致请求失败
- `extra='ignore'` 静默忽略未知字段，提供向前和向后兼容性

**配置方式：** 在每个新增 Pydantic model 中使用 `model_config = ConfigDict(extra='ignore')`

**注意：** VoiceBox 已有的模型可能没有设置此选项。只在新增模型上强制要求，不修改 VoiceBox 原有模型（避免引入副作用）。

### 11.1.3 开发环境 Mock 模式

**当环境变量 `ENV=dev` 时，调试端点应支持 Mock 模式：**

- `GET /debug/llm-test`：跳过真实 API 调用，直接返回 `{"success": true, "response_text": "[MOCK] OK", "latency_ms": 0}`
- `GET /debug/tts-test`：跳过 TTS 推理，返回一个预存的 1 秒静音 WAV 的 generation_id
- `POST /debug/stt-test`：跳过 STT 推理，返回 `{"success": true, "text": "[MOCK] transcribed text", "engine_used": "mock"}`

**Mock 不影响正式端点**（/chat, /translate-and-speak, /generate, /transcribe 始终走真实逻辑）。Mock 仅用于调试端点，节省开发阶段的 API token 和 GPU 时间。

**ENV 环境变量默认值：**
- 未设置时默认 `"production"`
- 显式设置 `ENV=dev` 时启用 Mock 和额外的调试日志

---

## 12. 可观测性与调试

每一步实施完成后，必须有明确的方式验证其正确性。本节定义了每个模块的可观测性要求。

### 12.1 日志规范

**所有新增模块必须使用 Python logging 模块，日志格式与 VoiceBox 保持一致（VoiceBox 用 logging 输出到 stderr）。**

**日志级别使用规则：**
- **DEBUG**：函数入口/出口、参数值、中间状态（如"LLM 请求构建完成，消息数: 12"）
- **INFO**：关键业务事件（如"翻译完成: zh→en, 原文长度 120, 译文长度 85"、"对话创建: conv_id=xxx"）
- **WARNING**：非致命异常（如"Qwen3-ASR 不可用，fallback 到 Whisper"）
- **ERROR**：操作失败（如"LLM API 调用失败: 401 Unauthorized"）

**每个新增文件的日志 logger 命名规则：** 使用模块路径，如 `backend.llm`、`backend.chat`、`backend.translate`、`backend.backends.qwen3_asr_backend`。

### 12.2 每步关键日志点

**backend/llm.py：**
- DEBUG：每次 LLM 调用的完整请求参数（model, message 数量, system prompt 长度, 超时时间）
- DEBUG：LLM 响应的 token 用量（prompt_tokens, completion_tokens）和延迟（毫秒）
- INFO：LLM 调用成功，响应长度 N 字符
- ERROR：LLM 调用失败，记录 HTTP 状态码、错误消息、base_url（脱敏 api_key）

**backend/translate.py：**
- INFO：翻译请求 — 原文语言、目标语言、原文长度
- INFO：翻译完成 — 译文长度、LLM 延迟
- INFO：TTS 生成完成 — generation_id、音频时长
- ERROR：翻译失败 — 阶段（翻译/TTS）、错误信息

**backend/chat.py：**
- INFO：对话请求 — conversation_id（新建/已有）、profile_id、目标语言
- DEBUG：对话历史加载 — 消息数量、是否截断
- INFO：LLM 回复完成 — 回复长度、延迟
- INFO：TTS 生成完成 — generation_id、音频时长
- ERROR：对话失败 — 阶段（LLM/TTS）、错误信息

**backend/backends/qwen3_asr_backend.py：**
- INFO：模型加载 — 模型名称、平台（MLX/PyTorch）、耗时
- INFO：转录完成 — 音频时长、转录文本长度、推理耗时
- WARNING：fallback 事件 — 原因（模型未下载/加载失败）
- DEBUG：音频重采样 — 原始采样率、目标采样率

### 12.3 调试端点

**GET /debug/config（仅开发模式）**

返回当前系统配置状态，用于快速排查问题：

| 字段 | 说明 |
|------|------|
| llm_configured | bool — LLM API 是否已配置 |
| llm_base_url | string — LLM API 地址（完整显示） |
| llm_model | string — 当前模型名称 |
| llm_api_key_set | bool — API key 是否已设置（不显示值） |
| tts_model_loaded | bool — TTS 模型是否已加载 |
| tts_model_size | string — 已加载的模型大小 |
| stt_engine | string — 当前 STT 引擎名称 |
| stt_model_loaded | bool — STT 模型是否已加载 |
| supported_languages | list — 支持的语言代码列表 |
| database_path | string — 数据库文件路径 |
| data_dir | string — 数据目录路径 |
| platform | string — "mlx" 或 "pytorch" |
| config_source | dict — 每个配置项的来源（"database" / "env" / "cli_arg" / "default"） |

**该端点的启用条件：** 环境变量 `DEBUG=1` 或启动参数 `--debug`。生产环境不暴露。

**GET /debug/llm-test**

快速测试 LLM API 连通性：
- 发送一条简单的测试消息（"Reply with OK"）到 LLM API
- 返回：success（bool）、response_text、latency_ms、error（如失败）
- 超时 10 秒

**GET /debug/tts-test?text=hello&language=en&profile_id=xxx**

快速测试 TTS 流水线：
- 用指定 profile 生成一段短音频
- 返回：success（bool）、generation_id、duration、latency_ms、error（如失败）

**GET /debug/stt-test（POST，上传音频文件）**

快速测试 STT 流水线：
- 转录上传的音频
- 返回：success（bool）、text、engine_used（"whisper" / "qwen3-asr"）、latency_ms、error（如失败）

### 12.4 每步实施后的验证方法

以下是实施者完成每一步后必须执行的验证命令/方式：

**Phase 1 Step 1（Fork VoiceBox）：**
- 验证：进入 /Users/xiangyue/LanguageVoice/backend，执行 `python -c "from main import app; print('OK')"` 确认导入无错

**Phase 1 Step 2（添加 yue 语言代码）：**
- 验证：用 curl 调用 POST /generate，传 language="yue" → 不报 422 验证错误（可以报其他错如无 profile）
- 验证：传 language="xyz" → 报 422

**Phase 1 Step 3（backend/llm.py）：**
- 验证：调用 GET /debug/llm-test → 返回 success=true，response 包含 "OK"
- 验证：把 api_key 改错 → 调用 /debug/llm-test → 返回 success=false，error 包含 401 或 auth 相关信息
- 验证：日志中可见 DEBUG 级别的 LLM 请求/响应信息

**Phase 1 Step 4（TeachingSettings）：**
- 验证：PUT /settings/teaching 写入配置 → GET /settings/teaching 能读回（api_key 脱敏）
- 验证：PUT 只传 native_language → 其他字段不变

**Phase 1 Step 5（/translate-and-speak）：**
- 前提：需要有一个 voice profile（手动通过 VoiceBox 已有 API 创建）和已加载的 TTS 模型
- 验证：curl POST /translate-and-speak，传中文 + target_language=en + profile_id → 返回 translated_text（英文）+ generation_id
- 验证：curl GET /audio/{generation_id} → 能下载 WAV 文件
- 验证：日志中可见翻译耗时和 TTS 耗时

**Phase 1 Step 6-7（Conversation/Message + /chat）：**
- 验证：curl POST /chat，conversation_id=null → 返回新的 conversation_id + reply_text + audio
- 验证：用同一个 conversation_id 再发一条 → 回复能体现上下文（如第一条问"你好"，第二条问"你叫什么"，回复会延续）
- 验证：GET /chat/conversations → 列表包含刚创建的对话
- 验证：GET /chat/conversations/{id} → 包含完整消息列表
- 验证：日志中可见每步耗时

**Phase 1 Step 8（Alembic 迁移）：**
- 验证：`alembic upgrade head` 无报错
- 验证：用 sqlite3 打开数据库，`.tables` 能看到 conversations、messages、teaching_settings 三张新表

**Phase 2（Qwen3-ASR）：**
- 验证：POST /debug/stt-test，上传英文音频 → engine_used="qwen3-asr"，text 正确
- 验证：POST /transcribe?engine=whisper → engine_used="whisper"
- 验证：POST /transcribe?language=yue → engine_used="qwen3-asr"
- 验证：Qwen3-ASR 模型未下载时 → fallback 到 whisper，日志有 WARNING

**Phase 3（前端）：**
- 验证：桌面端启动后 Sidebar 显示"对话"和"翻译"入口
- 验证：点击"对话" → 进入聊天页面，能选择 profile 和语言
- 验证：发送消息 → 等待 → 收到回复文字 + 自动播放音频
- 验证：点击"翻译" → 输入文本 → 点击翻译并朗读 → 显示译文 + 播放音频
- 验证：设置页面能保存 LLM 配置

**Phase 4（云端部署）：**
- 验证：`docker build` 成功
- 验证：curl http://{cloud_ip}:8000/health → 200
- 验证：curl http://{cloud_ip}:8000/debug/config → 所有组件状态
- 验证：curl http://{cloud_ip}:8000/debug/llm-test → success=true

### 12.5 请求追踪

**每个请求生成唯一 request_id：**
- 在 FastAPI middleware 中为每个请求生成 UUID request_id
- request_id 包含在所有日志行中（格式：`[{request_id}] {message}`）
- request_id 包含在响应 header 中：`X-Request-ID: {uuid}`
- 当请求跨越多个异步步骤（LLM → TTS）时，同一个 request_id 贯穿所有日志

**这样当某个请求失败时，用 request_id 在日志中 grep 即可看到完整链路。**

### 12.6 耗时计量

**每个关键操作记录耗时（毫秒），写入日志并包含在调试端点响应中：**

| 操作 | 日志标签 |
|------|---------|
| LLM API 调用 | `llm_latency_ms` |
| TTS 生成（不含模型加载） | `tts_latency_ms` |
| STT 转录 | `stt_latency_ms` |
| 翻译端点总耗时 | `translate_total_ms` |
| 对话端点总耗时 | `chat_total_ms` |
| Voice prompt 加载 | `voice_prompt_latency_ms` |
| Voice prompt 缓存命中 | `voice_prompt_cache_hit: true/false` |

---

## 13. 验证标准（按功能，与 12.4 互补——此处为功能维度，12.4 为步骤维度）

### 12.1 声线克隆

- [ ] 上传 2 秒音频 → 成功创建 profile
- [ ] 上传 30 秒音频 → 成功创建 profile
- [ ] 上传 1 秒音频 → 返回验证错误
- [ ] 上传 31 秒音频 → 返回验证错误
- [ ] 基于 profile 生成 TTS → 音频与原声线相似

### 12.2 翻译朗读

- [ ] 输入中文 + 目标语言英语 → 返回英文翻译 + 音频
- [ ] 输入英文 + 目标语言日语 → 返回日文翻译 + 音频
- [ ] 输入文本 + 目标语言粤语 → 返回粤语翻译 + 音频（质量可接受）
- [ ] source_language 为 null → LLM 自动检测源语言
- [ ] profile_id 无效 → 404
- [ ] LLM API 不可用 → 502
- [ ] 音频可通过 GET /audio/{id} 正常播放
- [ ] 前端点击播放 → 听到克隆声线朗读译文

### 12.3 自由对话

- [ ] 发送文字消息 → 收到 LLM 回复 + 音频
- [ ] conversation_id 为 null → 创建新对话
- [ ] 在已有对话中发送 → 保持上下文连贯
- [ ] 对话历史超过 50 条 → 只发送最近 50 条给 LLM
- [ ] 语音录制 → STT 转文字 → 自动发送 → 收到回复
- [ ] 粤语语音录制 → Qwen3-ASR 正确识别
- [ ] 前端自动播放回复音频

### 12.4 教学设置

- [ ] 保存 LLM 配置 → 后续对话/翻译使用新配置
- [ ] API key 脱敏显示（前 4 + 后 4）
- [ ] 不配置 LLM → /chat 和 /translate-and-speak 返回 503
- [ ] 教学风格影响 LLM 回复风格

### 12.5 粤语端到端

- [ ] 母语中文 + 目标语言粤语 + 对话 → AI 用粤语回复 + TTS 朗读
- [ ] 输入中文文本 + 翻译为粤语 → 翻译 + 朗读
- [ ] 粤语语音输入 → Qwen3-ASR 正确转文字

### 12.6 云端部署

- [ ] Docker 镜像构建成功
- [ ] 部署到 RunPod → /health 返回 200
- [ ] iOS 端连接云端 → 翻译朗读功能正常
- [ ] iOS 端连接云端 → 对话功能正常
- [ ] Mac 端默认连接云端 → 功能正常
- [ ] Mac 端云端不可用 → 自动 fallback 到本地

### 12.7 移动端

- [ ] iOS app 启动无崩溃
- [ ] 声线创建流程完整（录音 → 上传 → 保存）
- [ ] 对话页面功能完整
- [ ] 翻译朗读页面功能完整
- [ ] 音频播放正常

---

## 14. 实施顺序（依赖关系，每步含验证检查点见 12.4）

```
Phase 1: 后端核心（无前端依赖）
  1. Fork VoiceBox → /Users/xiangyue/LanguageVoice
  2. 修改 models.py 添加 yue 语言代码
  3. 新建 backend/llm.py（LLM 客户端封装）
  4. 新建 TeachingSettings 数据模型 + API 端点
  5. 新建 backend/translate.py + POST /translate-and-speak 端点
  6. 新建 Conversation/Message 数据模型
  7. 新建 backend/chat.py + POST /chat 端点 + 对话历史端点
  8. Alembic 迁移脚本

Phase 2: Qwen3-ASR 集成（可与 Phase 1 并行）
  9. 新建 backend/backends/qwen3_asr_backend.py
  10. 修改 backends/__init__.py 工厂函数
  11. 修改 transcribe 端点支持 engine 参数

Phase 3: 桌面端前端
  12. 修改 Sidebar 添加导航项
  13. 新建对话页面组件 + chatStore
  14. 新建翻译朗读页面组件
  15. 新建教学设置页面组件 + teachingStore
  16. 修改 serverStore 默认 remote

Phase 4: 云端部署
  17. 编写 Dockerfile
  18. 部署到 RunPod
  19. 验证端到端

Phase 5: iOS 移动端
  20. 初始化 React Native + Expo 项目
  21. 提取 shared/ 代码
  22. 实现 iOS 四个页面
  23. 端到端验证
```

**关键依赖：**
- Phase 3 依赖 Phase 1（前端需要后端 API）
- Phase 4 依赖 Phase 1 + 2（部署完整后端）
- Phase 5 依赖 Phase 4（iOS 需要云端）
- Phase 1 和 Phase 2 可并行
