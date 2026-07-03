import type {
  ErrorData,
  MetadataData,
  SourceReference,
  StatusData,
} from '../api/types'

export type ChatMessage = {
  id: string
  role: 'user' | 'assistant'
  content: string
  status: 'complete' | 'streaming' | 'error' | 'stopped'
  metadata?: MetadataData
  error?: ErrorData
}

export type ChatState = {
  messages: ChatMessage[]
  isStreaming: boolean
  status: StatusData | null
  sources: SourceReference[]
  selectedSource: number | null
  lastQuestion: string
  lastReportId: string | null
}

export const initialChatState: ChatState = {
  messages: [],
  isStreaming: false,
  status: null,
  sources: [],
  selectedSource: null,
  lastQuestion: '',
  lastReportId: null,
}

export type ChatAction =
  | { type: 'requestStarted'; message: string; reportId?: string | null }
  | { type: 'statusReceived'; status: StatusData }
  | { type: 'deltaReceived'; text: string }
  | { type: 'metadataReceived'; metadata: MetadataData }
  | { type: 'requestCompleted' }
  | { type: 'requestFailed'; error: ErrorData }
  | { type: 'requestStopped' }
  | { type: 'sourceSelected'; index: number | null }

function createMessageId() {
  return crypto.randomUUID()
}

function updateAssistant(
  messages: ChatMessage[],
  update: (message: ChatMessage) => ChatMessage,
): ChatMessage[] {
  const index = messages.findLastIndex((message) => message.role === 'assistant')
  if (index < 0) {
    return messages
  }

  return messages.map((message, messageIndex) =>
    messageIndex === index ? update(message) : message,
  )
}

function deduplicateSources(metadata: MetadataData): MetadataData {
  const seen = new Set<string>()
  const sources = metadata.sources.filter((source) => {
    const key = `${source.path}\n${source.chunk_id}\n${source.excerpt}`
    if (seen.has(key)) {
      return false
    }
    seen.add(key)
    return true
  })

  return { ...metadata, sources }
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  if (action.type === 'requestStarted') {
    return {
      ...state,
      messages: [
        ...state.messages,
        {
          id: createMessageId(),
          role: 'user',
          content: action.message,
          status: 'complete',
        },
        {
          id: createMessageId(),
          role: 'assistant',
          content: '',
          status: 'streaming',
        },
      ],
      isStreaming: true,
      status: null,
      sources: [],
      selectedSource: null,
      lastQuestion: action.message,
      lastReportId: action.reportId ?? null,
    }
  }

  if (action.type === 'statusReceived') {
    return { ...state, status: action.status }
  }

  if (action.type === 'deltaReceived') {
    return {
      ...state,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        content: message.content + action.text,
      })),
    }
  }

  if (action.type === 'metadataReceived') {
    const metadata = deduplicateSources(action.metadata)

    return {
      ...state,
      sources: metadata.sources,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        metadata,
      })),
    }
  }

  if (action.type === 'requestCompleted') {
    return {
      ...state,
      isStreaming: false,
      status: null,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        status: 'complete',
      })),
    }
  }

  if (action.type === 'requestFailed') {
    return {
      ...state,
      isStreaming: false,
      status: null,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        status: 'error',
        error: action.error,
      })),
    }
  }

  if (action.type === 'requestStopped') {
    return {
      ...state,
      isStreaming: false,
      status: null,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        status: 'stopped',
      })),
    }
  }

  return {
    ...state,
    selectedSource: action.index,
  }
}
