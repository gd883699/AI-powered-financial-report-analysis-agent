import { useEffect, useState } from 'react'
import { ChevronDown, ChevronRight, FileUp } from 'lucide-react'

import type { ReportAnalysisResult, ReportChunk } from '../api/types'

type ReportPanelProps = {
  report: ReportAnalysisResult | null
  status: 'idle' | 'uploading' | 'analyzing' | 'ready' | 'error'
  error: string | null
  onUpload: (file: File) => void
}

const riskLevelLabel = {
  low: '低',
  medium: '中',
  high: '高',
}

function formatMetricValue(value: string | number, unit: string | null, currency: string | null) {
  return [value, unit, currency].filter(Boolean).join(' ')
}

function chunkLabel(chunk: ReportChunk) {
  return `第 ${chunk.page_number} 页 · ${chunk.chunk_id}`
}

const processingHints = {
  uploading: ['正在接收 PDF 文件', '准备读取页面文本'],
  analyzing: ['正在读取 PDF 文本与页码', '正在提取财务指标', '正在识别风险与证据', '正在写入向量索引'],
}

export function ReportPanel({ report, status, error, onUpload }: ReportPanelProps) {
  const [selectedChunkId, setSelectedChunkId] = useState<string | null>(null)
  const [expanded, setExpanded] = useState(true)
  const busy = status === 'uploading' || status === 'analyzing'
  const activeChunk =
    report?.chunks.find((chunk) => chunk.chunk_id === selectedChunkId) ??
    report?.chunks[0] ??
    null
  const showProcessingHints = status === 'uploading' || status === 'analyzing'

  useEffect(() => {
    if (status === 'ready') {
      setExpanded(false)
    }
    if (status === 'uploading' || status === 'analyzing' || status === 'error') {
      setExpanded(true)
    }
  }, [status])

  return (
    <aside className="report-panel">
      <div className="report-upload">
        <label className="upload-button">
          <FileUp aria-hidden="true" />
          <span>{busy ? '处理中' : '上传 PDF'}</span>
          <input
            aria-label="上传年报 PDF"
            accept="application/pdf"
            disabled={busy}
            type="file"
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) {
                onUpload(file)
              }
              event.target.value = ''
            }}
          />
        </label>
        <p className="report-upload-status">
          {status === 'idle' ? '等待上传年报 PDF' : null}
          {status === 'uploading' ? '正在上传文件' : null}
          {status === 'analyzing' ? '正在解析报告结构' : null}
          {status === 'ready' ? '报告解析完成' : null}
          {status === 'error' ? error : null}
        </p>
        {showProcessingHints ? (
          <ol className="report-processing-hints" aria-label="报告处理进度提示">
            {processingHints[status].map((hint, index) => (
              <li key={hint} data-active={index === 0}>
                {hint}
              </li>
            ))}
          </ol>
        ) : null}
      </div>

      {report ? (
        <div className="report-result">
          <button
            type="button"
            className="report-toggle"
            aria-expanded={expanded}
            onClick={() => setExpanded((current) => !current)}
          >
            {expanded ? <ChevronDown aria-hidden="true" /> : <ChevronRight aria-hidden="true" />}
            <span className="report-toggle-title">
              {report.metadata.company_name || report.metadata.title}
            </span>
            <span className="report-toggle-meta">
              {report.metadata.year ?? '未知年份'} · {report.metadata.page_count} 页 ·{' '}
              {report.metrics.length} 指标 · {report.risks.length} 风险
            </span>
          </button>

          {expanded ? (
            <div className="report-sections">
              <section className="report-summary">
                <h2>{report.metadata.company_name || report.metadata.title}</h2>
                <dl>
                  <div>
                    <dt>年份</dt>
                    <dd>{report.metadata.year ?? '未知'}</dd>
                  </div>
                  <div>
                    <dt>页数</dt>
                    <dd>{report.metadata.page_count}</dd>
                  </div>
                  <div>
                    <dt>文件</dt>
                    <dd>{report.metadata.source_path}</dd>
                  </div>
                </dl>
              </section>

              <section>
                <h2>指标</h2>
                {report.metrics.length > 0 ? (
                  <div className="metrics-table-wrap">
                    <table className="metrics-table">
                      <thead>
                        <tr>
                          <th>指标</th>
                          <th>数值</th>
                          <th>来源</th>
                        </tr>
                      </thead>
                      <tbody>
                        {report.metrics.map((metric) => (
                          <tr key={metric.metric_id}>
                            <td>{metric.name}</td>
                            <td>{formatMetricValue(metric.value, metric.unit, metric.currency)}</td>
                            <td>第 {metric.citation.page_number} 页</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="empty-report-section">暂无结构化指标</p>
                )}
              </section>

              <section>
                <h2>风险</h2>
                {report.risks.length > 0 ? (
                  <div className="risk-list">
                    {report.risks.map((risk) => (
                      <article className="risk-item" key={risk.risk_id}>
                        <div>
                          <strong>{risk.category}</strong>
                          <span data-level={risk.level}>{riskLevelLabel[risk.level]}</span>
                        </div>
                        <p>{risk.description}</p>
                        <small>第 {risk.citation.page_number} 页 · {risk.citation.excerpt}</small>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="empty-report-section">暂无结构化风险</p>
                )}
              </section>

              <section>
                <h2>Source chunks</h2>
                <div className="chunk-viewer">
                  <div className="chunk-list">
                    {report.chunks.slice(0, 8).map((chunk) => (
                      <button
                        type="button"
                        data-selected={activeChunk?.chunk_id === chunk.chunk_id}
                        key={chunk.chunk_id}
                        onClick={() => setSelectedChunkId(chunk.chunk_id)}
                      >
                        {chunkLabel(chunk)}
                      </button>
                    ))}
                  </div>
                  {activeChunk ? (
                    <article className="chunk-preview">
                      <strong>{activeChunk.chunk_id}</strong>
                      <p>{activeChunk.text}</p>
                    </article>
                  ) : (
                    <p className="empty-report-section">暂无可查看文本块</p>
                  )}
                </div>
              </section>
            </div>
          ) : null}
        </div>
      ) : null}
    </aside>
  )
}
