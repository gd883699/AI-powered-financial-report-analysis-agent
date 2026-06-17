# 代码流程学习指南

这份文档按“一个请求如何穿过系统”的方式解释项目，适合你边看代码边理解 Agent 后端的组成。

## 先看整体图

```mermaid
flowchart TD
    A["用户请求"] --> B["FastAPI: api/app.py"]
    B --> C{"请求类型"}
    C -->|GET /health| D["返回服务状态"]
    C -->|POST /documents/index| E["knowledge/indexer.py"]
    C -->|POST /chat/stream| F["agent/graph.py"]
    E --> G["knowledge/documents.py: 发现并切分 Markdown"]
    G --> H["VectorStore: 内存或 Milvus"]
    F --> I["choose_tools: 选择工具"]
    I --> J["执行工具: 检索/计划/计算"]
    J --> K["prompts.py: 组装 Prompt"]
    K --> L["Chat Model"]
    L --> M["SSE: delta + metadata"]
```

## 推荐阅读顺序

### 第一步：配置从哪里来

入口文件：`src/learning_agent/config.py`

核心对象是 `Settings`。它负责读取：

- `OPENAI_API_KEY`
- `CHAT_MODEL`
- `EMBEDDING_MODEL`
- `KNOWLEDGE_BASE_DIR`
- `DATA_DIR`
- `MILVUS_COLLECTION`

你可以先理解两个属性：

- `has_openai_api_key`：判断是否能启用真实模型。
- `milvus_db_path`：返回 Milvus Lite 的本地数据库文件路径。

为什么先看配置？因为 API、LLM、Milvus、知识库目录都依赖它。

## API 请求流程

入口文件：`src/learning_agent/api/app.py`

这个文件最重要的是 `create_app()`。它支持传入假的 `vector_store` 和 `chat_model`，所以测试不需要真实 OpenAI 调用。

### 运行时初始化

```mermaid
flowchart TD
    A["create_app()"] --> B["读取 Settings"]
    B --> C{"有 OPENAI_API_KEY?"}
    C -->|是| D["创建 OpenAI Embeddings"]
    D --> E["创建 Milvus Lite store"]
    E --> F["创建 ChatOpenAI"]
    C -->|否| G["使用 InMemoryVectorStore"]
    F --> H["注册 FastAPI 路由"]
    G --> H
```

关键设计点：

- 没有 API Key 时，服务仍然可以启动。
- 有 API Key 时，默认接入 OpenAI 和 Milvus Lite。
- 测试可以注入 fake model 和 in-memory store，避免网络依赖。

### `/health`

这个端点只返回：

```json
{"status":"ok","has_openai_api_key":false}
```

它帮助你确认服务有没有启动、配置是否准备好。

### `/documents/index`

这个端点调用：

```python
index_markdown_directory(settings.knowledge_base_dir, store)
```

流程是：

1. 从 `knowledge_base/` 找到 Markdown 文件。
2. 切分成 `DocumentChunk`。
3. 写入 `VectorStore`。
4. 返回索引了几个文件、几个 chunk。

### `/chat/stream`

这个端点接收：

```json
{"message":"根据我的笔记解释 LangGraph"}
```

然后：

1. Pydantic 校验 `ChatRequest`。
2. 如果没有 chat model，返回 SSE error 事件。
3. 如果有 chat model，调用 `run_learning_agent()`。
4. 将 answer 包成 `event: delta`。
5. 将 sources 和 tools_used 包成 `event: metadata`。

## SSE 是什么

文件：`src/learning_agent/api/sse.py`

SSE 的格式很简单：

```text
event: delta
data: {"text":"hello"}

```

本项目用 `format_sse(event, data)` 统一生成字符串。这样测试可以直接断言输出格式。

## 知识库索引流程

### 发现 Markdown

文件：`src/learning_agent/knowledge/documents.py`

函数：

```python
discover_markdown_files(root)
```

它会递归查找 `.md` 文件，并排序返回。排序让测试稳定，也让索引顺序可预测。

### 切分 Markdown

函数：

```python
load_and_chunk_markdown(root, chunk_size=800, chunk_overlap=120)
```

它使用 LangChain 的 `RecursiveCharacterTextSplitter`，并把每个文本块包装成：

```python
DocumentChunk(
    text="...",
    source_path="README.md",
    chunk_id="README.md:0",
)
```

`source_path` 和 `chunk_id` 很重要，因为最终回答需要引用来源。

### 写入索引

文件：`src/learning_agent/knowledge/indexer.py`

函数：

```python
index_markdown_directory(root, vector_store)
```

它不关心底层是内存还是 Milvus，只依赖 `VectorStore` 协议。

这就是一个重要设计点：上层业务依赖接口，不依赖具体数据库。

## 检索层怎么设计

文件：`src/learning_agent/knowledge/retriever.py`

这里有四个核心概念：

- `RetrievedChunk`：检索结果。
- `VectorStore`：协议，定义 `add_chunks()` 和 `search()`。
- `InMemoryVectorStore`：测试和无 API Key 场景使用。
- `MilvusVectorStore`：运行时包装 LangChain Milvus。

### 为什么需要 InMemoryVectorStore

它让测试变得稳定：

- 不需要 OpenAI。
- 不需要 Milvus。
- 不需要网络。
- 可以直接构造 chunk 并搜索。

### 为什么需要 MilvusVectorStore

LangChain Milvus 的接口和本项目想要的接口不一样，所以用一个 wrapper 适配：

```python
DocumentChunk -> add_texts(texts, metadatas)
similarity_search_with_score() -> RetrievedChunk
```

## Agent 工作流

入口文件：`src/learning_agent/agent/graph.py`

核心函数：

```python
run_learning_agent(message, vector_store, chat_model)
```

它会创建并运行 LangGraph。

### 状态结构

文件：`src/learning_agent/agent/state.py`

`AgentState` 保存：

- `message`：用户输入。
- `selected_tools`：选中的工具名。
- `retrieved_chunks`：检索到的笔记。
- `tools_used`：实际使用的工具。
- `tool_answer_parts`：工具输出，例如学习计划 JSON。
- `answer`：模型最终回答。

### 节点 1：route_tools

函数：

```python
choose_tools(message)
```

规则示例：

- 包含“笔记 / 知识库 / 根据我的 / LangGraph / Python”：使用 `search_learning_notes`。
- 包含“计划 / 学习路线 / 7 天”：使用检索和学习计划工具。
- 包含“计算 / + / - / * / /”：只使用 `calculate`。

这是一个规则路由器，优点是简单、可测试；缺点是不够智能。

### 节点 2：run_tools

函数：

```python
_run_tools(state, vector_store)
```

它根据 `selected_tools` 执行工具：

- `search_learning_notes`：查知识库。
- `create_study_plan`：生成 7 天学习计划。
- `calculate`：计算表达式。

执行结果会写入状态，后面组装 Prompt 时会用到。

### 节点 3：answer

函数：

```python
_answer(state, chat_model)
```

它会把两类上下文放入 Prompt：

- 知识库上下文：来自 `retrieved_chunks`。
- 工具执行结果：来自 `tool_answer_parts`。

然后调用：

```python
chat_model.invoke(prompt)
```

## Prompt 怎么看

文件：`src/learning_agent/agent/prompts.py`

`SYSTEM_PROMPT` 定义 Agent 的角色：

- 它是个人学习教练。
- 如果用了知识库内容，必须引用来源。
- 没有知识库支持时要明确说明。
- 给出简短可执行的学习建议。

`build_answer_prompt()` 会拼出完整 Prompt：

```text
系统要求
用户问题
知识库上下文
工具执行结果
请给出回答
```

这就是 RAG 和 Tool Calling 的交汇点：检索结果和工具结果最终都进入 Prompt。

## 工具层

### 计算器

文件：`src/learning_agent/tools/calculator.py`

它用 `ast.parse()` 解析表达式，只允许数字和常见数学运算。

为什么不用 `eval()`？

因为 `eval()` 可以执行任意 Python 代码，不适合暴露给 Agent。

### 学习计划

文件：`src/learning_agent/tools/study_plan.py`

它返回结构化对象：

```python
StudyPlan(
    goal="学习 LangGraph",
    items=[...]
)
```

目前是确定性模板，方便测试。后续可以让模型参与生成更灵活的计划。

### 学习笔记检索

文件：`src/learning_agent/tools/learning_notes.py`

它只是薄薄包装：

```python
vector_store.search(query, limit=limit)
```

这样 Agent 不直接依赖 store 的内部实现。

## LLM 和 Milvus 工厂

文件：`src/learning_agent/llm/factory.py`

这里负责创建真实运行时依赖：

- `build_chat_model(settings)` 创建 `ChatOpenAI`。
- `build_embeddings(settings)` 创建 `OpenAIEmbeddings`。
- `build_milvus_uri(settings)` 创建 `.data/milvus_lite.db` 路径。

它们集中在一个文件里，方便以后替换模型供应商。

## 测试怎么看

测试文件在 `tests/`。

推荐阅读顺序：

1. `tests/test_config.py`：配置默认值。
2. `tests/test_documents.py`：Markdown 发现和切分。
3. `tests/test_retriever.py`：内存检索。
4. `tests/test_indexer.py`：索引流程。
5. `tests/test_calculator.py`：安全计算器。
6. `tests/test_study_plan.py`：学习计划工具。
7. `tests/test_agent_routing.py`：工具路由。
8. `tests/test_agent_graph.py`：LangGraph 工作流。
9. `tests/test_api_app.py`：FastAPI 端点。

这些测试的共同原则是：确定性逻辑必须可测试，真实模型调用不放进默认测试。

## 两条主线流程

### 主线一：索引知识库

```mermaid
sequenceDiagram
    participant User as 用户
    participant API as FastAPI
    participant Indexer as indexer.py
    participant Docs as documents.py
    participant Store as VectorStore

    User->>API: POST /documents/index
    API->>Indexer: index_markdown_directory()
    Indexer->>Docs: discover_markdown_files()
    Indexer->>Docs: load_and_chunk_markdown()
    Indexer->>Store: add_chunks(chunks)
    Store-->>Indexer: 写入完成
    Indexer-->>API: IndexResult
    API-->>User: files_indexed / chunks_indexed
```

### 主线二：聊天问答

```mermaid
sequenceDiagram
    participant User as 用户
    participant API as FastAPI
    participant Graph as LangGraph
    participant Tools as Tools
    participant Store as VectorStore
    participant Model as Chat Model

    User->>API: POST /chat/stream
    API->>Graph: run_learning_agent()
    Graph->>Graph: choose_tools()
    Graph->>Tools: run selected tools
    Tools->>Store: search(query)
    Store-->>Tools: RetrievedChunk[]
    Tools-->>Graph: tool outputs
    Graph->>Model: invoke(prompt)
    Model-->>Graph: answer
    Graph-->>API: AgentState
    API-->>User: SSE delta
    API-->>User: SSE metadata
```

## 当前代码的学习重点

这个项目最值得学习的不是某个库的 API，而是这些工程边界：

- API 层不直接写检索细节。
- Agent 层不关心 Milvus 具体怎么存。
- 工具先写成普通 Python 函数，再交给 Agent 使用。
- 测试用 fake model 和 in-memory store，把真实外部依赖隔离出去。
- Prompt 单独放文件，方便调整 Agent 行为。
- 运行时依赖由 factory 创建，方便替换模型和数据库。

## 可以继续练习的方向

1. 给 `/chat/stream` 做真正 token 级流式输出。
2. 把 `choose_tools()` 从规则改成模型分类。
3. 给 `MilvusVectorStore` 增加真实集成测试。
4. 为 `knowledge_base/` 增加更多样例笔记。
5. 做一个简单 CLI，让你不用 curl 也能聊天。
6. 增加 Web UI，把 SSE 结果实时显示出来。
