import { afterEach, describe, expect, it, vi } from 'vitest'

import { analyzeReportPdf, streamChat, uploadReportPdf } from './client'

describe('analyzeReportPdf', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('posts the selected PDF to the analyze endpoint as multipart form data', async () => {
    const payload = {
      report_id: 'example-2025',
      metadata: {
        title: 'Example Annual Report',
        company_name: 'Example Co',
        year: 2025,
        source_path: 'example.pdf',
        page_count: 1,
      },
      chunks: [],
    }
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: vi.fn().mockResolvedValue(payload),
    })
    vi.stubGlobal('fetch', fetchMock)

    const file = new File(['pdf'], 'example.pdf', { type: 'application/pdf' })
    const result = await analyzeReportPdf(file)

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/reports/pdf/analyze',
      expect.objectContaining({
        method: 'POST',
        body: expect.any(FormData),
      }),
    )
    expect(result).toEqual({ ...payload, metrics: [], risks: [] })
  })

  it('keeps uploadReportPdf as a compatibility alias', async () => {
    const payload = {
      report_id: 'example-2025',
      metadata: {
        title: 'Example Annual Report',
        company_name: 'Example Co',
        year: 2025,
        source_path: 'example.pdf',
        page_count: 1,
      },
      chunks: [],
      metrics: [],
      risks: [],
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: vi.fn().mockResolvedValue(payload),
      }),
    )

    await expect(uploadReportPdf(new File(['pdf'], 'example.pdf'))).resolves.toEqual(payload)
  })
})

describe('streamChat', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('includes report_id when a report is active without changing SSE parsing', async () => {
    const encoder = new TextEncoder()
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      body: new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(encoder.encode('event: metadata\ndata: {"sources":[],"tools_used":[],"model":"m"}\n\n'))
          controller.close()
        },
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const events = []
    for await (const event of streamChat('总结风险', { reportId: 'example-2025' })) {
      events.push(event)
    }

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/chat/stream',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ message: '总结风险', report_id: 'example-2025' }),
      }),
    )
    expect(events).toEqual([
      { event: 'metadata', data: { sources: [], tools_used: [], model: 'm' } },
    ])
  })
})
