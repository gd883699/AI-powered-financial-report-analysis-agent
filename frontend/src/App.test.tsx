import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import App from './App'

vi.mock('./api/client', () => ({
  getHealth: vi.fn().mockResolvedValue({
    status: 'ok',
    chat_model_ready: true,
    embedding_model_ready: true,
    vector_store_ready: true,
    chat_model: 'deepseek-v4-flash',
  }),
  streamChat: vi.fn(),
}))

describe('App', () => {
  it('shows the welcome state and example questions', async () => {
    render(<App />)

    expect(await screen.findByText('Financial Report Analysis')).toBeVisible()
    expect(screen.getByRole('button', { name: /总结这份年报/ })).toBeVisible()
  })
})
