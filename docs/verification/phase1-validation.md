# LanguageVoice Phase 1 验证记录（按 PRD 12.4）

## Step 0 - 仓库初始化与忽略规则

- 已执行：`git init`
- 已新增：`.gitignore`
  - `data/generations/`
  - `data/cache/`
  - `data/models/`, `models/`, `weights/`, `checkpoints/`
  - 常见权重文件扩展：`*.safetensors`, `*.bin`, `*.pt`, `*.pth`, `*.onnx`, `*.gguf`

## Step 1（Fork VoiceBox）验证

> PRD 12.4 要求：导入后端 app 确认无错

- 原命令（PRD 写法）：`python -c "from main import app; print('OK')"`（在 `backend/`）
  - 结果：在当前包结构下会触发相对导入错误（`attempted relative import with no known parent package`）
- 适配后验证命令（项目根目录）：
  - `python -c "from backend.main import app; print('OK')"`
- 结果：✅ 输出 `OK`

```text
OK
```

---

> 说明：后续每完成一个端点或阶段，将继续在本文件追加 PRD 12.4 对应验证结果。

## Step 2 - Phase 1 核心端点与数据模型（已完成）

### 2.1 静态编译验证

- 命令：`python -m compileall backend`
- 结果：✅ 通过（`backend/main.py`, `backend/chat.py`, `backend/translate.py`, `backend/llm.py`, `backend/teaching_settings.py`, `backend/database.py` 等均编译成功）

### 2.2 数据库结构验证（会话/消息/教学设置）

- 验证脚本：初始化数据库并检查表、检查 teaching_settings 默认种子
- 结果：✅

```text
TABLES ['audio_channels', 'channel_device_mappings', 'conversations', 'generations', 'messages', 'profile_channel_mappings', 'profile_samples', 'profiles', 'projects', 'stories', 'story_items', 'teaching_settings']
TEACHING_SETTINGS_DEFAULT default en zh True True
```

### 2.3 路由注册验证（Phase 1 新端点）

- 验证脚本：读取 FastAPI 路由表
- 结果：✅

```text
ROUTE GET /chat/conversations
ROUTE GET /chat/conversations/{conversation_id}
ROUTE GET /settings/teaching
ROUTE POST /chat
ROUTE POST /transcribe
ROUTE POST /translate-and-speak
ROUTE PUT /settings/teaching
```

### 2.4 API 烟测（TestClient）

- 结果：✅ 关键状态码符合预期

```text
GET /settings/teaching 200
PUT /settings/teaching 200
GET /chat/conversations 200
POST /chat (missing profile) 404 {'detail': 'Profile not found'}
POST /translate-and-speak (missing profile) 404 {'detail': 'Profile not found'}
POST /transcribe (bad engine) 400 {'detail': 'engine must be one of auto/whisper/qwen3-asr'}
```

---

## Step 3 - Phase 2（Qwen3-ASR + 归一化 + 并发控制）阶段性验证

### 3.1 已落地项

- `backend/backends/__init__.py`
  - STT 工厂支持：`engine=auto/whisper/qwen3-asr`
  - 全局信号量：`tts_semaphore`, `stt_semaphore`
  - 超时控制：`inference_slot(kind, timeout_seconds=60)`
- `backend/backends/qwen3_asr_backend.py`
  - Qwen3-ASR 后端实现 + 运行时可用性检查
- `backend/transcribe.py`
  - `get_stt_model(engine=...)` 与 `unload_stt_model(engine=...)`
- `backend/utils/audio.py`
  - `normalize_to_wav(...)`（统一 16kHz mono WAV）
  - `save_audio(...)` 原子写盘（临时文件 + `os.replace`）
- `backend/main.py`
  - `/transcribe` 支持 `engine` 参数与归一化流程
  - `/generate` 与 `/transcribe` 推理路径接入信号量控制

### 3.2 阶段结论

- Phase 1 后端核心 API 链路已可用（设置/翻译朗读/对话会话/转录）。
- Phase 2 关键技术契约已接入（Qwen3-ASR 工厂分支、16kHz 归一化、推理并发控制、原子写盘）。

---

## Step 4 - Alembic + SQLite Batch 迁移契约验证（已完成）

### 4.1 配置文件检查

- 新增 `alembic.ini`
- 新增 `backend/alembic/env.py`
  - offline `context.configure(..., render_as_batch=True)`
  - online `context.configure(..., render_as_batch=True)`
- 新增 `backend/alembic/versions/20260222_0001_phase1_core_tables.py`

### 4.2 迁移执行检查

- 命令：`alembic -c alembic.ini upgrade head`
- 结果：✅

```text
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 20260222_0001, phase1 core tables
```

### 4.3 当前迁移版本检查

- 命令：`alembic -c alembic.ini current`
- 结果：✅

```text
20260222_0001 (head)
```

### 4.4 迁移脚本静态规则检查（batch 规则）

- 新增检查脚本：`scripts/check_sqlite_batch_migrations.py`
- 命令：`python scripts/check_sqlite_batch_migrations.py`
- 结果：✅

```text
SQLite batch migration check passed
```

---

## Step 5 - LLM 验证端点补齐（PRD 清单项）

### 5.1 `/debug/llm-test` 验证

- 命令：`GET /debug/llm-test`
- 结果：✅ 200

```json
{
  "success": true,
  "mode": "config_only",
  "model": "gemini-2.5-flash",
  "source": {
    "base_url": "database",
    "api_key": "database",
    "model": "database"
  }
}
```

---

## Step 6 - Phase 3 前端集成验证（已完成）

### 6.1 新增前端组件

| 组件 | 路径 | 说明 |
|------|------|------|
| ChatTab | `app/src/components/ChatTab/ChatTab.tsx` | 对话界面，支持同步/SSE流式聊天、会话列表、消息历史 |
| TranslateSpeakTab | `app/src/components/TranslateSpeakTab/TranslateSpeakTab.tsx` | 翻译朗读界面，支持语言选择、TTS合成、音频播放 |
| TeachingSettingsTab | `app/src/components/TeachingSettingsTab/TeachingSettingsTab.tsx` | 教学设置管理，LLM配置（base_url/api_key/model） |

### 6.2 API Client 扩展

- `app/src/lib/api/client.ts` 新增方法：
  - `getTeachingSettings()` / `updateTeachingSettings()`
  - `translateAndSpeak()`
  - `listChatConversations()` / `getChatConversationDetail()`
  - `chatSync()` / `chatStream()` (SSE async generator)
  - `transcribeAudio()` 新增 `engine` 参数

### 6.3 路由与导航

- `app/src/router.tsx`: 新增 `/chat`, `/translate`, `/teaching` 路由
- `app/src/components/Sidebar.tsx`: 新增 Chat (MessageSquare), Translate (Languages), Teaching (Settings2) 导航项

### 6.4 状态与类型

- `app/src/stores/serverStore.ts`: 默认模式改为 `'remote'`
- `app/src/lib/api/types.ts`: 新增 TeachingSettings, TranslationSpeak, Chat 相关类型接口
- `app/src/lib/constants/languages.ts`: 新增 `yue: 'Cantonese'`

### 6.5 TypeScript 编译验证

- 命令：`npx tsc --noEmit --project app/tsconfig.json 2>&1 | grep -E "(ChatTab|TranslateSpeakTab|TeachingSettingsTab|serverStore|router\.tsx)"`
- 结果：✅ 无 Phase 3 相关错误

### 6.6 Vite 生产构建验证

- 命令：`npx vite build` (in `app/`)
- 结果：✅

```text
vite v5.4.21 building for production...
✓ 2621 modules transformed.
dist/index.html                             0.47 kB │ gzip:   0.30 kB
dist/assets/index-C91hmnB-.css             59.21 kB │ gzip:   9.97 kB
dist/assets/index-BLXm1OKn.js             961.79 kB │ gzip: 292.86 kB
✓ built in 3.81s
```

---

## Step 7 - 多 Key 轮换 + 动态模型列表（已完成）

### 7.1 多 Key 存储与脱敏

- `PUT /settings/teaching` 支持 `llm_api_keys: ["key1", "key2"]` 数组
- DB 存储：JSON 数组序列化到 `llm_api_key` 列，无需迁移
- `GET /settings/teaching` 返回脱敏后的 `llm_api_keys` 数组

```text
PUT /settings/teaching {"llm_api_keys": ["sk-yANf...8L6D", "sk-kfw0...nQAK"]}
→ 200 llm_api_keys: ["sk-y***...8L6D", "sk-k***...nQAK"]
```

### 7.2 Key Failover 机制

- `backend/llm.py`: 捕获 `AuthenticationError`, `PermissionDeniedError`, `RateLimitError`
- 自动轮转到下一个 key，所有 key 用完后才抛出异常
- 同时适用于 `chat_completion` 和 `stream_chat_completion`

### 7.3 动态模型列表

- 新增 `GET /llm/models` 端点，代理 `GET {base_url}/models`
- 结果：✅ 返回 80+ 可用模型

```text
GET /llm/models → 200
models: [gemini-2.5-flash, gpt-5.2, claude-opus-4-6, deepseek-ai/DeepSeek-R1, ...]
```

### 7.4 前端 TeachingSettings 更新

- API Keys 改为多行文本框（一行一个 key）
- LLM Model 支持手动输入或点击 "Fetch Models" 从下拉列表选择
- Vite 构建验证：✅ 通过
