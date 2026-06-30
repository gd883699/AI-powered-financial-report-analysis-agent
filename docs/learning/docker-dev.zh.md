# Docker 开发环境指南

## 目标

这套 Docker Compose 配置用于开发阶段。源码仍保存在本机，Python 运行环境、项目依赖和后端服务运行在容器中。

当前 Compose 只管理后端 `api` 服务。前端使用本机 Node.js 启动，但依赖只安装在项目内的 `frontend/node_modules`，不会安装到全局环境。

## 首次准备

复制环境变量示例：

```bash
cp .env.docker.example .env
```

编辑 `.env`，填入重新生成后的 DeepSeek API Key：

```text
DEEPSEEK_API_KEY=你的新 Key
```

不要把 `.env` 提交到 Git。`.env` 缺失时 compose 仍可解析，`/health` 可以运行，但聊天模型需要 Key，否则会提示未配置。

## 构建镜像

```bash
docker compose build api
```

## 启动后端

```bash
docker compose up api
```

访问：

```text
http://localhost:8000/health
```

## 在容器里运行测试

```bash
docker compose run --rm api pytest -q
```

## 索引知识库

```bash
curl -X POST http://localhost:8000/documents/index
```

首次索引会下载 BGE 模型，耗时取决于网络。模型缓存保存在 Docker volume `learning_agent_hf_cache`。

## 流式聊天

```bash
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"根据我的笔记解释 LangGraph"}'
```

## 启动 Web 前端

前端依赖安装在项目目录里：

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

访问：

```text
http://127.0.0.1:5173/
```

前端默认连接：

```text
http://localhost:8000
```

如果后端地址不同，可以在启动前端时设置：

```bash
VITE_API_BASE_URL=http://localhost:8000 npm run dev -- --host 127.0.0.1
```

如果页面显示“后端未连接”，先确认后端健康状态：

```bash
curl http://localhost:8000/health
```

如果刚修改过 `.env`，不要只用 `docker compose restart api`，应重建容器：

```bash
docker compose up -d --force-recreate api
```

## 常用清理

停止容器：

```bash
docker compose down
```

删除容器和镜像：

```bash
docker compose down --rmi local
```

删除模型缓存 volume：

```bash
docker volume rm web-chat_learning_agent_hf_cache
```

实际 volume 名称可能带有当前目录前缀，可用下面命令查看：

```bash
docker volume ls | grep learning_agent_hf_cache
```

删除 Milvus Lite 数据：

```bash
rm -rf .data
```

执行删除命令前请确认不再需要本地索引数据。

## 本机 `.venv`

Docker 跑通前不要删除 `.venv`。确认后端构建、测试、启动和聊天都能在 Docker 中完成后，`.venv` 可以作为可选本地环境保留或手动删除。
