import { RefreshCw } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import type { StatusData } from '../api/types'
import type { ChatMessage } from '../chat/reducer'

type MessageListProps = {
  messages: ChatMessage[]
  status: StatusData | null
  onRetry: () => void
  onCitation: (index: number) => void
}

const generationHints = ['检索年报上下文', '组织财务分析要点', '校验证据与页码']

export function MessageList({
  messages,
  status,
  onRetry,
  onCitation,
}: MessageListProps) {
  return (
    <div className="message-list" aria-live="polite">
      {messages.map((message) => (
        <article
          className={`message message-${message.role}`}
          key={message.id}
          data-status={message.status}
        >
          <div className="message-body">
            {message.role === 'assistant' ? (
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {message.content || ' '}
              </ReactMarkdown>
            ) : (
              <p>{message.content}</p>
            )}
          </div>

          {message.metadata && message.metadata.sources.length > 0 ? (
            <div className="citation-row">
              {message.metadata.sources.map((source, index) => (
                <button
                  key={`${source.path}-${source.chunk_id}`}
                  type="button"
                  onClick={() => onCitation(index)}
                >
                  来源 {index + 1}
                </button>
              ))}
            </div>
          ) : null}

          {message.error ? (
            <div className="message-error">
              <span>{message.error.message}</span>
              <button type="button" onClick={onRetry}>
                <RefreshCw aria-hidden="true" />
                重试
              </button>
            </div>
          ) : null}

          {message.role === 'assistant' && message.status === 'streaming' ? (
            <div className="generation-hints" aria-label="模型生成进度提示">
              {generationHints.map((hint) => (
                <span key={hint}>{hint}</span>
              ))}
            </div>
          ) : null}
        </article>
      ))}

      {status ? <p className="stream-status">{status.message}</p> : null}
    </div>
  )
}
