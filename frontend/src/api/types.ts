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
  report_id?: string
  page_number?: number
  page_number?: number | null
}

export type ReportMetadata = {
  title: string
  company_name: string | null
  year: number | null
  source_path: string
  page_count: number
}

export type ReportChunk = {
  text: string
  source_path: string
  chunk_id: string
  page_number: number
}

export type ReportCitation = {
  report_id: string
  page_number: number
  chunk_id: string | null
  excerpt: string
}

export type ReportMetric = {
  metric_id: string
  report_id: string
  name: string
  value: string | number
  unit: string | null
  currency: string | null
  citation: ReportCitation
}

export type ReportRisk = {
  risk_id: string
  report_id: string
  category: string
  level: 'low' | 'medium' | 'high'
  description: string
  citation: ReportCitation
}

export type ReportAnalysisResult = {
  report_id: string
  metadata: ReportMetadata
  chunks: ReportChunk[]
  metrics: ReportMetric[]
  risks: ReportRisk[]
}

export type ChatRequestOptions = {
  reportId?: string | null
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
