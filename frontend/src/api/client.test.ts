import { afterEach, describe, expect, it, vi } from 'vitest'

import { uploadReportPdf } from './client'

describe('uploadReportPdf', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('posts the selected PDF as multipart form data', async () => {
    const payload = {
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
    const result = await uploadReportPdf(file)

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/reports/pdf/parse',
      expect.objectContaining({
        method: 'POST',
        body: expect.any(FormData),
      }),
    )
    expect(result).toEqual({ ...payload, metrics: [], risks: [] })
  })
})
