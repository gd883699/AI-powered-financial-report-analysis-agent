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
  stage: 'reading' | 'research' | 'generating' | 'verification' | 'completed'
  message: string
}

export type MetadataData = {
  sources: SourceReference[]
  tools_used: string[]
  stage_trace?: Array<'reading' | 'research' | 'verification'>
  verification_status?: 'supported' | 'unsupported' | 'not_required'
  unsupported_claims?: Array<{
    claim: string
    reason: string
  }>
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
