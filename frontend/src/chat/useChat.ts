import { useCallback, useReducer, useRef } from 'react'

import { streamChat } from '../api/client'
import type { ChatRequestOptions } from '../api/types'
import { chatReducer, initialChatState } from './reducer'

export function useChat() {
  const [state, dispatch] = useReducer(chatReducer, initialChatState)
  const controllerRef = useRef<AbortController | null>(null)

  const send = useCallback(
    async (message: string, options: ChatRequestOptions = {}) => {
      const normalized = message.trim()
      if (!normalized || state.isStreaming) {
        return
      }

      const controller = new AbortController()
      controllerRef.current = controller
      dispatch({ type: 'requestStarted', message: normalized, reportId: options.reportId })

      try {
        for await (const event of streamChat(normalized, options, controller.signal)) {
          if (event.event === 'status') {
            dispatch({ type: 'statusReceived', status: event.data })
          } else if (event.event === 'delta') {
            dispatch({ type: 'deltaReceived', text: event.data.text })
          } else if (event.event === 'metadata') {
            dispatch({ type: 'metadataReceived', metadata: event.data })
          } else {
            dispatch({ type: 'requestFailed', error: event.data })
            return
          }
        }
        dispatch({ type: 'requestCompleted' })
      } catch {
        if (controller.signal.aborted) {
          dispatch({ type: 'requestStopped' })
        } else {
          dispatch({
            type: 'requestFailed',
            error: {
              code: 'NETWORK_ERROR',
              message: '无法连接后端，请检查服务是否启动。',
            },
          })
        }
      } finally {
        controllerRef.current = null
      }
    },
    [state.isStreaming],
  )

  const stop = useCallback(() => {
    controllerRef.current?.abort()
  }, [])

  const retry = useCallback(() => {
    if (state.lastQuestion) {
      void send(state.lastQuestion, { reportId: state.lastReportId })
    }
  }, [send, state.lastQuestion, state.lastReportId])

  const selectSource = useCallback((index: number | null) => {
    dispatch({ type: 'sourceSelected', index })
  }, [])

  return { state, send, stop, retry, selectSource }
}
