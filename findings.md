# 发现与决策

## 需求
- 用户希望项目具备 AI 智能财报分析平台 MVP 能力：PDF 上传解析、财务指标抽取、风险识别、向量索引、report_id 隔离检索、财报问答、前端上传到问答闭环。
- 用户使用 Docker 运行后端，本地 Vite 运行前端。
- 用户真实测试文件为 `/Users/lijiachao/Downloads/c24e7a28-5254-4dfa-9447-62aaa3c24bb1.pdf`，内容为 Apple Inc. 2025 Form 10-K。
- 用户最后提出前端体验问题：多页 PDF 解析后左栏过长、解析等待感不足、模型生成等待感不足。

## 研究发现
- 项目后端为 FastAPI + LangGraph，核心目录为 `src/learning_agent/`。
- PDF 解析使用 `pypdf`，当前仅支持可提取文本 PDF，不支持扫描版 OCR。
- 财报分析 pipeline 会将 PDF chunks 写入向量库，再进行财务指标和风险抽取。
- 真实 Apple 2025 10-K PDF 可被 `load_and_chunk_pdf` 解析：80 页、436 chunks、年份 2025。
- 初次真实 PDF 分析失败不是 PDF 读取问题，而是风险抽取阶段无 grounded risks 导致 422。
- 修复风险为空后，真实 PDF 又暴露财务指标 schema 校验过严：LLM 输出里个别坏项会导致整批失败。
- 问答阶段“服务暂时不可用”的真实原因来自 Docker 日志中的 Milvus 错误：collection 已 released，需要 search 前 load。
- 前端原来会把上传/分析错误统一显示为“报告上传或解析失败”，隐藏后端真实 detail。
- 前端左栏已有独立滚动，但报告详情仍会让左栏内容很长；解析完成后默认收起更符合问答主流程。

## 技术决策
| 决策 | 理由 |
|------|------|
| `/reports/pdf/analyze` 允许 `risks=[]` | 风险抽取为空不应阻断指标和 chunks 返回 |
| 保持风险证据 chunk/page 强校验 | 防止无来源风险进入结果 |
| 风险 excerpt 匹配做归一化 | 适配 LLM 输出的大小写、空白和标点漂移 |
| 财务指标逐条 schema 校验 | 部分坏项过滤，有效指标保留；全坏仍报错 |
| 前端读取 JSON `detail` 或文本错误 | 让用户看到真实失败原因 |
| Milvus search 前调用 `load_collection` | 修复 Docker/Milvus Lite released collection 问题 |
| 报告面板默认收起 | 避免多页 PDF 分析结果占据过多垂直空间 |
| 解析/生成提示先放前端静态提示 | 不改后端协议，快速提升等待体验 |

## 遇到的问题
| 问题 | 解决方案 |
|------|---------|
| Docker 后端连接失败 | 启动 Docker Desktop 并重启 `docker compose up -d api` |
| 模型认证失败 | 检查 `.env` 变量名、Key 格式、容器是否重启加载、DeepSeek 平台 Key 与余额 |
| 真实 PDF 分析 422：risk extraction returned no grounded risks | pipeline 不再把空风险作为整体失败；risk_extractor 放宽 evidence 匹配 |
| 真实 PDF 分析 422：LLM response does not match FinancialMetric schema | extraction 逐条校验 schema，保留有效指标 |
| 问答时内部错误 | Milvus 搜索前 load collection |
| 前端构建失败：重复 `page_number` | 删除重复声明 |
| PDF 多页导致左栏过长 | ReportPanel 增加收起/展开摘要行 |

## 验证发现
- 后端全量测试在修复后通过：`144 passed, 1 warning`。
- 前端全量测试在体验优化后通过：`5 files / 18 tests passed`。
- 前端 lint 通过：`npm run lint`。
- 前端 build 通过：`npm run build`。
- 真实 Apple 2025 10-K `/reports/pdf/analyze` 已返回 `HTTP_STATUS:200`，并产出 chunks、metrics、risks。
- 带 `report_id` 调用 `/chat/stream` 问“总结这份年报的核心经营表现”已能返回 SSE 流式回答。

## 当前局限
- “核心经营表现”类问题的 RAG 命中质量仍可提升；当前向量检索可能命中风险、会计政策、债务描述，而不一定优先命中收入/利润/现金流表格页。
- 解析进度提示目前是前端静态提示，不是真实后端阶段进度。
- 真实 PDF 文件未纳入测试夹具，未来回归仍依赖本地 Downloads 文件或更小的脱敏 fixture。
- Milvus collection 名称仍为历史 `learning_notes_bge_v1`，领域命名存在遗留债。

## 资源
- 项目根目录：`/Users/lijiachao/Startup/AI/project/agent_learn`
- 真实测试 PDF：`/Users/lijiachao/Downloads/c24e7a28-5254-4dfa-9447-62aaa3c24bb1.pdf`
- 后端入口：`src/learning_agent/api/app.py`
- PDF 解析：`src/learning_agent/knowledge/pdf_loader.py`
- 财报 pipeline：`src/learning_agent/reports/finance/pipeline.py`
- 指标抽取：`src/learning_agent/reports/finance/extraction.py`
- 风险抽取：`src/learning_agent/reports/finance/risk_extractor.py`
- 向量检索：`src/learning_agent/knowledge/retriever.py`
- 前端报告面板：`frontend/src/components/ReportPanel.tsx`
- 前端消息列表：`frontend/src/components/MessageList.tsx`

## 视觉/浏览器发现
- 用户不需要可视化 mockup。
- 前端体验优化按文字方案实现：左栏默认收起、解析提示、生成提示。

---
*每执行2次查看/浏览器/搜索操作后更新此文件*
*防止视觉信息丢失*
