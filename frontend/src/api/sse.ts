import type { SseEvent } from './types'

type ParsedFrame = {
  event: string
  data: string[]
}

export async function* parseSseStream(
  stream: ReadableStream<Uint8Array>,
): AsyncGenerator<SseEvent> {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) {
        break
      }

      buffer += decoder.decode(value, { stream: true })
      const parts = buffer.split(/\r?\n\r?\n/)
      buffer = parts.pop() ?? ''

      for (const part of parts) {
        const event = parseFrame(part)
        if (event) {
          yield event
        }
      }
    }

    buffer += decoder.decode()
    const finalEvent = parseFrame(buffer)
    if (finalEvent) {
      yield finalEvent
    }
  } finally {
    reader.releaseLock()
  }
}

function parseFrame(frame: string): SseEvent | null {
  const parsed = readFrame(frame)
  if (!parsed || parsed.data.length === 0) {
    return null
  }

  return {
    event: parsed.event,
    data: JSON.parse(parsed.data.join('\n')),
  } as SseEvent
}

function readFrame(frame: string): ParsedFrame | null {
  let event = 'message'
  const data: string[] = []

  for (const line of frame.split(/\r?\n/)) {
    if (line === '' || line.startsWith(':')) {
      continue
    }

    const separator = line.indexOf(':')
    const field = separator === -1 ? line : line.slice(0, separator)
    const rawValue = separator === -1 ? '' : line.slice(separator + 1)
    const value = rawValue.startsWith(' ') ? rawValue.slice(1) : rawValue

    if (field === 'event') {
      event = value
    }

    if (field === 'data') {
      data.push(value)
    }
  }

  if (data.length === 0) {
    return null
  }

  return { event, data }
}
