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
    expect(screen.getByText('2025 · 2 页 · 1 指标 · 1 风险')).toBeVisible()
    expect(screen.queryByRole('cell', { name: '营业收入' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Example Technology Co Ltd/ }))

    expect(screen.getByRole('columnheader', { name: '指标' })).toBeVisible()
    expect(screen.getByRole('cell', { name: '营业收入' })).toBeVisible()
    expect(screen.getByText('现金流风险')).toBeVisible()
    expect(screen.getByText('chunk-revenue')).toBeVisible()
  })

  it('shows report processing hints while analysis is running', async () => {
    vi.mocked(analyzeReportPdf).mockImplementationOnce(() => new Promise(() => {}))
    const user = userEvent.setup()
    render(<App />)

    await user.upload(
      await screen.findByLabelText('上传年报 PDF'),
      new File(['fake pdf'], 'example-2025.pdf', { type: 'application/pdf' }),
    )

    expect(await screen.findByText('正在读取 PDF 文本与页码')).toBeVisible()
    expect(screen.getByText('正在提取财务指标')).toBeVisible()
    expect(screen.getByText('正在识别风险与证据')).toBeVisible()
    expect(screen.getByText('正在写入向量索引')).toBeVisible()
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

  it('shows generation hints while the assistant is streaming', async () => {
    let finishStream: () => void = () => {}
    vi.mocked(streamChat).mockImplementationOnce(async function* () {
      yield {
        event: 'status',
        data: {
          stage: 'research',
          message: '正在检索资料并执行研究工具',
        },
      }
      await new Promise<void>((resolve) => {
        finishStream = resolve
      })
    })
    const user = userEvent.setup()
    render(<App />)

    await user.upload(
      await screen.findByLabelText('上传年报 PDF'),
      new File(['fake pdf'], 'example-2025.pdf', { type: 'application/pdf' }),
    )
    await user.click(await screen.findByRole('button', { name: /总结这份年报/ }))

    expect(await screen.findByText('检索年报上下文')).toBeVisible()
    expect(screen.getByText('组织财务分析要点')).toBeVisible()
    expect(screen.getByText('校验证据与页码')).toBeVisible()

    finishStream()
  })

  it('shows backend detail when PDF analysis fails', async () => {
    vi.mocked(analyzeReportPdf).mockRejectedValueOnce(
      new Error('risk extraction returned no grounded risks'),
    )
    const user = userEvent.setup()
    render(<App />)

    await user.upload(
      await screen.findByLabelText('上传年报 PDF'),
      new File(['fake pdf'], 'example-2025.pdf', { type: 'application/pdf' }),
    )

    expect(
      await screen.findByText(
        '报告分析失败：risk extraction returned no grounded risks',
      ),
    ).toBeVisible()
  })

  it('falls back to a friendly upload error when PDF analysis has no readable message', async () => {
    vi.mocked(analyzeReportPdf).mockRejectedValueOnce(new Error(''))
    const user = userEvent.setup()
    render(<App />)

    await user.upload(
      await screen.findByLabelText('上传年报 PDF'),
      new File(['fake pdf'], 'example-2025.pdf', { type: 'application/pdf' }),
    )

    expect(
      await screen.findByText('报告上传或解析失败，请检查 PDF 文件。'),
    ).toBeVisible()
  })
})
