# Financial Report Analysis Agent

这是一个用于财报分析的 Python + React Agent 项目，面向上市公司年报内容总结、关键财务信息提取、风险识别和智能问答场景。

## 10 分钟 Demo Handoff

这条路径面向第一次拿到项目的人：按顺序执行，目标是在浏览器里完成一次“上传年报 PDF、查看解析结果、提出财报分析问题”的体验。

### 0. 准备配置

```bash
cp .env.docker.example .env
```

在 `.env` 中填写：

```text
DEEPSEEK_API_KEY=你的 DeepSeek API Key
```

不要把 `.env`、API Key、运行日志或截图中的密钥提交到 Git。

### 1. 一键启动后端和前端

打开两个终端。

终端 A：启动 Docker 后端。

```bash
docker compose up -d api
curl http://localhost:8000/health
```

预期看到类似结果：

```json
{
  "status": "ok",
  "chat_model_ready": true,
  "embedding_model_ready": false,
  "vector_store_ready": false,
  "chat_model": "deepseek-v4-flash"
}
```

终端 B：启动 Web 前端。

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

浏览器打开：

```text
http://127.0.0.1:5173/
```

页面右上角会显示当前模型名。首次打开时，如果向量库还没索引，连接状态可能显示未就绪；完成下一步索引后刷新页面即可。

### 2. 索引财报资料

回到终端 A：

```bash
curl -X POST http://localhost:8000/documents/index
```

预期看到类似结果：

```json
{
  "files_indexed": 1,
  "chunks_indexed": 1,
  "embedding_model": "BAAI/bge-small-zh-v1.5",
  "message": "Indexed 1 files into 1 chunks"
}
```

首次索引会加载本地 BGE 模型，耗时取决于本机和网络缓存状态。

### 3. 上传 PDF

在浏览器左侧报告面板点击 `上传 PDF`。

可直接选择仓库内置样例文件：

```text
tests/fixtures/sample-annual-report.pdf
```

上传成功后，预期左侧报告面板显示：

- 公司/标题：`Example Technology Co Ltd`
- 年份：`2025`
- 页数：`2`
- 文件：`sample-annual-report.pdf`
- Source chunks：至少看到第 1 页和第 2 页的文本块

### 4. 查看 Metrics / Risks

上传 PDF 后，左侧报告面板包含：

- `指标`：展示结构化财务指标；如果当前后端未返回结构化指标，显示 `暂无结构化指标`。
- `风险`：展示结构化风险项；如果当前后端未返回结构化风险，显示 `暂无结构化风险`。
- `Source chunks`：展示 PDF 解析出的原文片段和页码，供核对来源。

当前 demo 的 PDF 上传接口主要验证“PDF 解析和来源定位”闭环；metrics / risks 面板已经接入前端展示结构，后端没有返回结构化结果时会显示空状态。

### 5. 提问示例

在右侧聊天框输入以下任一问题：

```text
总结这份年报的核心经营表现，并列出主要风险
```

```text
请用三点说明公司的收入、利润和现金流情况
```

```text
这份财报有哪些经营风险、财务风险或审计风险？请给出依据
```

```text
如果我是投资分析师，应该优先关注这份年报里的哪些信号？
```

### 6. Expected Output 示例

聊天区预期会按 SSE 流式显示阶段状态：

```text
正在阅读问题并规划分析路径
正在检索资料并执行研究工具
正在生成回答
正在校验回答依据
回答完成
```

回答内容预期类似：

```text
这份年报显示公司在报告期内实现收入增长，但需要同时关注现金流变化和客户集中度风险。

核心经营表现：
1. 收入端：报告披露 Operating revenue，为判断主营业务规模提供依据。
2. 利润端：报告披露 Net profit，可用于评估盈利能力。
3. 现金流端：如果经营活动现金流下降，需要进一步核对短期偿债压力。

主要风险：
1. 经营风险：客户需求下降可能影响收入。
2. 财务风险：现金流下降或短期借款增加可能带来流动性压力。
```

如果回答使用了知识库检索结果，页面会显示来源按钮；点击来源后，右侧来源面板会展示文件路径、chunk id 和原文摘录。

### 7. Demo 验收清单

- `GET /health` 返回 `status: ok`。
- 前端可访问 `http://127.0.0.1:5173/`。
- 上传 `tests/fixtures/sample-annual-report.pdf` 后可看到报告 metadata 和 source chunks。
- `指标` 与 `风险` 区域可见；无结构化结果时显示空状态。
- 聊天问题可流式返回回答。
- 回答结束后可看到阶段 trace、来源或校验状态。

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
