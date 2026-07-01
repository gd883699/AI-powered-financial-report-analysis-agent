# 最新开发交接记录

更新时间：2026-07-01

## 当前工作区状态

- 当前分支：`codex/web-chat`
- 工作树路径：`/Users/lijiachao/Startup/AI/project/agent_learn/.worktrees/web-chat`
- 远端仓库：`git@gitee.com:chaoxing-commercial-bank/agent-learn.git`
- 最近推送提交：`2c2ea06 fix: avoid routing prose to calculator`
- 后端推荐运行方式：Docker Compose 开发版 `api` 服务
- 前端推荐运行方式：本机 Node.js，但依赖只安装在 `frontend/node_modules`

## 已完成的主要进度

### 后端 Agent 与 API

- 已接入 DeepSeek OpenAI 兼容聊天模型。
- 已接入本地 BGE 中文 Embedding：`BAAI/bge-small-zh-v1.5`。
- 已接入 Milvus Lite 本地向量库。
- 已实现 `/documents/index` 知识库索引接口。
- 已实现 `/chat/stream` POST SSE 流式聊天接口。
- 已实现 `/health` 健康检查，返回聊天模型、Embedding、向量库状态。
- 已实现安全错误映射，避免把内部异常和密钥信息暴露给前端。
- 已实现 CORS 本地开发兼容：`localhost` 和 `127.0.0.1` 互通。
- 已实现运行时懒加载：后端启动时不立即加载模型，首次索引或聊天时再初始化。

### 前端 Web Chat

- 已创建 `frontend/` React + Vite + TypeScript 项目。
- 已实现类型化 API 客户端和 POST SSE parser。
- 已实现聊天 reducer、停止、重试、流式状态合并。
- 已实现聊天工作台组件：
  - `Header`
  - `Welcome`
  - `MessageList`
  - `Composer`
  - `SourcePanel`
- 已支持 Markdown 渲染、来源引用按钮、来源面板。
- 已完成响应式视觉样式。

### Docker 开发环境

- 已加入 Docker Compose 开发版后端环境。
- Python 后端依赖运行在容器中，不污染 Mac 全局 Python。
- BGE 模型缓存放在 Docker volume：`learning_agent_hf_cache`。
- Milvus Lite 数据放在项目目录 `.data`。
- `.env` 被 Git 忽略，只在本机保存 DeepSeek Key。

## 最近处理的问题

### 1. 知识库未就绪

现象：

```text
event: error
data: {"code":"VECTOR_STORE_NOT_READY","message":"本地知识库尚未就绪，请稍后重试。"}
```

原因：

- 后端刚启动时向量库和 Embedding 采用懒加载。
- 如果还没有调用 `/documents/index`，聊天接口无法检索知识库。

处理方式：

```bash
curl -X POST http://localhost:8000/documents/index
```

处理结果：

- 知识库索引成功后，`/health` 中 `embedding_model_ready` 和 `vector_store_ready` 会变为 `true`。

### 2. DeepSeek API Key 认证失败

现象：

```text
event: error
data: {"code":"MODEL_AUTH_FAILED","message":"模型认证失败，请检查 DeepSeek API Key。"}
```

原因：

- `.env` 中的 DeepSeek API Key 无效、过期、填错或没有被容器重新加载。
- 修改 `.env` 后只执行 `docker compose restart api` 不一定会重新注入新环境。

处理方式：

```bash
docker compose up -d --force-recreate api
```

安全提醒：

- 之前在聊天里发送过的 Key 应视为泄露。
- 后续 Key 只写入本机 `.env`，不要写进 README、测试、日志、截图或提交。

### 3. 终端里流式回答是一段一段的

现象：

```text
event: delta
data: {"text":"你好"}

event: delta
data: {"text":"！"}
```

原因：

- 这是 SSE 流式协议的原始输出。
- 后端每收到模型的一小段 token，就立即发送一个 `delta` 事件。

处理结论：

- 这是预期行为。
- 浏览器前端会解析这些 `delta`，并把 `text` 拼接成完整回答。

### 4. 自定义问题进入工具阶段后报 `INTERNAL_ERROR`

现象：

```text
event: status
data: {"stage":"running_tools","message":"正在运行学习工具"}

event: error
data: {"code":"INTERNAL_ERROR","message":"服务暂时不可用，请稍后重试。"}
```

并且前端预置的三个问题可以回答，但换成其他问题可能失败。

根因：

- 后端工具路由过于宽松。
- 旧逻辑只要看到 `+`、`-`、`*`、`/` 等符号，就把问题路由到 `calculate` 工具。
- 因此 `Python/FastAPI 项目怎么学习`、`请解释 AI-agent 是什么` 会被误判为计算题。
- 计算器随后把整句中文当 Python 数学表达式解析，触发 `SyntaxError`，API 最终映射成 `INTERNAL_ERROR`。

修复：

- 修改 `src/learning_agent/agent/graph.py`。
- 增加 `_extract_calculation_expression()`，只有识别到真正的数字运算表达式才调用计算器。
- 支持从 `1+1 等于多少` 这类中文问题中提取 `1+1`。
- 不再把 `Python/FastAPI`、`AI-agent` 误判为计算表达式。

新增测试：

- `tests/test_agent_routing.py`
  - `Python/FastAPI 项目怎么学习` 应路由到 `search_learning_notes`。
  - `请解释 AI-agent 是什么` 不应路由到 `calculate`。
- `tests/test_agent_graph.py`
  - `1+1 等于多少` 应计算得到 `2`。

验证结果：

```text
PYTHONPATH=src .venv/bin/python -m pytest -q
90 passed, 1 warning
```

```text
docker compose run --rm api pytest -q
90 passed, 1 warning
```

容器内路由检查：

```text
Python/FastAPI 项目怎么学习 => ['search_learning_notes']
请解释 AI-agent 是什么 => []
1+1 等于多少 => ['calculate']
```

### 5. Codex 沙箱内无法直接 curl 宿主机 localhost

现象：

- `docker compose ps api` 显示容器 healthy。
- 容器端口映射正常：`0.0.0.0:8000->8000/tcp`。
- 但 Codex 当前沙箱执行 `curl http://localhost:8000/health` 返回连接失败。

处理方式：

从容器内部验证：

```bash
docker compose exec -T api curl -fsS http://localhost:8000/health
```

结论：

- 容器内健康接口正常。
- 这是当前工具沙箱访问宿主机 localhost 的限制，不代表你的浏览器或本机终端不能访问。

## 当前推荐启动流程

进入工作树：

```bash
cd /Users/lijiachao/Startup/AI/project/agent_learn/.worktrees/web-chat
```

启动后端：

```bash
docker compose up -d api
```

如果修改过 `.env`：

```bash
docker compose up -d --force-recreate api
```

索引知识库：

```bash
curl -X POST http://localhost:8000/documents/index
```

启动前端：

```bash
cd frontend
npm run dev -- --host 127.0.0.1
```

访问：

```text
http://127.0.0.1:5173/
```

## 当前验证命令

后端本机测试：

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q
```

后端 Docker 测试：

```bash
docker compose run --rm api pytest -q
```

前端检查：

```bash
cd frontend
npm run lint
npm test
npm run build
```

密钥扫描：

```bash
rg -n "sk-[A-Za-z0-9_-]{12,}" . \
  --hidden \
  -g '!.git/**' \
  -g '!.venv/**' \
  -g '!frontend/node_modules/**' \
  -g '!.env'
```

预期：无输出。

## 后续建议

### 优先级 A：前端增加“重新索引”按钮

现在索引需要手动 curl。可以在前端增加一个按钮调用 `/documents/index`，显示索引状态和结果。

收益：

- 使用体验更完整。
- 你以后改 Markdown 笔记后，可以直接在页面里刷新知识库。

### 优先级 B：前端增加错误自助提示

根据后端错误码给出明确操作建议：

- `VECTOR_STORE_NOT_READY`：提示点击“重新索引”。
- `MODEL_AUTH_FAILED`：提示检查 `.env` 和重建容器。
- `MODEL_RATE_LIMITED`：提示稍后重试。
- `MODEL_TIMEOUT`：提示重试。

收益：

- 以后遇到常见问题不用回头查文档。

### 优先级 C：支持更多知识库文件类型

当前主要支持 Markdown。后续可扩展：

- `.txt`
- `.pdf`
- `.docx`

收益：

- 更接近真实个人知识库 Agent。

### 优先级 D：聊天历史持久化

当前聊天记录主要保存在浏览器运行时状态。后续可考虑：

- 浏览器 localStorage
- 后端 SQLite
- 会话导出 Markdown

收益：

- 更方便复盘学习过程。

## 继续开发前检查清单

1. 确认当前分支：

```bash
git status --short --branch
```

2. 确认 Docker 后端：

```bash
docker compose ps api
```

3. 确认健康状态：

```bash
curl http://localhost:8000/health
```

4. 如果向量库未就绪，重新索引：

```bash
curl -X POST http://localhost:8000/documents/index
```

5. 再启动前端：

```bash
cd frontend
npm run dev -- --host 127.0.0.1
```

