# 任务计划：AI 智能财报分析平台 MVP 收尾与稳定化

## 目标
将项目从“功能可演示”推进到“真实 PDF 可上传、可解析、可问答、前端体验可用”的稳定 MVP，并记录关键风险、修复与验证结果，便于后续恢复上下文和继续迭代。

## 当前阶段
阶段 6：交付记录与后续维护

## 各阶段

### 阶段 1：项目整体审查
- [x] 阅读 `AGENTS.md`、`README.md`、项目结构、配置、启动脚本和主要源码目录
- [x] 梳理 FastAPI、LangGraph、RAG、PDF pipeline、前端上传问答闭环
- [x] 输出 Critical/High/Medium/Low/Nice to Have 项目审查
- **状态：** complete

### 阶段 2：Docker 启动与模型配置排障
- [x] 定位 Docker daemon 未启动导致 `docker compose up` 失败
- [x] 检查 `.env` 中 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`CHAT_MODEL`
- [x] 指导重启 Docker 容器并验证 `/health`
- **状态：** complete

### 阶段 3：真实 PDF 上传分析稳定化
- [x] 用真实 Apple 2025 10-K PDF 复现 `/reports/pdf/analyze` 失败
- [x] 确认 PDF 可解析：80 页、436 个 chunks，不是扫描版
- [x] 修复风险为空导致整体 422 的问题
- [x] 放宽风险证据匹配，兼容大小写、空白和标点差异
- [x] 修复财务指标抽取的部分 schema 坏项拖垮整批问题
- [x] 前端展示后端真实 `detail`，避免通用误导错误
- **状态：** complete

### 阶段 4：财报问答链路稳定化
- [x] 复现“总结这份年报的核心经营表现”返回“服务暂时不可用”
- [x] 从 Docker 日志定位 Milvus collection released：`call load() before search/get/query`
- [x] 在 Milvus 搜索前自动 `load_collection`
- [x] 新增 retriever 回归测试
- **状态：** complete

### 阶段 5：前端可用性优化
- [x] 报告解析完成后左侧报告面板默认收起为一行摘要
- [x] 支持点击摘要行展开/收起报告详情
- [x] 解析过程中展示等待提示
- [x] 模型生成过程中展示等待提示
- [x] 补充前端交互测试
- **状态：** complete

### 阶段 6：交付记录与后续维护
- [x] 创建 `task_plan.md`
- [x] 创建 `findings.md`
- [x] 创建 `progress.md`
- [x] 完成当前开发过程记录
- [ ] 用户确认是否需要继续细化为 release notes 或开发日报
- **状态：** complete

## 关键问题
1. 是否需要把真实 Apple 10-K PDF 纳入仓库测试夹具？当前文件在 `/Users/lijiachao/Downloads/`，未纳入版本控制。
2. 是否需要单独建设“分析结果持久化”能力，避免每次刷新或重启后丢失 report state？
3. 是否要把财报问答检索从普通向量相似度升级为章节感知/指标感知检索，以改善“核心经营表现”类问题命中财务报表章节的概率？

## 已做决策
| 决策 | 理由 |
|------|------|
| 风险为空时 `/reports/pdf/analyze` 返回 200 且 `risks: []` | 真实 PDF 中风险抽取可能为空，不能让整份报告分析失败 |
| 风险 evidence 仍要求 chunk/page 有效，但放宽 excerpt 字符串匹配 | 保留可追溯性，同时适配模型输出的大小写、空白和标点差异 |
| 财务指标 schema 校验改为逐条保留有效项 | 真实 LLM 输出可能混入个别坏项，整批失败会降低可用性 |
| 前端展示后端 `detail` | 用户排障需要真实错误，通用“PDF 解析失败”会误导 |
| Milvus 搜索前显式 `load_collection` | Docker/Milvus Lite 可能将 collection 置为 released，检索前 load 是根因修复 |
| 报告面板解析完成后默认收起 | 多页 PDF 会拉长左栏，影响用户继续提问 |

## 遇到的错误
| 错误 | 尝试次数 | 解决方案 |
|------|---------|---------|
| Docker daemon 未启动，无法连接 `/Users/lijiachao/.docker/run/docker.sock` | 1 | 启动 Docker Desktop 后重试 |
| `.env` 注释行被 zsh 当命令执行 | 1 | 提醒不要复制 `#` 注释行，或手动编辑 `.env` |
| `/reports/pdf/analyze` 对真实 PDF 返回 `risk extraction returned no grounded risks` | 1 | 风险为空不再整体失败；风险证据匹配放宽 |
| `/reports/pdf/analyze` 后续返回 `LLM response does not match FinancialMetric schema` | 1 | 指标抽取逐条 schema 校验，保留有效项 |
| `/chat/stream` 返回“服务暂时不可用” | 1 | Milvus 搜索前调用 `load_collection` |
| 前端 build 曾因 `SourceReference.page_number` 重复声明失败 | 1 | 删除重复字段，保留 `page_number?: number | null` |

## 当前未提交改动范围
- 后端：`src/learning_agent/knowledge/retriever.py`、`src/learning_agent/reports/finance/{extraction.py,pipeline.py,risk_extractor.py}`
- 后端测试：`tests/test_api_app.py`、`tests/test_financial_metric_extraction.py`、`tests/test_retriever.py`、`tests/test_risk_extractor.py`
- 前端：`frontend/src/App.tsx`、`frontend/src/api/{client.ts,types.ts}`、`frontend/src/components/{MessageList.tsx,ReportPanel.tsx}`、`frontend/src/index.css`
- 前端测试：`frontend/src/App.test.tsx`、`frontend/src/api/client.test.ts`

## 后续建议任务
| 优先级 | 分支名 | 目标 |
|--------|--------|------|
| High | `fix/report-query-retrieval-quality` | 改善“总结核心经营表现”类问题命中财务报表和 MD&A 章节的能力 |
| High | `feat/report-result-persistence` | 持久化分析结果，刷新后可恢复 report_id、metrics、risks |
| Medium | `feat/pdf-ocr-support` | 支持扫描版 PDF OCR 或给出更清晰替代流程 |
| Medium | `refactor/report-domain-naming` | 清理历史 `learning_notes` 命名和 Milvus collection 名称 |
| Medium | `feat/analysis-job-progress` | 后端提供真实阶段进度事件，替代纯前端静态等待提示 |

## 备注
- 本计划记录的是当前迭代事实，不包含外部网页内容。
- 做重大决策前重新读取 `task_plan.md`、`findings.md`、`progress.md`。
- 若继续开发，请阶段完成后同步更新这三份文件。
