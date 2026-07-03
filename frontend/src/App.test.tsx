import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { analyzeReportPdf, streamChat } from './api/client'
import App from './App'

vi.mock('./api/client', () => ({
  getHealth: vi.fn().mockResolvedValue({
    status: 'ok',
    chat_model_ready: true,
    embedding_model_ready: true,
    vector_store_ready: true,
    chat_model: 'deepseek-v4-flash',
  }),
  streamChat: vi.fn(async function* () {
    yield {
      event: 'metadata',
      data: {
        sources: [
          {
            path: 'example-2025.pdf',
            title: 'example-2025',
            chunk_id: 'chunk-risk',
            excerpt: '经营现金流净额同比下降。',
            page_number: 2,
          },
        ],
        tools_used: ['search_learning_notes'],
        model: 'deepseek-v4-flash',
      },
    }
  }),
  analyzeReportPdf: vi.fn().mockResolvedValue({
    report_id: 'example-2025',
    metadata: {
      title: 'Example Technology Co Ltd 2025 Annual Report',
      company_name: 'Example Technology Co Ltd',
      year: 2025,
      source_path: 'example-2025.pdf',
      page_count: 2,
    },
    metrics: [
      {
        metric_id: 'metric-revenue',
        report_id: 'example-2025',
        name: '营业收入',
        value: '1250.30',
        unit: '亿元',
        currency: 'CNY',
        citation: {
          report_id: 'example-2025',
          page_number: 1,
          chunk_id: 'chunk-revenue',
          excerpt: '营业收入为 1250.30 亿元。',
        },
      },
    ],
    risks: [
      {
        risk_id: 'risk-cashflow',
        report_id: 'example-2025',
        category: '现金流风险',
        level: 'medium',
        description: '经营现金流低于净利润，需要关注回款质量。',
        citation: {
          report_id: 'example-2025',
          page_number: 2,
          chunk_id: 'chunk-risk',
          excerpt: '经营现金流净额同比下降。',
        },
      },
    ],
    chunks: [
      {
        text: '营业收入为 1250.30 亿元。',
        source_path: 'example-2025.pdf',
        chunk_id: 'chunk-revenue',
        page_number: 1,
      },
    ],
  }),
}))

describe('App', () => {
  afterEach(() => {
    cleanup()
    vi.clearAllMocks()
  })

  it('shows the welcome state and example questions', async () => {
    render(<App />)

    expect(await screen.findByText('Financial Report Analysis')).toBeVisible()
    expect(screen.getByRole('button', { name: /总结这份年报/ })).toBeVisible()
  })

  it('uploads a PDF and renders report metrics risks and source chunks', async () => {
    const user = userEvent.setup()
    render(<App />)

    const file = new File(['fake pdf'], 'example-2025.pdf', {
      type: 'application/pdf',
    })

    await user.upload(await screen.findByLabelText('上传年报 PDF'), file)

    expect(analyzeReportPdf).toHaveBeenCalledWith(file)
    expect(await screen.findByText('Example Technology Co Ltd')).toBeVisible()
    expect(screen.getByRole('columnheader', { name: '指标' })).toBeVisible()
    expect(screen.getByRole('cell', { name: '营业收入' })).toBeVisible()
    expect(screen.getByText('现金流风险')).toBeVisible()
    expect(screen.getByText('chunk-revenue')).toBeVisible()
  })

  it('binds chat requests to the active analyzed report', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.upload(
      await screen.findByLabelText('上传年报 PDF'),
      new File(['fake pdf'], 'example-2025.pdf', { type: 'application/pdf' }),
    )
    await screen.findByText('Example Technology Co Ltd')

    await user.click(screen.getByRole('button', { name: /总结这份年报/ }))

    expect(streamChat).toHaveBeenCalledWith(
      expect.stringMatching(/总结这份年报/),
      { reportId: 'example-2025' },
      expect.any(AbortSignal),
    )
  })
})
