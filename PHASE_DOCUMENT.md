# LanguageVoice 实施里程碑与技术规约文档（Phase Document）

> 版本：v1.0  
> 依据文档：`PRD.md`（v0.2，2026-02-22）  
> 项目根目录：`/Users/xiangyue/LanguageVoice`

---

## 1. 文档范围与实施原则

### 1.1 范围

本文件覆盖以下阶段：
- Phase 1（后端核心）
- Phase 2（Qwen3-ASR 集成）
- Phase 3（桌面端前端）
- Phase 5（iOS 移动端）

**明确排除：Phase 4（云端部署）**。

### 1.2 依赖关系

- Phase 1 与 Phase 2 可并行。
- Phase 3 依赖 Phase 1（前端需要后端 API）。
- Phase 5 依赖云端后端可用（本文件不展开部署过程，但保留客户端对云端接口的验收要求）。

### 1.3 总体交付目标

LanguageVoice 的 MVP 交付目标：
1. 用户可创建声线（复用 VoiceBox）。
2. 可完成“翻译并朗读”（LLM 翻译 + TTS）。
3. 可完成“自由对话”（STT/文本输入 + LLM + TTS，支持 SSE 流式体验）。
4. 桌面端与 iOS 端具备统一的业务能力与共享逻辑层。

---

## 2. 分阶段目标与任务拆解

## 2.1 Phase 1 — 后端核心（无前端依赖）

### 2.1.1 阶段目标

建立可独立运行的后端核心能力：
- 粤语语言码扩展。
- LLM 客户端与教学设置配置链路。
- 翻译朗读端点。
- 对话与消息存储模型 + SSE 对话端点。
- Alembic 迁移与 SQLite 兼容策略。

### 2.1.2 核心任务（文件路径 + 预期行为）

| 子任务 | 涉及文件路径 | 预期行为 |
|---|---|---|
| Fork VoiceBox 并跑通后端导入 | `backend/main.py` 及 VoiceBox 既有后端结构 | `from main import app` 成功，无导入错误 |
| 扩展语言码 yue | `backend/models.py` | 所有 language 正则验证支持 `yue`，非法码继续返回 422 |
| 新建 LLM 客户端 | `backend/llm.py` | 提供 OpenAI 兼容调用；超时 30s；配置优先级为 API 参数 > DB > ENV/CLI |
| 教学设置单例模型与接口 | `backend/models.py`, `backend/main.py`（settings 路由） | `PUT /settings/teaching` 具备部分更新语义；`GET` 返回脱敏 key |
| 翻译朗读端点 | `backend/translate.py`, `backend/main.py` | `POST /translate-and-speak` 严格按“先翻译后 TTS”顺序，返回 `translated_text + generation_id` |
| 会话模型与接口 | `backend/models.py`, `backend/chat.py`, `backend/main.py` | `POST /chat` 支持 SSE；会话可创建、续写、查询历史 |
| SQLite 并发安全 | `backend/database.py` | 启用 WAL + `check_same_thread=False` + `busy_timeout=5000`，降低 `database is locked` |
| 迁移脚本与批量模式 | `alembic/env.py`, `backend/alembic/versions/*`（实际目录按 Fork 结构） | `render_as_batch=True`（online/offline）；涉及 ALTER 的操作必须通过 `batch_alter_table` |
| TeachingSettings 种子数据 | `backend/database.py`（推荐）或迁移脚本 | 启动后确保存在 `id="default"` 的单行记录 |

### 2.1.3 阶段验收结果

- 后端具备翻译朗读、自由对话、教学设置、对话历史的完整 API 链路。
- SQLite 在 SSE 场景下具备基础并发安全。
- 数据模型和迁移满足后续扩展需要。

---

## 2.2 Phase 2 — Qwen3-ASR 集成

### 2.2.1 阶段目标

建立“多来源音频 -> 统一 16kHz WAV -> Qwen3-ASR 转录”的稳定链路，并保证 Whisper 回退路径可用。

### 2.2.2 核心任务（文件路径 + 预期行为）

| 子任务 | 涉及文件路径 | 预期行为 |
|---|---|---|
| 实现 Qwen3-ASR 后端 | `backend/backends/qwen3_asr_backend.py` | 满足 `STTBackend` 协议，接口行为与 Whisper 一致 |
| 修改 STT 工厂 | `backend/backends/__init__.py` | 支持 `engine=auto/whisper/qwen3-asr`；Qwen 不可用时 warning + fallback |
| 转录端点扩展 | `backend/transcribe.py` | `POST /transcribe` 支持 `engine` 参数，`language=yue` 优先 Qwen3-ASR |
| 音频规范化适配 | `backend/utils/audio.py` | 新增 `normalize_to_wav()`，统一输出 `16kHz Mono WAV PCM16` |
| 接入规范化流程 | `backend/transcribe.py`, `backend/profiles.py` | 上传音频在 STT/样本保存前先做格式归一化 |
| 并发推理控制 | `backend/backends/__init__.py` | TTS/STT 各自独立的全局 `asyncio.Semaphore(1)`；排队超时 60s 返回 503 |

### 2.2.3 阶段验收结果

- 粤语语音转录质量优先走 Qwen3-ASR。
- 混合音频格式（webm/m4a/caf 等）可稳定输入 STT。
- 高并发下通过全局信号量降低 GPU 冲突风险。

---

## 2.3 Phase 3 — 桌面端前端（Fork VoiceBox）

### 2.3.1 阶段目标

在保留 VoiceBox 既有能力的前提下，补齐 LanguageVoice 的三大页面链路：对话、翻译朗读、教学设置。

### 2.3.2 核心任务（文件路径 + 预期行为）

| 子任务 | 涉及文件路径 | 预期行为 |
|---|---|---|
| serverStore 默认远端化 | `app/src/stores/serverStore.ts` | 默认 `remote`，远端失败自动 fallback 到 `local` |
| Sidebar 新导航 | `app/src/components/Sidebar.tsx` | 顶部新增“对话”“翻译朗读”入口 |
| Chat 页面与状态管理 | `app/src/components/Chat/`, `app/src/stores/chatStore.ts`, `app/src/lib/api/chat.ts` | 支持消息流、录音转写、自动播放、会话切换 |
| TranslateSpeak 页面 | `app/src/components/TranslateSpeak/`, `app/src/lib/api/translate.ts` | 输入文本 -> 翻译并朗读 -> 展示译文并可复播/重生成 |
| TeachingSettings 页面 | `app/src/components/TeachingSettings/`, `app/src/stores/teachingStore.ts` | 保存并读取教学偏好与 LLM 配置 |
| SSE 前端协同 | Chat 相关组件与 store | 处理 `conversation/text_delta/text_done/audio_chunk/audio_done/error` 全事件流 |
| 音频队列播放机制 | Chat 播放控制模块 | 严禁多实例 `new Audio()` 并发重叠；FIFO 队列按 `onended` 串行播放 |

### 2.3.3 交互体验硬约束

- 发送消息时先做 Audio Priming（解锁自动播放）。
- `text_delta` 通过缓冲区平滑渲染，避免抖动。
- 长回复场景下支持分句音频 chunk 无缝衔接。

---

## 2.4 Phase 5 — iOS 移动端（React Native + Expo）

### 2.4.1 阶段目标

构建 iOS 客户端并复用共享逻辑，提供与桌面端一致的核心学习流程。

### 2.4.2 核心任务（文件路径 + 预期行为）

| 子任务 | 涉及文件路径 | 预期行为 |
|---|---|---|
| 初始化移动端工程 | `mobile/` | React Native + Expo 工程可启动 |
| 固定云端连接策略 | `mobile/*` 配置与网络层 | iOS 仅走云端 serverUrl，不提供 local/remote 切换 |
| 建立四页结构 | `mobile/` 页面模块（ChatScreen/TranslateScreen/ProfilesScreen/SettingsScreen） | Tab Bar 四页可导航，功能与桌面端对齐 |
| 提取共享逻辑 | `shared/types`, `shared/api`, `shared/stores` | 业务逻辑复用，UI 与平台 API 不进入 shared |
| 语音流程适配 | `mobile/` 音频录制/播放模块 | 录音上传转写、播放回复音频链路可用 |

### 2.4.3 阶段验收结果

- iOS 可完成：声线管理、对话、翻译朗读、设置。
- 与桌面端共享类型/API/store，降低多端维护成本。

---

## 3. 技术契约（全局必须遵守）

## 3.1 并发与资源契约（全局单例信号量）

1. `tts_semaphore`、`stt_semaphore` 必须是**全局单例**（模块级或 `app.state`）。
2. 禁止在请求 handler 内创建局部 `Semaphore(1)`。
3. 排队超时阈值 60s，超时返回 503。
4. 推理后执行缓存清理：
   - PyTorch：`torch.cuda.empty_cache()`
   - MLX：`mx.metal.clear_cache()`（可用时）

## 3.2 数据与模型契约（Pydantic V2）

1. 后端统一使用 Pydantic V2。
2. 禁止 V1 接口：`.dict()` / `@validator` / `class Config` 等。
3. 新增模型强制：`model_config = ConfigDict(extra='ignore')`。
4. 新增核心表：`Conversation`、`Message`、`TeachingSettings`。
5. 语言码白名单必须覆盖：`zh,en,ja,ko,de,fr,ru,pt,es,it,yue`。

## 3.3 数据库契约（SQLite + Alembic）

1. `backend/database.py`：WAL、`check_same_thread=False`、`busy_timeout=5000`。
2. `alembic/env.py`：online/offline 均设置 `render_as_batch=True`。
3. 涉及 ALTER 的迁移操作必须在 `with op.batch_alter_table(...) as batch_op:`。
4. 仅 `op.create_table()` / `op.drop_table()` 可直接使用全局 `op`。
5. `TeachingSettings(id="default")` 必须由迁移或 `init_db()` 保底创建。

## 3.4 音频契约（16kHz 归一化 + 原子写入）

1. STT 输入统一规范：`16kHz Mono WAV (PCM16)`。
2. 新增 `normalize_to_wav()` 作为多格式音频统一入口。
3. TTS 与 STT 采样率分工：
   - TTS：保持 VoiceBox 既有 24kHz 路径。
   - STT：固定 16kHz 归一化路径。
4. 所有 WAV 写盘必须原子写入：临时文件写完后 `os.replace()`。

## 3.5 SSE 与接口行为契约

1. `POST /chat` 使用 SSE；流前错误走 HTTP 状态码，流中错误走 `event:error`。
2. SSE 事件顺序：`conversation -> text_delta* -> text_done -> (audio_chunk*) -> audio_done`。
3. `POST /translate-and-speak` 严格先翻译后 TTS。
4. LLM 未配置时，相关端点返回 503（`LLM not configured`）。

## 3.6 可观测性契约

1. 新增模块统一使用 `logging`，logger 名符合模块路径。
2. 关键链路记录 latency 指标：`llm_latency_ms`、`tts_latency_ms`、`stt_latency_ms`、`chat_total_ms`、`translate_total_ms`。
3. 请求级追踪：middleware 生成 `X-Request-ID`，全链路日志携带 request_id。

---

## 4. 分阶段验证清单（自动化 + 手动）

> 说明：以下命令为实施验证模板，默认在项目根目录执行；实际参数（profile_id、server_url）按本地环境替换。

## 4.1 Phase 1 验证清单

### A. 自动化建议

1. 后端基础导入检查：
   - `python -c "from main import app; print('OK')"`（在 `backend/`）
2. 迁移执行检查：
   - `alembic upgrade head`
3. 迁移脚本静态规则检查（batch_alter_table）：
   - 扫描 `backend/alembic/versions/*.py`，拒绝裸 `op.add_column/op.drop_column/op.alter_column/op.create_foreign_key`。

### B. 手动 API 验证

1. 语言码校验：
   - `/generate` 使用 `language=yue` 不应触发 422。
   - 使用 `language=xyz` 应触发 422。
2. LLM 连通：
   - `GET /debug/llm-test` 成功返回 `success=true`。
3. 教学设置：
   - `PUT /settings/teaching` 后 `GET` 可读回；`llm_api_key` 需脱敏。
4. 翻译朗读：
   - `POST /translate-and-speak` 返回 `translated_text + generation_id`。
   - `GET /audio/{generation_id}` 可下载并播放。
5. 对话：
   - `POST /chat` 创建会话并返回回复。
   - 同一 `conversation_id` 二次提问可体现上下文。

### C. 并发与 SQLite 验证

- 双终端并发压测：同时请求 `/chat` 与 `/translate-and-speak`，确认日志中无 `database is locked`。

---

## 4.2 Phase 2 验证清单

### A. 自动化建议

1. STT 工厂分支单元测试：
   - `engine=auto/whisper/qwen3-asr` 返回预期 backend。
2. normalize_to_wav 单测：
   - 输入 webm/m4a/wav，输出参数断言为 16kHz/mono/pcm16。
3. fallback 行为测试：
   - 模拟 Qwen3-ASR 不可用，验证 fallback 到 Whisper 且产生日志 WARNING。

### B. 手动 API 验证

1. `POST /debug/stt-test` 上传英文音频：`engine_used="qwen3-asr"`。
2. `POST /transcribe?engine=whisper`：`engine_used="whisper"`。
3. `POST /transcribe?language=yue`：应优先走 Qwen3-ASR。

### C. 并发与排队验证

- 构造并发转录 + TTS 请求，观察：
  - 信号量可用数变化；
  - 排队超时可触发 503；
  - 无 GPU 竞争崩溃（以日志与健康指标为准）。

---

## 4.3 Phase 3 验证清单

### A. 自动化建议

1. 前端静态检查：
   - `npm run lint`
2. 类型检查：
   - `npm run typecheck`
3. 构建检查：
   - `npm run build`

### B. 手动功能验证

1. Sidebar 显示“对话”“翻译朗读”。
2. Chat 页：
   - 选择 profile 和语言后可发送消息；
   - 收到文字流与音频自动播放；
   - 会话切换与历史加载正常。
3. Translate 页：
   - 输入文本后显示译文并自动播放；
   - 编辑译文后可重生成语音。
4. TeachingSettings 页：
   - 保存后刷新可读回；变更可影响后续对话/翻译。

### C. SSE 体验验证

- 长回复触发分句模式：应接收 `audio_chunk` 并队列播放，结束后收到 `audio_done`。
- 人工观察无“重叠播放 / 咔哒声 / UI 高频闪烁”。

---

## 4.4 Phase 5 验证清单

### A. 自动化建议

1. 共享层 lint + typecheck：
   - `npm run lint`
   - `npm run typecheck`
2. Expo 项目基础检查：
   - `npx expo-doctor`

### B. 手动功能验证

1. iOS App 可启动，无崩溃。
2. 四个页面（Chat/Translate/Profiles/Settings）可导航。
3. 录音上传转写、对话回复播放、翻译朗读播放均可用。
4. 教学设置可持久化并影响后续请求。

### C. 跨端一致性验证

- 同一账号/配置下，桌面端和 iOS 的 API 行为一致（字段结构、错误码、关键交互一致）。

---

## 5. 跨平台策略（shared/ 提取标准 + lint 保护方案）

## 5.1 shared/ 目录提取标准

`shared/` 只允许三类内容：
1. `shared/types/`：DTO、领域类型、事件类型。
2. `shared/api/`：纯 fetch 调用与请求/响应编排。
3. `shared/stores/`：与 UI 框架无关的 Zustand 逻辑。

禁止放入：
- React DOM/React Native 组件；
- 路由层；
- 音频录制与播放实现；
- 任意平台运行时依赖（Tauri/Node DOM API）。

## 5.2 shared/ 禁止项（硬规则）

禁止在 `shared/**` 出现：
- 浏览器 API：`window`, `document`, `localStorage`, `sessionStorage`, `navigator`
- Node 原生：`fs`, `path`, `os`, `child_process`, `crypto`, `node:*`
- Tauri：`@tauri-apps/*`
- Web 专属：`react-dom`, `react-router-dom`

## 5.3 lint 保护方案（建议落地为 CI 必过）

### A. ESLint 规则（shared 专属 override）

- `no-restricted-globals`：禁用浏览器全局对象。
- `no-restricted-imports`：禁用 Node/Tauri/Web DOM 依赖。
- 对 `shared/**` 设置更严格规则等级（error）。

### B. CI 文本扫描兜底

在 CI 增加 `shared/` 禁止词扫描（grep 零匹配门禁）：
- 命中任一禁止词即失败。

### C. TypeScript 边界检查

- 为 `shared/` 提供独立 typecheck 入口（`tsc --noEmit`）。
- 保证共享层不依赖平台特有声明与 polyfill。

## 5.4 代码组织建议

1. 平台差异通过依赖注入处理，不在 `shared` 直接判断平台 API。
2. `shared/api` 只收敛协议与错误映射，不承担 UI 交互。
3. 若未来共享代码规模扩大，升级为 monorepo package（如 `packages/shared`）并保留同样 lint 策略。

---

## 6. 里程碑完成定义（Definition of Done）

### Phase 1 DoD

- 后端核心端点可运行并可通过手动 API 验证。
- 数据库迁移可重复执行且符合 batch_alter_table 约束。
- 关键日志与 request_id 可用于问题定位。

### Phase 2 DoD

- Qwen3-ASR 主路径 + Whisper 回退路径均验证通过。
- normalize_to_wav 稳定支持常见上传音频格式。
- 并发控制策略在压力场景下行为可解释、可观测。

### Phase 3 DoD

- 桌面端完成三大页面能力，SSE 交互平滑可用。
- 音频队列播放机制稳定，长回复 chunk 无重叠。

### Phase 5 DoD

- iOS 端四页可用，与桌面端核心流程一致。
- shared 目录通过 lint + grep + typecheck 三重保护。

---

## 7. 执行顺序建议（排除 Phase 4）

1. 先完成 Phase 1 的“数据模型 + API + 迁移 + 并发安全”，确保后端可独立验收。
2. 并行推进 Phase 2，尽早打通 16kHz 音频适配链路与 ASR fallback。
3. 进入 Phase 3，先做导航和 store，再接入 SSE 与播放队列。
4. 最后做 Phase 5，并在开始前先抽离 shared 逻辑，避免重复实现。

该顺序可最大化减少返工：先稳定协议，再做多端 UI。
