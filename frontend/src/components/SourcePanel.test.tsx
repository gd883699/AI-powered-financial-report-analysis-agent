import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { SourcePanel } from './SourcePanel'

const source = {
  path: 'knowledge_base/agent.md',
  title: 'agent',
  chunk_id: 'agent.md:0',
  excerpt: 'LangGraph 使用状态图编排 Agent。',
  page_number: 3,
}

describe('SourcePanel', () => {
  it('expands a source excerpt and selects it', async () => {
    const onSelect = vi.fn()
    render(
      <SourcePanel
        sources={[source]}
        selectedSource={null}
        onSelect={onSelect}
        open
        onClose={() => undefined}
      />,
    )

    await userEvent.click(screen.getByRole('button', { name: /agent/ }))

    expect(onSelect).toHaveBeenCalledWith(0)
    expect(screen.getByText('第 3 页')).toBeVisible()
    expect(screen.getByText(source.chunk_id)).toBeVisible()
    expect(screen.getByText(source.excerpt)).toBeVisible()
  })

  it('falls back to page number encoded in a PDF chunk id', async () => {
    render(
      <SourcePanel
        sources={[
          {
            path: 'example.pdf',
            title: 'example',
            chunk_id: 'example.pdf:page-12:chunk-0',
            excerpt: '现金流风险。',
          },
        ]}
        selectedSource={null}
        onSelect={() => undefined}
        open
        onClose={() => undefined}
      />,
    )

    expect(screen.getByText('第 12 页')).toBeVisible()
  })
})
