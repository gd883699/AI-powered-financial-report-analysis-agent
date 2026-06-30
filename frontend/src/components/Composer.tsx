import { useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import { Send, Square } from 'lucide-react'

type ComposerProps = {
  disabled: boolean
  streaming: boolean
  onSend: (message: string) => void
  onStop: () => void
}

export function Composer({ disabled, streaming, onSend, onStop }: ComposerProps) {
  const [message, setMessage] = useState('')

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const normalized = message.trim()
    if (!normalized || disabled || streaming) {
      return
    }

    onSend(normalized)
    setMessage('')
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      submit(event)
    }
  }

  return (
    <form className="composer" onSubmit={submit}>
      <textarea
        aria-label="消息"
        disabled={disabled}
        onChange={(event) => setMessage(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="输入你的问题"
        rows={2}
        value={message}
      />
      {streaming ? (
        <button type="button" className="icon-button" onClick={onStop} title="停止">
          <Square aria-hidden="true" />
        </button>
      ) : (
        <button
          type="submit"
          className="icon-button"
          disabled={disabled || message.trim().length === 0}
          title="发送"
        >
          <Send aria-hidden="true" />
        </button>
      )}
    </form>
  )
}
