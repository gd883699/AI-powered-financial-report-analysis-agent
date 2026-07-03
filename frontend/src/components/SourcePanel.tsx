import { useState } from 'react'
import { ChevronDown, X } from 'lucide-react'

import type { SourceReference } from '../api/types'

type SourcePanelProps = {
  sources: SourceReference[]
  selectedSource: number | null
  onSelect: (index: number) => void
  open: boolean
  onClose: () => void
}

function sourcePageNumber(source: SourceReference) {
  if (source.page_number) {
    return source.page_number
  }
  const match = source.chunk_id.match(/page-(\d+)/)
  return match ? Number(match[1]) : null
}

export function SourcePanel({
  sources,
  selectedSource,
  onSelect,
  open,
  onClose,
}: SourcePanelProps) {
  const [expandedSource, setExpandedSource] = useState<number | null>(null)
  const activeSource = selectedSource ?? expandedSource

  return (
    <aside className="source-panel" data-open={open}>
      <div className="source-panel-header">
        <h2>来源</h2>
        <button type="button" className="icon-button ghost" onClick={onClose} title="关闭来源">
          <X aria-hidden="true" />
        </button>
      </div>

      {sources.length === 0 ? (
        <p className="empty-sources">暂无来源</p>
      ) : (
        <div className="source-list">
          {sources.map((source, index) => {
            const expanded = activeSource === index
            const label = source.title || source.path
            const pageNumber = sourcePageNumber(source)

            return (
              <section
                className="source-item"
                data-selected={expanded}
                key={`${source.path}-${source.chunk_id}`}
              >
                <button
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => {
                    setExpandedSource(index)
                    onSelect(index)
                  }}
                >
                  <span>{label}</span>
                  <ChevronDown aria-hidden="true" />
                </button>
                <p className="source-path">{source.path}</p>
                {pageNumber ? <p className="source-chunk">第 {pageNumber} 页</p> : null}
                <p className="source-chunk">{source.chunk_id}</p>
                {expanded ? <p className="source-excerpt">{source.excerpt}</p> : null}
              </section>
            )
          })}
        </div>
      )}
    </aside>
  )
}
