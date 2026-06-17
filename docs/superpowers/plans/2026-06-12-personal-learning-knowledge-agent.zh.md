# 个人学习知识库 Agent 实施计划（中文版）

> 本文是 `2026-06-12-personal-learning-knowledge-agent.md` 的中文学习版。它保留原计划的目标、模块边界、任务顺序和验证方式，并结合当前代码状态说明每一步为什么这样做。

## 目标

构建一个可运行的 Python 后端，用来学习个人知识库 Agent 的核心开发流程。第一版聚焦后端服务，不包含前端 UI。

系统能力包括：

- 用 FastAPI 暴露 HTTP API。
- 用 Server-Sent Events 返回流式聊天结果。
- 从 `knowledge_base/` 递归加载 Markdown 笔记。
- 将 Markdown 文档切分为文本块。
- 支持本地内存检索，运行时可接入 Milvus Lite。
- 使用 LangGraph 编排 Agent 的状态流转。
- 提供三个确定性工具：学习笔记检索、学习计划生成、简单计算器。
- 用 OpenAI Chat Model 和 Embedding 完成真实运行时能力。
- 用 pytest 覆盖不依赖真实模型调用的确定性逻辑。

## 技术栈

- Python 3.11+
- FastAPI
- Uvicorn
- Pydantic Settings
- LangChain
- LangGraph
- Milvus Lite / pymilvus
- OpenAI Chat Model 和 Embedding
- pytest / httpx

## 项目结构

```text
agent_learn/
  pyproject.toml
  README.md
  .env.example
  knowledge_base/
    README.md
  src/
    learning_agent/
      config.py
      api/
        app.py
        schemas.py
        sse.py
      agent/
        graph.py
        prompts.py
        state.py
      knowledge/
        documents.py
        indexer.py
        retriever.py
      llm/
        factory.py
      tools/
        calculator.py
        learning_notes.py
        study_plan.py
  tests/
```

## 架构分层

### 1. 配置层

文件：`src/learning_agent/config.py`

职责：

- 从环境变量或 `.env` 加载配置。
- 管理模型名称、知识库目录、数据目录、Milvus collection 名称。
- 判断是否已经配置 `OPENAI_API_KEY`。

### 2. API 层

文件：

- `src/learning_agent/api/app.py`
- `src/learning_agent/api/schemas.py`
- `src/learning_agent/api/sse.py`

职责：

- 暴露 `/health`、`/documents/index`、`/chat/stream`。
- 校验聊天请求，拒绝空白消息。
- 将 Agent 输出包装成 SSE 事件。
- 在没有 API Key 时返回清晰的错误事件，而不是让服务崩溃。

### 3. 知识库层

文件：

- `src/learning_agent/knowledge/documents.py`
- `src/learning_agent/knowledge/indexer.py`
- `src/learning_agent/knowledge/retriever.py`

职责：

- 递归发现 Markdown 文件。
- 将 Markdown 切分为 `DocumentChunk`。
- 将文本块写入向量存储。
- 提供统一的 `VectorStore` 协议，让测试使用内存实现，运行时使用 Milvus 包装器。

### 4. 工具层

文件：

- `src/learning_agent/tools/calculator.py`
- `src/learning_agent/tools/study_plan.py`
- `src/learning_agent/tools/learning_notes.py`

职责：

- 提供 Agent 可调用的确定性能力。
- 计算器用 AST 安全解析表达式，避免无限制 `eval`。
- 学习计划工具返回结构化 Pydantic 模型。
- 笔记检索工具包装 `VectorStore.search()`。

### 5. LLM 层

文件：`src/learning_agent/llm/factory.py`

职责：

- 根据配置创建 Chat Model。
- 根据配置创建 Embedding Model。
- 创建 Milvus Lite 的本地数据库路径。

### 6. Agent 层

文件：

- `src/learning_agent/agent/state.py`
- `src/learning_agent/agent/prompts.py`
- `src/learning_agent/agent/graph.py`

职责：

- 定义 LangGraph 状态结构。
- 根据用户消息选择工具。
- 执行工具并保存工具输出。
- 将知识库上下文和工具结果写入 Prompt。
- 调用模型生成最终回答。

## 任务顺序

### Task 1：项目骨架与配置

创建 `pyproject.toml`、`.env.example`、配置模块和配置测试。

验证重点：

- 默认模型名称正确。
- 默认知识库目录正确。
- API Key 是否存在的判断正确。

### Task 2：API Schema 与 SSE 格式化

创建聊天请求、索引结果、来源引用等 Pydantic 模型，并实现 SSE 字符串格式化。

验证重点：

- 空白聊天消息会被拒绝。
- SSE 输出符合 `event: ...` 和 `data: ...` 格式。

### Task 3：Markdown 发现与切分

实现 Markdown 文件递归发现和文本切分。

验证重点：

- 只发现 `.md` 文件。
- 保留相对路径和 chunk id。
- 文本块不为空。

### Task 4：确定性工具

实现安全计算器和学习计划工具。

验证重点：

- `2 + 3 * 4` 返回 `14`。
- 函数调用等危险表达式会被拒绝。
- 学习计划会按天生成。

### Task 5：检索抽象与索引服务

实现 `VectorStore` 协议、内存向量存储、索引服务和学习笔记检索工具。

验证重点：

- 内存检索能返回匹配文本块。
- 索引服务能将 Markdown 切分结果写入 store。

### Task 6：LLM 工厂与 Milvus 包装器

实现 Chat Model、Embedding Model、Milvus URI helper，以及 `MilvusVectorStore`。

验证重点：

- Milvus Lite 数据库路径来自 `Settings.data_dir`。
- Milvus 包装器与内存 store 使用同一套接口。

### Task 7：Agent 状态、Prompt 与路由

实现 Agent 状态类型、系统 Prompt、工具选择逻辑。

验证重点：

- 笔记类问题选择 `search_learning_notes`。
- 学习计划类问题选择检索和计划工具。
- 计算类问题只选择计算器。

### Task 8：LangGraph 工作流

将路由、工具执行、回答生成串成一个 LangGraph。

验证重点：

- 检索结果会进入 Agent 状态。
- 工具使用记录会返回。
- 工具输出会进入最终 Prompt。

### Task 9：FastAPI 应用与端点

创建 FastAPI app factory 和三个核心端点。

验证重点：

- `/health` 返回服务状态。
- `/chat/stream` 拒绝空白消息。
- SSE 输出错误、回答和元数据事件。

### Task 10：运行时接线、示例笔记与 README

在有 API Key 时使用 OpenAI + Milvus Lite；没有 API Key 时使用可测试的内存默认路径。

验证重点：

- 无 API Key 时服务仍能启动。
- 索引示例知识库能返回文件数和 chunk 数。
- README 说明安装、运行、索引、聊天流程。

## 手动运行验证

### 安装依赖

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 运行测试

```bash
pytest -q
```

当前期望：

```text
22 passed
```

### 启动服务

```bash
uvicorn learning_agent.api.app:app --reload
```

### 健康检查

```bash
curl http://127.0.0.1:8000/health
```

无 API Key 时：

```json
{"status":"ok","has_openai_api_key":false}
```

### 索引知识库

```bash
curl -X POST http://127.0.0.1:8000/documents/index
```

示例返回：

```json
{"files_indexed":1,"chunks_indexed":1,"message":"Indexed 1 files into 1 chunks"}
```

### 流式聊天

```bash
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"根据我的笔记解释 LangGraph"}'
```

无 API Key 时会返回：

```text
event: error
data: {"message":"chat model is not configured"}
```

有 API Key 时会返回回答增量和 metadata 事件。

## 当前状态

当前分支已经实现第一版后端主体。剩余可以继续优化的方向：

- 更细的 SSE token streaming，而不是一次性返回完整回答。
- 更强的工具路由，例如用 LLM 或规则组合判断。
- 更好的检索评分和中文分词。
- 增加 OpenAI/Milvus 真实集成测试，并在没有 API Key 时跳过。
- 增加前端 UI 或命令行客户端。
