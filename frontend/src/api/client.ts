import { parseSseStream } from './sse'
import type {
  ChatRequestOptions,
  HealthResponse,
  ReportAnalysisResult,
  SseEvent,
} from './types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

async function readErrorDetail(response: Response): Promise<string | null> {
  try {
    const jsonResponse = typeof response.clone === 'function' ? response.clone() : response
    const payload = await jsonResponse.json()
    if (
      payload &&
      typeof payload === 'object' &&
      'detail' in payload &&
      typeof payload.detail === 'string'
    ) {
      return payload.detail.trim() || null
    }
  } catch {
    // Fall back to plain text below.
  }

  try {
    const text = await response.text()
    return text.trim() || null
  } catch {
    return null
  }
}

export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`)
  if (!response.ok) {
    throw new Error(`Health request failed: ${response.status}`)
  }

  return response.json()
}

export async function* streamChat(
  message: string,
  options: ChatRequestOptions = {},
  signal?: AbortSignal,
  reportId?: string,
): AsyncGenerator<SseEvent> {
  const response = await fetch(`${API_BASE_URL}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      message, ...(reportId ? { report_id: reportId } : {}),
      ...(options.reportId ? { report_id: options.reportId } : {}),
    }),
    signal,
  })

  if (!response.ok) {
    throw new Error(`Chat request failed: ${response.status}`)
  }

  if (!response.body) {
    throw new Error('Chat response body is empty')
  }

  yield* parseSseStream(response.body)
}

export async function analyzeReportPdf(file: File): Promise<ReportAnalysisResult> {
  const body = new FormData()
  body.append('file', file)

  const response = await fetch(`${API_BASE_URL}/reports/pdf/analyze`, {
    method: 'POST',
    body,
  })

  if (!response.ok) {
    const detail = await readErrorDetail(response)
    throw new Error(detail ?? `Report upload failed: ${response.status}`)
  }

  const payload = await response.json()
  return {
    ...payload,
    report_id: payload.report_id,
    chunks: payload.chunks ?? [],
    metrics: payload.metrics ?? [],
    risks: payload.risks ?? [],
  }
}

export const uploadReportPdf = analyzeReportPdf
