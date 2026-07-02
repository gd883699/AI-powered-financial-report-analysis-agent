import { useState } from 'react'
import { FileUp } from 'lucide-react'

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

export function ReportPanel({ report, status, error, onUpload }: ReportPanelProps) {
  const [selectedChunkId, setSelectedChunkId] = useState<string | null>(null)
  const busy = status === 'uploading' || status === 'analyzing'
  const activeChunk =
    report?.chunks.find((chunk) => chunk.chunk_id === selectedChunkId) ??
    report?.chunks[0] ??
    null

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
      </div>

      {report ? (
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
    </aside>
  )
}
