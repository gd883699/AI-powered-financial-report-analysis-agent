# Personal Learning Knowledge Agent

这是一个用于学习 Agent 开发的 Python 项目，主题是个人学习知识库 Agent。

## 技术栈

- FastAPI：后端接口
- SSE：流式输出
- LangChain：文档、Prompt、Retriever、工具封装
- LangGraph：Agent 状态图编排
- Milvus Lite：本地向量数据库
- DeepSeek：聊天模型
- BGE：本地中文 Embedding
- pytest：确定性测试

## 安装

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

在 `.env` 中填写：

```text
DEEPSEEK_API_KEY=你的新 Key
```

## Docker 开发环境

如果希望隔离本机 Python 环境，可以使用开发版 Docker Compose：

```bash
cp .env.docker.example .env
docker compose build api
docker compose up api
```

然后访问：

```text
http://localhost:8000/health
```

完整说明见 [Docker 开发环境指南](docs/learning/docker-dev.zh.md)。

## 运行测试

```bash
pytest -v
```

## 启动服务

```bash
uvicorn learning_agent.api.app:app --reload
```

## 索引知识库

```bash
curl -X POST http://127.0.0.1:8000/documents/index
```

## 流式聊天

```bash
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"根据我的笔记解释 LangGraph，并给我 7 天学习计划"}'
```

## 学习路线

1. 先看 `config.py`，理解配置如何进入应用。
2. 再看 `knowledge/documents.py`，理解 Markdown 如何变成文本块。
3. 接着看 `tools/`，理解 Agent 可以调用哪些确定性能力。
4. 然后看 `agent/graph.py`，理解 LangGraph 如何组织流程。
5. 最后看 `api/app.py`，理解 Agent 如何作为服务暴露出去。

更详细的中文学习材料：

- [中文实施计划](docs/superpowers/plans/2026-06-12-personal-learning-knowledge-agent.zh.md)
- [代码流程学习指南](docs/learning/code-flow.zh.md)
