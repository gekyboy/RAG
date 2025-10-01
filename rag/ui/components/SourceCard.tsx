'use client'

import { useState } from 'react'
import { Source } from '@/lib/store'
import { ChevronDown, ChevronUp, FileText } from 'lucide-react'
import { truncate } from '@/lib/utils'

interface SourceCardProps {
  source: Source
  index: number
}

export default function SourceCard({ source, index }: SourceCardProps) {
  const [expanded, setExpanded] = useState(false)

  return (
    <div className="border border-border rounded-lg overflow-hidden bg-card hover:border-primary/50 transition-colors">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-4 py-3 flex items-center justify-between text-left hover:bg-accent transition-colors"
      >
        <div className="flex items-center gap-3 flex-1">
          <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0">
            <FileText className="w-4 h-4 text-primary" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-foreground">
                Source {index + 1}
              </span>
              <span className="text-xs text-muted-foreground">
                {source.id}
              </span>
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              Relevance: {(source.score * 100).toFixed(1)}%
            </p>
          </div>
        </div>
        {expanded ? (
          <ChevronUp className="w-4 h-4 text-muted-foreground flex-shrink-0" />
        ) : (
          <ChevronDown className="w-4 h-4 text-muted-foreground flex-shrink-0" />
        )}
      </button>

      {expanded && (
        <div className="px-4 py-3 border-t border-border bg-muted/30">
          <p className="text-sm text-foreground whitespace-pre-wrap break-words">
            {source.content}
          </p>
          {source.metadata && Object.keys(source.metadata).length > 0 && (
            <div className="mt-3 pt-3 border-t border-border">
              <p className="text-xs font-medium text-muted-foreground mb-2">
                Metadata
              </p>
              <div className="space-y-1">
                {Object.entries(source.metadata).map(([key, value]) => (
                  <div key={key} className="flex gap-2 text-xs">
                    <span className="text-muted-foreground">{key}:</span>
                    <span className="text-foreground">{String(value)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
