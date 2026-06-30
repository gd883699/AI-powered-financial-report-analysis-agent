# Web 聊天展示版代码流程

这份文档按“一个问题如何从浏览器进入 Agent，再流式回到页面”的顺序解释项目。它适合配合代码阅读，不追求一次背完所有细节。

## 1. 从浏览器到 FastAPI

浏览器入口是 `frontend/src/App.tsx`。页面加载后会调用 `getHealth()`，确认后端、聊天模型、Embedding 和向量库是否可用。

用户发送问题时，`useChat()` 调用 `streamChat()`，前端用 `fetch()` 向 FastAPI 发起：

```text
POST /chat/stream
```

后端入口在 `src/learning_agent/api/app.py`。它会：

1. 校验请求体 `ChatRequest`。
2. 确认向量库和聊天模型可用。
3. 调用 `stream_learning_agent()`。
4. 把每个 Agent 事件格式化成 SSE 帧。

```mermaid
sequenceDiagram
    participant U as 用户
    participant R as React
    participant A as FastAPI
    participant G as LangGraph/Agent
    participant M as DeepSeek

    U->>R: 输入问题并发送
    R->>A: POST /chat/stream
    A->>G: stream_learning_agent(message)
    G->>A: status: retrieving
    A-->>R: event: status
    G->>M: astream(prompt)
    M-->>G: token/text chunk
    G-->>A: delta
    A-->>R: event: delta
    G-->>A: metadata + completed
    A-->>R: sources/tools/model
    R-->>U: 拼接并渲染回答
```

## 2. POST SSE 为什么不用 EventSource

浏览器原生 `EventSource` 适合 `GET` 请求，但本项目聊天接口需要传递 JSON 请求体：

```json
{"message":"根据我的笔记解释 LangGraph"}
```

所以前端使用 `fetch()` 发起 `POST`，再读取 `response.body` 的 `ReadableStream`。

相关文件：

- `frontend/src/api/client.ts`
- `frontend/src/api/sse.ts`

`parseSseStream()` 负责把原始文本帧：

```text
event: delta
data: {"text":"你好"}
```

解析成类型化对象：

```ts
{ event: 'delta', data: { text: '你好' } }
```

## 3. Agent 如何准备检索和工具上下文

核心逻辑在：

- `src/learning_agent/agent/graph.py`
- `src/learning_agent/agent/streaming.py`

流程是：

1. `route_tools()` 根据用户问题选择工具。
2. `run_tools()` 执行检索、学习计划或计算工具。
3. 检索结果和工具结果被整理进 Prompt。
4. Prompt 交给聊天模型生成最终回答。

检索工具依赖统一的 `VectorStore` 协议，因此测试可以用 `InMemoryVectorStore`，真实运行时可以用 Milvus Lite。

## 4. DeepSeek Token 如何变成 delta 事件

`stream_learning_agent()` 调用：

```python
chat_model.astream(prompt)
```

DeepSeek 每返回一个文本片段，后端会产出：

```python
{"event": "delta", "data": {"text": "..."}}
```

FastAPI 再用 `format_sse()` 转成 SSE：

```text
event: delta
data: {"text":"..."}
```

这就是你在 `curl -N` 里看到回答被拆成很多小段的原因。前端不会直接显示这些协议帧，而是只取 `data.text` 追加到当前助手消息里。

## 5. React reducer 如何合并流式状态

状态管理在：

- `frontend/src/chat/useChat.ts`
- `frontend/src/chat/reducer.ts`

主要 action：

- `requestStarted`：追加用户消息和空的助手消息。
- `statusReceived`：更新“正在检索 / 正在生成”等状态。
- `deltaReceived`：把文本追加到当前助手消息。
- `metadataReceived`：保存来源、工具和模型信息。
- `requestCompleted`：把助手消息标记为完成。
- `requestFailed`：保存错误，显示重试按钮。
- `requestStopped`：用户中断时标记为停止。

这种 reducer 方式的好处是：网络流一段段到达，但 UI 状态变化仍然是确定、可测试的。

## 6. 引用编号如何映射到来源卡片

后端 metadata 里返回：

```json
{
  "sources": [
    {
      "path": "README.md",
      "title": "README",
      "chunk_id": "README.md:0",
      "excerpt": "..."
    }
  ]
}
```

前端收到后：

1. `chatReducer()` 对重复来源去重。
2. `MessageList` 渲染 `来源 1`、`来源 2` 这类按钮。
3. 点击来源按钮会调用 `selectSource(index)`。
4. `SourcePanel` 根据 `selectedSource` 高亮对应卡片，并展示路径、chunk id 和摘录。

相关文件：

- `frontend/src/components/MessageList.tsx`
- `frontend/src/components/SourcePanel.tsx`

## 7. BGE 与 Milvus Lite 的职责

索引流程如下：

```mermaid
sequenceDiagram
    participant C as curl/前端操作
    participant A as FastAPI
    participant D as Markdown Loader
    participant E as BGE Embedding
    participant V as Milvus Lite

    C->>A: POST /documents/index
    A->>D: 读取 knowledge_base/*.md
    D-->>A: DocumentChunk[]
    A->>E: embed_documents(chunks)
    E-->>A: 向量
    A->>V: 写入 text/source_path/chunk_id/vector
    V-->>A: indexed
    A-->>C: files_indexed/chunks_indexed
```

BGE 的职责是把中文文本变成向量。Milvus Lite 的职责是保存向量，并在提问时找出相似的知识块。

相关文件：

- `src/learning_agent/knowledge/documents.py`
- `src/learning_agent/knowledge/embeddings.py`
- `src/learning_agent/knowledge/indexer.py`
- `src/learning_agent/knowledge/retriever.py`

## 8. 错误、停止和重试流程

后端会把内部异常映射成安全错误，不把 API Key、授权头、Python 堆栈暴露给前端。

典型错误码：

- `MODEL_NOT_CONFIGURED`：未配置 DeepSeek Key。
- `MODEL_AUTH_FAILED`：Key 认证失败。
- `VECTOR_STORE_NOT_READY`：知识库还没准备好。
- `MODEL_TIMEOUT`：模型响应超时。
- `INTERNAL_ERROR`：其他内部错误。

前端处理方式：

- 收到 `event: error`：助手消息进入 `error` 状态，显示重试按钮。
- 用户点击停止：`AbortController.abort()` 中断请求。
- 用户点击重试：复用 `lastQuestion` 再次发送。

相关文件：

- `src/learning_agent/api/errors.py`
- `src/learning_agent/api/app.py`
- `frontend/src/chat/useChat.ts`
- `frontend/src/chat/reducer.ts`

## 9. 推荐阅读顺序

如果你想系统学习这个项目，建议这样读：

1. `README.md`：先跑起来。
2. `docs/learning/docker-dev.zh.md`：理解 Docker 后端环境。
3. `src/learning_agent/config.py`：理解配置和环境变量。
4. `src/learning_agent/api/app.py`：看 FastAPI 生命周期、健康检查、索引和聊天接口。
5. `src/learning_agent/knowledge/`：理解文档切分、Embedding 和向量检索。
6. `src/learning_agent/agent/streaming.py`：理解 Agent 如何流式输出。
7. `frontend/src/api/`：理解 POST SSE parser。
8. `frontend/src/chat/`：理解 reducer 状态机。
9. `frontend/src/components/`：理解 UI 如何消费状态。
10. `tests/` 和 `frontend/src/**/*.test.*`：用测试反推行为边界。

## 10. 下一步练习

你可以按难度做这些练习：

1. 给 `knowledge_base/` 添加一篇自己的学习笔记，然后重新调用 `/documents/index`。
2. 问一个明确依赖笔记的问题，观察来源卡片是否命中新增文件。
3. 给前端增加“重新索引知识库”按钮，调用 `POST /documents/index`。
4. 给 `SourcePanel` 增加搜索框，只过滤当前回答的来源。
5. 给后端增加非 Markdown 文档支持，例如 `.txt`。
6. 给聊天记录增加本地保存，刷新页面后仍能看到历史消息。
7. 把 Docker Compose 扩展成同时管理前端和后端两个服务。
