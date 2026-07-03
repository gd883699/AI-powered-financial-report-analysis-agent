# Financial Report Analysis Frontend

这是财报分析 demo 的 React + Vite 前端。它负责：

- 连接 FastAPI 后端健康检查。
- 上传年报 PDF。
- 展示报告 metadata、metrics、risks 和 source chunks。
- 通过 POST SSE 消费流式聊天回答。
- 展示回答来源和校验状态。

## Demo 启动

先在项目根目录启动后端：

```bash
docker compose up -d api
curl http://localhost:8000/health
```

再启动前端：

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

访问：

```text
http://127.0.0.1:5173/
```

默认后端地址是：

```text
http://localhost:8000
```

如果后端端口或地址不同：

```bash
VITE_API_BASE_URL=http://localhost:8000 npm run dev -- --host 127.0.0.1
```

## Demo Flow

1. 打开页面后确认右上角显示模型名。
2. 左侧点击 `上传 PDF`。
3. 选择仓库内置样例：

```text
tests/fixtures/sample-annual-report.pdf
```

4. 查看报告 metadata、metrics、risks 和 source chunks。
5. 在聊天框输入：

```text
总结这份年报的核心经营表现，并列出主要风险
```

预期现象：

- 报告面板显示公司、年份、页数和文件名。
- Source chunks 显示 PDF 原文片段。
- Metrics / risks 区域可见；如果后端没有返回结构化项，会显示空状态。
- 聊天回答按阶段流式生成。
- 回答结束后可查看来源和校验状态。

## 检查命令

```bash
npm run lint
npm test
npm run build
```
