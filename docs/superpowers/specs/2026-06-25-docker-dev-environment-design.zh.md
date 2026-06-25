# Learning Agent 开发版 Docker Compose 设计文档

## 1. 背景与目标

当前项目已经具备 Python 后端、FastAPI 接口、DeepSeek 聊天模型、本地 BGE Embedding 和 Milvus Lite 向量存储。用户希望把项目相关运行环境迁移到 Docker，减少本机全局环境和虚拟环境污染，方便后续迁移、清理和复现。

本阶段目标是提供一套开发版 Docker Compose 环境，让项目可以通过容器运行、测试和调试，同时保留本机源码编辑体验。

成功标准：

- 本机不需要直接安装项目 Python 依赖即可运行后端。
- 容器内安装 Python 依赖并启动 FastAPI。
- 源码从本机挂载到容器，修改代码后可热更新。
- `.env` 仍由用户本地维护，真实 API Key 不进入 Git。
- `.data` 和 Hugging Face 模型缓存可持久化，避免容器重建后丢索引或重复下载模型。
- Docker 文件结构清晰，用户可以一键启动、一键测试、一键清理容器资源。

## 2. 范围

### 2.1 本阶段包含

- 新增开发用 `Dockerfile.dev`。
- 新增 `docker-compose.yml`。
- 新增 `.dockerignore`，避免把虚拟环境、缓存、Git 元数据和本地数据放进镜像构建上下文。
- 新增 Docker 环境变量示例文件。
- 增加 Docker 运行、测试、索引、聊天和清理说明。
- 保持 DeepSeek API Key 只来自本机 `.env` 或用户显式传入的环境变量。
- 挂载源码、知识库、Milvus Lite 数据目录和模型缓存。
- 为未来前端容器预留端口和 compose 结构，但首版只要求 Python 后端容器稳定运行。

### 2.2 本阶段不包含

- 生产部署镜像。
- 云服务器部署。
- HTTPS、域名、反向代理和证书。
- Docker 内置真实 API Key。
- 自动删除本机 `.venv`。
- 独立 Milvus Server 集群。
- 前端容器的完整实现；前端任务仍按 Web 聊天展示版计划继续推进。

## 3. 方案比较

### 方案 A：开发版 Docker Compose

源码通过 bind mount 挂载，容器中运行 `uvicorn --reload`。依赖安装在镜像中，数据和模型缓存通过 volume 或目录挂载持久化。

优点：

- 最适合当前学习和开发阶段。
- 本地可以继续用编辑器和 Codex 修改源码。
- 容器重建即可刷新依赖环境。
- 后续加前端服务和测试服务比较自然。

缺点：

- 镜像不是最小体积。
- bind mount 在不同系统上的文件同步性能略有差异。

### 方案 B：演示版单镜像

构建一个更接近生产的镜像，把源码复制进镜像，不依赖本机挂载。

优点：

- 更容易拿去演示或部署。
- 运行时环境更固定。

缺点：

- 不适合频繁改代码。
- 每次修改都要重新构建镜像。
- 当前项目还在开发 Web 功能，过早做演示镜像收益不高。

### 方案 C：开发版和演示版同时做

同时提供开发 compose 和演示镜像。

优点：

- 覆盖完整。

缺点：

- 一次性工作量更大。
- 容易在项目还没稳定时维护两套入口。

推荐选择方案 A。本阶段先把开发环境放进 Docker，等 Web 聊天功能稳定后再补方案 B。

## 4. 目标架构

```mermaid
flowchart LR
    Dev["本机源码 / 编辑器 / Git"] -->|bind mount| Api["Docker: learning-agent-api"]
    Env["本机 .env"] -->|env_file| Api
    Api -->|"8000"| Browser["浏览器 / Codex App"]
    Api --> Data["挂载 .data / Milvus Lite"]
    Api --> Cache["Docker volume: Hugging Face cache"]
    Api --> KB["挂载 knowledge_base"]
    Api --> DeepSeek["DeepSeek API"]
```

职责划分：

- 本机：保存源码、Git 历史、`.env` 和开发工具。
- API 容器：运行 Python、FastAPI、LangChain、LangGraph、BGE 和 Milvus Lite。
- `.data` 挂载：保存 Milvus Lite 数据库。
- Hugging Face 缓存 volume：保存 BGE 模型文件。
- `.env`：提供 DeepSeek Key 和运行配置，不提交。

## 5. 文件设计

新增或修改文件：

- `.dockerignore`：控制构建上下文，排除 `.git`、`.venv`、`.data`、缓存、工作树和前端依赖目录。
- `Dockerfile.dev`：开发镜像，基于 Python 3.11 slim，安装系统运行依赖和项目 Python 依赖。
- `docker-compose.yml`：定义 `api` 服务、端口、环境变量、挂载和健康检查。
- `.env.docker.example`：Docker 场景下的安全环境变量示例，不包含真实 Key。
- `docs/learning/docker-dev.zh.md`：中文 Docker 使用指南。
- `README.md`：加入 Docker 开发入口和清理说明。
- `tests/test_docker_config.py`：用轻量静态测试保护 Docker 文件关键配置。

## 6. 容器运行设计

`api` 服务使用以下行为：

- 工作目录：`/app`
- 启动命令：`uvicorn learning_agent.api.app:app --host 0.0.0.0 --port 8000 --reload`
- 暴露端口：`8000:8000`
- 环境文件：`.env`
- 默认变量：
  - `DATA_DIR=/app/.data`
  - `KNOWLEDGE_BASE_DIR=/app/knowledge_base`
  - `HF_HOME=/cache/huggingface`
  - `TRANSFORMERS_CACHE=/cache/huggingface/transformers`
- 挂载：
  - 当前项目目录到 `/app`
  - `.data` 到 `/app/.data`
  - `knowledge_base` 到 `/app/knowledge_base`
  - Docker volume 到 `/cache/huggingface`

开发模式保留 `--reload`，因此修改后端代码后容器自动重启服务。

## 7. 数据和缓存策略

### 7.1 项目数据

Milvus Lite 数据保存在项目 `.data` 目录。这样用户可以清楚看到项目数据位置，也可以按需备份或删除。

### 7.2 模型缓存

BGE 模型缓存放入 Docker volume，例如 `learning_agent_hf_cache`。这样删除容器不会删除模型，删除 volume 才会清理模型缓存。

### 7.3 本机 `.venv`

本阶段不会自动删除 `.venv`。Docker 运行验证通过后，用户可以手动决定是否删除。本项目后续以 Docker 为主要运行方式时，`.venv` 只作为可选本地开发环境。

## 8. 安全设计

- `.env` 不提交。
- `.env.docker.example` 不包含真实 Key。
- Compose 通过 `env_file: .env` 读取配置。
- Dockerfile 不使用 `ARG` 或 `ENV` 写入 API Key。
- 文档明确提醒：已经在聊天中暴露过的 Key 需要作废并重新生成。
- `.dockerignore` 排除 `.env`，避免构建上下文包含真实密钥。

## 9. 验证设计

需要验证三层：

1. 静态配置测试：检查 Dockerfile、Compose 和 `.dockerignore` 包含关键安全与运行配置。
2. 镜像构建验证：执行 `docker compose build api`。
3. 容器运行验证：执行 `docker compose up api` 后访问 `GET /health`。

若本机网络无法下载 Python 依赖或 BGE 模型，文档必须说明这是网络问题，不把失败误判为项目代码失败。

## 10. 实施顺序

1. 先写静态测试，保护 Docker 文件的关键约束。
2. 新增 Dockerfile、Compose、dockerignore 和环境示例。
3. 更新 README 和中文 Docker 指南。
4. 执行静态测试。
5. 在用户允许网络访问时执行 Docker 构建和启动验证。

## 11. 与现有 Web 聊天计划的关系

Docker 开发环境是横向基础设施，不替代 Web 聊天展示版计划。完成后，后续 Task 7 到 Task 13 可以在容器里运行后端，前端仍按现有计划逐步实现。

