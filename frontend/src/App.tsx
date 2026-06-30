import { useEffect, useState } from 'react'

import { getHealth } from './api/client'
import type { HealthResponse } from './api/types'
import { useChat } from './chat/useChat'
import { Composer } from './components/Composer'
import { Header } from './components/Header'
import { MessageList } from './components/MessageList'
import { SourcePanel } from './components/SourcePanel'
import { Welcome } from './components/Welcome'

function App() {
  const { state, send, stop, retry, selectSource } = useChat()
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [sourceOpen, setSourceOpen] = useState(false)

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

  return (
    <div className="app-shell">
      <Header connected={connected} model={model} />
      <main className="workspace">
        <section className="chat-column">
          {state.messages.length === 0 ? (
            <Welcome onExample={(question) => void send(question)} />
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
            onSend={(message) => void send(message)}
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
