# Web 聊天展示版实施进度

> 说明：这是 2026-06-20 在额度即将耗尽时写下的历史交接记录。后续 Docker 开发环境工作已经在 2026-06-25 至 2026-06-29 继续推进；查看最新状态请以 Git 提交历史和当前工作区为准。

更新时间：2026-06-20

## 工作区

- 功能分支：`codex/web-chat`
- 隔离工作树：`/Users/lijiachao/Startup/AI/project/agent_learn/.worktrees/web-chat`
- 基础分支：`codex-agent-runtime`
- 实施计划：`docs/superpowers/plans/2026-06-20-learning-agent-web-chat.md`
- 设计规格：`docs/superpowers/specs/2026-06-20-learning-agent-web-chat-design.zh.md`

工作树中的 `.venv` 是指向主项目虚拟环境的未跟踪软链接，不应提交。

## 当前验证

```text
79 passed, 2 warnings in 0.83s
```

验证命令：

```bash
.venv/bin/python -m pytest -q
```

两个警告均来自第三方依赖：

- FastAPI TestClient 使用的旧 httpx 兼容层。
- `langchain-community` 的弃用提示。

## 已完成任务

### Task 1：供应商无关配置

状态：实现完成，规格审查通过，代码质量审查通过。

主要结果：

- 使用 DeepSeek/BGE 配置。
- `.env.example` 不含真实 Key。
- 增加环境变量 alias 测试。
- 将 API Key readiness 命名迁移为 `has_chat_api_key`。

相关提交：

- `8e24340`
- `235f8c0`
- `e95e809`
- `8bca464`
- `aa07ae6`

### Task 2：DeepSeek 工厂与安全错误映射

状态：实现完成，规格审查通过，代码质量审查通过。

主要结果：

- DeepSeek OpenAI 兼容客户端配置。
- 认证、限流、超时和默认错误使用稳定安全代码。
- 使用精确状态码和保守文本边界，避免误分类。

相关提交：

- `8ee70fa`
- `7c1eeda`

### Task 3：本地 BGE Embedding

状态：实现完成，规格审查通过，代码质量审查通过。

主要结果：

- `BAAI/bge-small-zh-v1.5` 本地适配器。
- 实现完整 LangChain `Embeddings` 同步/异步契约。
- 查询指令和向量归一化。
- 空文档列表安全返回。

相关提交：

- `cb5bc84`
- `7c4b092`

注意：执行 `pip install -e ".[dev]"` 时网络无法下载 `hatchling`，因此新依赖尚未完成联网安装验证。代码采用懒导入，自动化测试不下载模型。

### Task 4：API 元数据结构

状态：实现完成，规格审查通过，代码质量审查通过。

主要结果：

- 健康检查 schema。
- 来源摘录和模型元数据。
- 索引响应包含 Embedding 模型。

相关提交：

- `a14fc62`

### Task 5：Agent 真正流式输出

状态：实现完成，规格审查通过，代码质量审查通过。

主要结果：

- 通过 `chat_model.astream()` 输出增量。
- 支持字符串、文本块列表和混合内容。
- 同步检索/工具通过 `asyncio.to_thread()` 执行。
- 取消异常原样传播。
- 返回来源、工具和模型元数据。

相关提交：

- `52d8257`
- `10f9c20`
- `be6b153`

## 当前任务

### Task 6：FastAPI 流式运行时

状态：实现完成，规格审查已通过；代码质量修复已经提交，但尚未进行最后一次质量复审。

已实现：

- CORS。
- 丰富健康状态。
- 索引和聊天接口的懒加载运行时。
- DeepSeek、BGE 和 Milvus 缓存初始化。
- 并发初始化锁。
- 安全错误 SSE。
- 禁止缓存和代理缓冲。
- 运行时失败状态归因。
- FastAPI 关闭时清理缓存资源。

相关提交：

- `b6268a6`
- `5c04c9a`
- `378ad92`

下次第一步：

1. 对 `378ad92` 做 Task 6 最终代码质量复审。
2. 重点确认：
   - 检索失败不会把 `chat_model_ready` 错误标为 `false`。
   - 模型流失败会正确标记聊天模型状态。
   - `AppRuntime` 和 `MilvusVectorStore` 的关闭逻辑幂等。
   - FastAPI lifespan 会调用资源清理。
3. 如果审查通过，将 Task 6 标为完成。

## 尚未开始

- Task 7：React + Vite TypeScript 脚手架。
- Task 8：类型化 API 客户端和 POST SSE parser。
- Task 9：聊天 reducer、停止和重试。
- Task 10：聊天工作台组件。
- Task 11：安静专业的响应式视觉样式。
- Task 12：前后端集成测试和真实运行验证。
- Task 13：README、中文代码流程文档和最终验证。

## 恢复命令

```bash
cd /Users/lijiachao/Startup/AI/project/agent_learn/.worktrees/web-chat
git status --short --branch
git log --oneline --decorate -18
.venv/bin/python -m pytest -q
```

## 安全提醒

- 用户之前发送过的 DeepSeek Key 已视为泄露，不能继续使用。
- 新 Key 只允许由用户填写到被 Git 忽略的 `.env`。
- 不得把 Key 写入聊天、测试、日志、截图、提交或 `.env.example`。
