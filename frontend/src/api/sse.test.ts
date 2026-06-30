import { describe, expect, it } from 'vitest'

import { parseSseStream } from './sse'

function streamOf(...parts: string[]) {
  const encoder = new TextEncoder()

  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const part of parts) {
        controller.enqueue(encoder.encode(part))
      }
      controller.close()
    },
  })
}

describe('parseSseStream', () => {
  it('parses events split across network chunks', async () => {
    const events = []

    for await (const event of parseSseStream(
      streamOf('event: del', 'ta\ndata: {"text":"你', '好"}\n\n'),
    )) {
      events.push(event)
    }

    expect(events).toEqual([{ event: 'delta', data: { text: '你好' } }])
  })
})
