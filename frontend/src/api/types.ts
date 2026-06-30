export type HealthResponse = {
  status: string
  chat_model_ready: boolean
  embedding_model_ready: boolean
  vector_store_ready: boolean
  chat_model: string
}

export type SourceReference = {
  path: string
  title: string | null
  chunk_id: string
  excerpt: string
}

export type StatusData = {
  stage: 'retrieving' | 'running_tools' | 'generating' | 'completed'
  message: string
}

export type MetadataData = {
  sources: SourceReference[]
  tools_used: string[]
  model: string
}

export type ErrorData = {
  code: string
  message: string
}

export type DeltaData = {
  text: string
}

export type SseEvent =
  | { event: 'status'; data: StatusData }
  | { event: 'delta'; data: DeltaData }
  | { event: 'metadata'; data: MetadataData }
  | { event: 'error'; data: ErrorData }
