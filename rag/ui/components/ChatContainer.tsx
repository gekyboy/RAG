'use client'

import { useEffect, useRef } from 'react'
import { useChatStore } from '@/lib/store'
import ChatMessage from './ChatMessage'

export default function ChatContainer() {
  const { messages, isLoading } = useChatStore()
  const containerRef = useRef<HTMLDivElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // Scroll to bottom when new messages arrive
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])

  return (
    <div
      ref={containerRef}
      className="h-full overflow-y-auto custom-scrollbar bg-background"
    >
      <div className="container mx-auto max-w-4xl px-4 py-8">
        {messages.length === 0 && !isLoading && (
          <div className="flex flex-col items-center justify-center h-full text-center py-20">
            <div className="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center mb-4">
              <span className="text-primary font-bold text-2xl">R</span>
            </div>
            <h2 className="text-2xl font-semibold text-foreground mb-2">
              Welcome to RAG Assistant
            </h2>
            <p className="text-muted-foreground max-w-md">
              Ask questions about your documents and get AI-powered answers with
              source citations.
            </p>
            <div className="mt-8 space-y-2">
              <p className="text-sm text-muted-foreground">Try asking:</p>
              <div className="flex flex-col gap-2">
                <div className="px-4 py-2 rounded-lg bg-muted text-sm text-muted-foreground">
                  "What is the main topic of the corpus?"
                </div>
                <div className="px-4 py-2 rounded-lg bg-muted text-sm text-muted-foreground">
                  "Can you summarize the key findings?"
                </div>
              </div>
            </div>
          </div>
        )}

        <div className="space-y-6">
          {messages.map((message) => (
            <ChatMessage key={message.id} message={message} />
          ))}

          {isLoading && (
            <div className="flex items-start gap-3 message-fade-in">
              <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center flex-shrink-0">
                <span className="text-muted-foreground font-medium text-sm">
                  AI
                </span>
              </div>
              <div className="flex-1 bg-muted rounded-2xl px-4 py-3">
                <div className="flex gap-1">
                  <div className="w-2 h-2 bg-muted-foreground/50 rounded-full typing-dot"></div>
                  <div className="w-2 h-2 bg-muted-foreground/50 rounded-full typing-dot"></div>
                  <div className="w-2 h-2 bg-muted-foreground/50 rounded-full typing-dot"></div>
                </div>
              </div>
            </div>
          )}
        </div>

        <div ref={bottomRef} />
      </div>
    </div>
  )
}
