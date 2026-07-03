import { describe, expect, it } from 'vitest'

import { chatReducer, initialChatState } from './reducer'

describe('chatReducer', () => {
  it('appends streamed deltas and metadata to the active answer', () => {
    let state = chatReducer(initialChatState, {
      type: 'requestStarted',
      message: '解释 LangGraph',
    })
    state = chatReducer(state, { type: 'deltaReceived', text: '状态图' })
    state = chatReducer(state, { type: 'deltaReceived', text: '工作流' })
    state = chatReducer(state, {
      type: 'metadataReceived',
      metadata: {
        sources: [],
        tools_used: ['search_learning_notes'],
        model: 'deepseek-v4-flash',
      },
    })

    expect(state.messages.at(-1)?.content).toBe('状态图工作流')
    expect(state.messages.at(-1)?.metadata?.model).toBe('deepseek-v4-flash')
  })

  it('keeps the original question when a request fails', () => {
    let state = chatReducer(initialChatState, {
      type: 'requestStarted',
      message: '解释 RAG',
      reportId: 'report-2025',
    })
    state = chatReducer(state, {
      type: 'requestFailed',
      error: { code: 'MODEL_TIMEOUT', message: '模型响应超时，请重试。' },
    })

    expect(state.lastQuestion).toBe('解释 RAG')
    expect(state.lastReportId).toBe('report-2025')
    expect(state.messages.at(-1)?.status).toBe('error')
  })

  it('deduplicates repeated source references from the stream metadata', () => {
    const source = {
      path: 'README.md',
      title: 'README',
      chunk_id: 'README.md:0',
      excerpt: 'LangGraph 使用状态图。',
    }
    let state = chatReducer(initialChatState, {
      type: 'requestStarted',
      message: '解释 LangGraph',
    })
    state = chatReducer(state, {
      type: 'metadataReceived',
      metadata: {
        sources: [source, source],
        tools_used: ['search_learning_notes'],
        model: 'deepseek-v4-flash',
      },
    })

    expect(state.sources).toEqual([source])
    expect(state.messages.at(-1)?.metadata?.sources).toEqual([source])
  })
})
