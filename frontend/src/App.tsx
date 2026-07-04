import { useEffect, useState } from 'react'

import { analyzeReportPdf, getHealth } from './api/client'
import type { HealthResponse, ReportAnalysisResult } from './api/types'
import { useChat } from './chat/useChat'
import { Composer } from './components/Composer'
import { Header } from './components/Header'
import { MessageList } from './components/MessageList'
import { ReportPanel } from './components/ReportPanel'
import { SourcePanel } from './components/SourcePanel'
import { Welcome } from './components/Welcome'

type ReportStatus = 'idle' | 'uploading' | 'analyzing' | 'ready' | 'error'

function App() {
  const { state, send, stop, retry, selectSource } = useChat()
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [sourceOpen, setSourceOpen] = useState(false)
  const [report, setReport] = useState<ReportAnalysisResult | null>(null)
  const [reportStatus, setReportStatus] = useState<ReportStatus>('idle')
  const [reportError, setReportError] = useState<string | null>(null)

  useEffect(() => {
    let active = true

    getHealth()
      .then((response) => {
        if (active) {
          setHealth(response)
        }
      })
      .catch(() => {
        if (active) {
          setHealth(null)
        }
      })

    return () => {
      active = false
    }
  }, [])

  const connected = Boolean(
    health?.chat_model_ready &&
      health.embedding_model_ready &&
      health.vector_store_ready,
  )
  const model = health?.chat_model ?? 'deepseek-v4-flash'
  const activeReportId = report?.report_id ?? null

  const sendWithActiveReport = (message: string) => {
    void send(message, { reportId: activeReportId })
  }

  const handleReportUpload = async (file: File) => {
    setReportStatus('uploading')
    setReportError(null)

    try {
      setReportStatus('analyzing')
      const result = await analyzeReportPdf(file)
      setReport(result)
      setReportStatus('ready')
    } catch (error) {
      setReportStatus('error')
      const message = error instanceof Error ? error.message.trim() : ''
      setReportError(
        message
          ? `报告分析失败：${message}`
          : '报告上传或解析失败，请检查 PDF 文件。',
      )
    }
  }

  return (
    <div className="app-shell">
      <Header connected={connected} model={model} />
      <main className="workspace">
        <ReportPanel
          report={report}
          status={reportStatus}
          error={reportError}
          onUpload={(file) => void handleReportUpload(file)}
        />

        <section className="chat-column">
          {state.messages.length === 0 ? (
            <Welcome onExample={sendWithActiveReport} />
          ) : (
            <MessageList
              messages={state.messages}
              status={state.status}
              onRetry={retry}
              onCitation={(index) => {
                selectSource(index)
                setSourceOpen(true)
              }}
            />
          )}

          {state.sources.length > 0 ? (
            <button
              type="button"
              className="mobile-sources-button"
              onClick={() => setSourceOpen(true)}
            >
              来源 {state.sources.length}
            </button>
          ) : null}

          <Composer
            disabled={!connected}
            streaming={state.isStreaming}
            onSend={sendWithActiveReport}
            onStop={stop}
          />
        </section>

        <SourcePanel
          sources={state.sources}
          selectedSource={state.selectedSource}
          onSelect={selectSource}
          open={sourceOpen || state.sources.length > 0}
          onClose={() => setSourceOpen(false)}
        />
      </main>
    </div>
  )
}

export default App
