'use client'

import { useChatStore } from '@/lib/store'
import ThemeToggle from './ThemeToggle'
import { Trash2 } from 'lucide-react'

export default function Header() {
  const { clearMessages, messages } = useChatStore()

  return (
    <header className="border-b border-border bg-card">
      <div className="container mx-auto px-4 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
            <span className="text-primary-foreground font-bold text-lg">R</span>
          </div>
          <div>
            <h1 className="text-xl font-semibold text-foreground">
              RAG Assistant
            </h1>
            <p className="text-xs text-muted-foreground">
              AI-powered document Q&A
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {messages.length > 0 && (
            <button
              onClick={clearMessages}
              className="p-2 rounded-lg hover:bg-accent text-muted-foreground hover:text-foreground transition-colors"
              title="Clear chat"
            >
              <Trash2 className="w-5 h-5" />
            </button>
          )}
          <ThemeToggle />
        </div>
      </div>
    </header>
  )
}
