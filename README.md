# Financial Report Analysis Agent

这是一个用于财报分析的 Python + React Agent 项目，面向上市公司年报内容总结、关键财务信息提取、风险识别和智能问答场景。

它目前包含：

- FastAPI 后端接口
- LangGraph Agent 工作流
- DeepSeek 聊天模型
- BGE 本地中文 Embedding
- Milvus Lite 本地向量库
- SSE 流式输出
- React + Vite Web 聊天工作台
- Docker Compose 开发版后端环境
- pytest / Vitest 自动化测试

## 推荐开发方式

为了不污染 MacBook 全局 Python 环境，推荐使用 Docker 运行后端；前端依赖安装在项目内的 `frontend/node_modules`，不会全局安装。

### 1. 准备环境变量

```bash
cp .env.docker.example .env
```

然后在 `.env` 中填写你重新生成的 DeepSeek API Key：

```text
DEEPSEEK_API_KEY=你的新 Key
```

注意：

- `.env` 已被 Git 忽略，不要提交。
- 不要把 Key 写入 README、测试、截图、日志或聊天记录。
- 如果修改了 `.env`，需要重建或重建容器：

```bash
docker compose up -d --force-recreate api
```

### 2. 启动 Docker 后端

```bash
docker compose up -d api
```

检查后端状态：

```bash
curl http://localhost:8000/health
```

### 3. 索引财报资料

```bash
curl -X POST http://localhost:8000/documents/index
```

首次索引会下载本地 BGE 模型，耗时取决于网络。以后修改 `knowledge_base/` 下的财报资料后，也需要重新调用这个接口。

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

然后访问：

```text
http://127.0.0.1:5173/
```

前端会连接默认后端：

```text
http://localhost:8000
```

如果后端地址不同，可以在启动前端前设置：

```bash
VITE_API_BASE_URL=http://localhost:8000 npm run dev -- --host 127.0.0.1
```

## 本机 Python 可选方式

如果你想不用 Docker，也可以在项目目录内创建虚拟环境：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn learning_agent.api.app:app --reload
```

这种方式只使用项目内 `.venv`，不要使用系统 Python 全局安装依赖。

## 测试

后端本机测试：

```bash
.venv/bin/python -m pytest -q
```

后端 Docker 测试：

```bash
docker compose run --rm api pytest -q
```

前端测试：

```bash
cd frontend
npm run lint
npm test
npm run build
```

## API 调试

索引财报资料：

```bash
curl -X POST http://localhost:8000/documents/index
```

流式聊天：

```bash
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"总结这份年报的核心经营表现，并列出主要风险"}'
```

`curl -N` 看到的 `event: delta` / `data: {"text":"..."}` 是 SSE 协议原始帧。浏览器前端会解析这些帧，并把 `text` 增量拼接成正常聊天回答。

## 常见问题

### 为什么页面显示后端未连接？

先检查：

```bash
curl http://localhost:8000/health
```

如果 `embedding_model_ready` 或 `vector_store_ready` 是 `false`，重新索引：

```bash
curl -X POST http://localhost:8000/documents/index
```

如果刚修改了 `.env`，不要只用 `docker compose restart api`，应使用：

```bash
docker compose up -d --force-recreate api
```

### 为什么终端里流式回答是一段一段的？

后端使用 SSE 流式输出，模型每生成一小段文字就发送一个 `delta` 事件。这样浏览器可以边生成边显示，不必等完整回答结束。

### 如何清理 Docker 环境？

停止容器：

```bash
docker compose down
```

删除本项目镜像：

```bash
docker compose down --rmi local
```

删除模型缓存 volume 前先确认不再需要：

```bash
docker volume ls | grep learning_agent_hf_cache
docker volume rm web-chat_learning_agent_hf_cache
```

删除 Milvus Lite 本地索引数据前也要确认：

```bash
rm -rf .data
```

## 代码阅读路线

建议按这个顺序读代码：

1. `src/learning_agent/config.py`：配置如何进入应用。
2. `src/learning_agent/knowledge/documents.py`：财报资料如何变成文本块。
3. `src/learning_agent/knowledge/retriever.py`：向量库接口和 Milvus Lite 适配。
4. `src/learning_agent/tools/`：Agent 可以调用哪些确定性工具。
5. `src/learning_agent/agent/graph.py`：LangGraph 如何组织 Agent 流程。
6. `src/learning_agent/agent/streaming.py`：模型 token 如何变成 SSE 事件。
7. `src/learning_agent/api/app.py`：FastAPI 如何暴露索引和聊天接口。
8. `frontend/src/api/`：前端如何解析 POST SSE。
9. `frontend/src/chat/`：React reducer 如何合并流式状态。
10. `frontend/src/components/`：财报分析界面如何展示消息和来源。

更详细的中文项目材料：

- [中文实施计划](docs/superpowers/plans/2026-06-12-personal-learning-knowledge-agent.zh.md)
- [最新开发交接记录](docs/learning/latest-handoff.zh.md)
- [代码流程学习指南](docs/learning/code-flow.zh.md)
- [Docker 开发环境指南](docs/learning/docker-dev.zh.md)
- [Web 聊天展示版代码流程](docs/learning/web-chat-flow.zh.md)
