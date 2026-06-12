# 个人学习知识库 Agent 设计文档

## 目标

构建一个基于 Python 的个人学习知识库 Agent。它可以帮助学习者围绕自己的 Markdown 笔记进行问答、生成学习计划，并通过一个清晰的 FastAPI + LangChain + LangGraph + RAG + Milvus Lite 架构，熟悉 Agent 开发的核心流程。

## 面向对象与学习目标

这个项目面向具备 Python 基础、想通过真实项目入门 Agent 开发的学习者。代码结构需要让每个 Agent 概念都足够清楚：

- FastAPI：把 Agent 封装成一个可调用的应用服务。
- Server-Sent Events：把 Agent 的回答以流式方式返回给客户端。
- LangChain：提供文档加载、文本切分、Embedding、Retriever、Prompt 和工具封装等 LLM 应用基础能力。
- LangGraph：用显式的状态流转定义 Agent 工作流。
- Milvus Lite：存储和检索学习笔记的向量。
- RAG：让 Agent 基于本地学习笔记回答问题。
- Tool Calling：让 Agent 能以受控方式调用外部工具。
- Prompt Engineering：把 Agent 的角色、回答格式和引用规则维护在清晰的提示词中。
- pytest：测试确定性的业务逻辑，避免每个测试都依赖真实模型调用。

## 范围

第一版需要产出一个可运行的后端服务，并提供适合命令行或接口调试的 API。第一版不包含前端 UI。

第一版包含：

- 从 `knowledge_base/` 加载 Markdown 学习笔记。
- 将文档切分为适合检索的文本块。
- 生成向量并写入 Milvus Lite。
- 通过 FastAPI 暴露文档索引接口。
- 通过 FastAPI SSE 暴露流式聊天接口。
- 使用 LangGraph 编排单个学习 Agent 工作流。
- 提供知识库检索、学习计划生成、简单计算器三个工具。
- 当回答使用知识库内容时，返回简洁的来源引用。
- 为配置、文档加载、文本切分、工具行为、图路由辅助逻辑编写聚焦测试。

后续版本再扩展：

- Multi-Agent 多智能体协作。
- MCP 服务集成。
- Web UI。
- 登录、鉴权和用户体系。
- 生产级监控、Trace 面板和分布式部署。
- 完整 Docker Milvus 集群。第一版使用 Milvus Lite，让本地搭建更轻量。

## 推荐架构

系统采用后端应用架构，并保持清晰的模块边界：

1. API 层接收 HTTP 请求，并负责流式返回响应。
2. 知识库层加载 Markdown 文件、切分文本、生成向量，并将结果存储到 Milvus Lite。
3. 工具层暴露 Agent 可以调用的确定性能力。
4. Agent 层定义 Prompt、图状态、路由决策和图节点。
5. 配置层集中管理环境变量和运行时默认值。

第一版使用单个 LangGraph 工作流，而不是多个 Agent。这样能降低理解成本，同时仍然覆盖 Agent 开发中最重要的思想：围绕 LLM 和工具进行有状态编排。

## 主流程

聊天工作流如下：

1. 用户向 `/chat/stream` 发送问题。
2. API 层创建初始图状态，包含用户消息和空上下文。
3. LangGraph 将消息送入规划或分类节点。
4. 如果问题需要本地笔记，图会调用知识库检索工具。
5. 如果问题要求制定学习计划，图会调用学习计划工具。
6. 如果问题需要简单数学计算，图会调用计算器工具。
7. 回答节点根据用户问题、检索上下文、工具结果和行为指令构建 Prompt。
8. 模型回答通过 SSE 流式返回。
9. 最后的事件返回元数据，例如引用来源文件和本次使用过的工具名称。

## API 设计

第一版暴露这些接口：

- `GET /health`
  - 返回服务状态和基本配置是否就绪。

- `POST /documents/index`
  - 重新索引 `knowledge_base/` 下的 Markdown 文件。
  - 返回已索引文件数和文本块数量。

- `POST /chat/stream`
  - 接收用户消息和可选的会话 ID。
  - 返回 `text/event-stream`。
  - 流式返回回答片段，并在最后返回元数据事件。

聊天请求示例：

```json
{
  "message": "根据我的 Python 笔记，帮我规划一周的 LangGraph 学习路线",
  "session_id": "local-demo"
}
```

## 数据模型

项目定义小而清晰的 Pydantic 模型：

- `ChatRequest`
  - `message: str`
  - `session_id: str | None`

- `SourceReference`
  - `path: str`
  - `title: str | None`
  - `chunk_id: str`

- `IndexResult`
  - `files_indexed: int`
  - `chunks_indexed: int`

- `AgentResponseMetadata`
  - `sources: list[SourceReference]`
  - `tools_used: list[str]`

## 知识库与 RAG

Markdown 文件放在 `knowledge_base/` 目录下。索引流程如下：

1. 递归发现 `.md` 文件。
2. 加载文件内容，并在元数据中记录来源路径。
3. 将内容切分为适中的文本块。
4. 使用配置的 Embedding 模型生成向量。
5. 将文本块和元数据存入 Milvus Lite。

检索工具接收自然语言查询，返回最相关的文本块及其来源元数据。回答 Prompt 需要要求 Agent：只要使用了检索内容，就引用对应文件名。

## 工具

第一版包含三个工具：

- `search_learning_notes(query: str) -> list[RetrievedChunk]`
  - 从 Milvus Lite 中检索相关 Markdown 文本块。

- `create_study_plan(goal: str, days: int = 7) -> StudyPlan`
  - 根据学习目标生成结构化学习计划，可以结合检索到的上下文。

- `calculate(expression: str) -> str`
  - 计算简单数学表达式。必须使用安全解析方式，不能使用无限制的 `eval`。

这些工具应该先作为普通 Python 函数实现，再包装成 LangChain 或 LangGraph 可调用工具。这样更容易测试，也更适合学习。

## Prompt 设计

系统 Prompt 将 Agent 定义为个人学习教练，并要求它：

- 用通俗语言解释概念。
- 在相关场景下优先基于用户自己的笔记回答。
- 当知识库没有支持材料时，明确说明。
- 给出简短、可执行的学习步骤，而不是泛泛建议。
- 使用检索笔记时包含来源引用。
- 不要把没有引用的外部推断伪装成来自用户笔记的内容。

Prompt 模板应放在独立模块中，方便学习者查看和修改。

## 错误处理

服务需要清晰处理常见错误：

- 缺少 API Key 时，在启动或健康检查中返回配置错误。
- `knowledge_base/` 为空时，索引接口仍然成功返回，但文件数为 0，并给出清晰提示。
- 空字符串或纯空白聊天消息返回 HTTP 422 校验错误。
- 检索失败时，转换为工具错误结果，让 Agent 可以解释发生了什么。
- 流式输出过程中出错时，在可行情况下发送最后一个 SSE 错误事件后再关闭连接。

## 测试策略

测试优先覆盖确定性逻辑：

- 配置加载。
- Markdown 文件发现。
- 文本块元数据保留。
- 计算器安全性。
- 学习计划数据结构。
- 图路由辅助函数。
- 空消息的 API 校验。

依赖真实模型的集成测试应设为可选，并在没有 API Key 时跳过。这样可以保证本地测试快速且稳定。

## 项目结构

预期结构：

```text
agent_learn/
  pyproject.toml
  README.md
  .env.example
  knowledge_base/
    README.md
  src/
    learning_agent/
      __init__.py
      config.py
      api/
        __init__.py
        app.py
        schemas.py
        sse.py
      agent/
        __init__.py
        graph.py
        prompts.py
        state.py
      knowledge/
        __init__.py
        indexer.py
        retriever.py
        documents.py
      tools/
        __init__.py
        calculator.py
        learning_notes.py
        study_plan.py
      llm/
        __init__.py
        factory.py
  tests/
    test_config.py
    test_documents.py
    test_calculator.py
    test_study_plan.py
    test_api_validation.py
```

## 技术选型

- Python 3.11 或更高版本：使用现代类型系统，并保持生态兼容性。
- FastAPI：实现小而清晰的服务层。
- Uvicorn：本地开发运行服务。
- LangChain：提供常见 LLM 应用开发组件。
- LangGraph：显式编排 Agent 工作流。
- Milvus Lite：第一版使用轻量本地向量存储，避免一开始引入 Docker 复杂度。
- OpenAI 模型：用于聊天模型和 Embedding。
- Pydantic：定义请求、响应和内部结构化数据。
- pytest：编写测试。
- python-dotenv：加载本地环境变量。

## 成功标准

第一版项目达到以下效果即视为成功：

- 学习者可以把 Markdown 笔记放入 `knowledge_base/`。
- 调用索引接口后，系统可以把笔记文本块写入 Milvus Lite。
- 调用 `/chat/stream` 后，Agent 可以流式返回答案。
- 当 Agent 使用 RAG 时，能够引用笔记来源。
- 代码清楚展示 LangGraph 的状态和节点流转。
- README 说明如何安装、索引、聊天，以及如何按模块学习代码。
- 不依赖真实模型调用的确定性测试可以在本地通过。

