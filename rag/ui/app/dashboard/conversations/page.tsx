'use client'

import { useState, useEffect } from 'react'
import {
  Search,
  Download,
  Filter,
  ThumbsUp,
  ThumbsDown,
  Star,
  Clock,
  MessageSquare,
} from 'lucide-react'
import { useDashboardStore } from '@/lib/dashboard-store'
import {
  getConversations,
  getConversation,
  exportConversations,
  Conversation,
} from '@/lib/dashboard-api'
import { cn } from '@/lib/utils'

export default function ConversationsPage() {
  const {
    conversations,
    conversationsTotal,
    conversationsPage,
    conversationFilters,
    conversationsLoading,
    setConversations,
    setConversationsPage,
    setConversationsLoading,
    setConversationFilters,
    clearConversationFilters,
  } = useDashboardStore()

  const [selectedConversation, setSelectedConversation] = useState<Conversation | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [showFilters, setShowFilters] = useState(false)

  useEffect(() => {
    fetchConversations()
  }, [conversationsPage, conversationFilters])

  const fetchConversations = async () => {
    setConversationsLoading(true)
    try {
      const result = await getConversations(
        20,
        conversationsPage * 20,
        conversationFilters
      )
      setConversations(result.conversations, result.total)
    } catch (error) {
      console.error('Failed to fetch conversations:', error)
    } finally {
      setConversationsLoading(false)
    }
  }

  const handleExport = async () => {
    try {
      const blob = await exportConversations('csv')
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `conversations_${new Date().toISOString()}.csv`
      a.click()
      window.URL.revokeObjectURL(url)
    } catch (error) {
      console.error('Failed to export conversations:', error)
    }
  }

  const handleConversationClick = async (sessionId: string) => {
    try {
      const conv = await getConversation(sessionId)
      setSelectedConversation(conv)
    } catch (error) {
      console.error('Failed to fetch conversation:', error)
    }
  }

  const filteredConversations = conversations.filter((conv) =>
    searchQuery
      ? conv.messages?.some((msg) =>
          msg.content.toLowerCase().includes(searchQuery.toLowerCase())
        ) || false
      : true
  )

  const totalPages = Math.ceil(conversationsTotal / 20)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-foreground">Conversations</h1>
          <p className="text-muted-foreground mt-1">
            Browse and analyze chat history
          </p>
        </div>
        <button
          onClick={handleExport}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
        >
          <Download className="w-4 h-4" />
          Export CSV
        </button>
      </div>

      {/* Search and Filters */}
      <div className="rounded-lg border border-border bg-card p-4">
        <div className="flex items-center gap-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search conversations..."
              className="w-full pl-10 pr-4 py-2 rounded-lg border border-border bg-background text-foreground"
            />
          </div>
          <button
            onClick={() => setShowFilters(!showFilters)}
            className={cn(
              'flex items-center gap-2 px-4 py-2 rounded-lg border border-border transition-colors',
              showFilters ? 'bg-accent' : 'hover:bg-accent'
            )}
          >
            <Filter className="w-4 h-4" />
            Filters
          </button>
        </div>

        {/* Filter Panel */}
        {showFilters && (
          <div className="mt-4 pt-4 border-t border-border grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-sm font-medium mb-2">Start Date</label>
              <input
                type="date"
                value={conversationFilters.startDate || ''}
                onChange={(e) =>
                  setConversationFilters({ startDate: e.target.value })
                }
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">End Date</label>
              <input
                type="date"
                value={conversationFilters.endDate || ''}
                onChange={(e) =>
                  setConversationFilters({ endDate: e.target.value })
                }
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">Session ID</label>
              <input
                type="text"
                value={conversationFilters.sessionId || ''}
                onChange={(e) =>
                  setConversationFilters({ sessionId: e.target.value })
                }
                placeholder="Enter session ID..."
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              />
            </div>
            <div className="flex items-end gap-2">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={conversationFilters.hasRating || false}
                  onChange={(e) =>
                    setConversationFilters({ hasRating: e.target.checked })
                  }
                  className="rounded border-border"
                />
                <span className="text-sm">Has Rating</span>
              </label>
              <button
                onClick={clearConversationFilters}
                className="px-4 py-2 text-sm rounded-lg border border-border hover:bg-accent transition-colors"
              >
                Clear
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Conversations List */}
        <div className="lg:col-span-1 space-y-3">
          <h3 className="text-lg font-semibold">
            All Conversations ({conversationsTotal})
          </h3>
          <div className="space-y-2 max-h-[600px] overflow-y-auto custom-scrollbar">
            {conversationsLoading ? (
              <div className="flex items-center justify-center py-12">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" />
              </div>
            ) : filteredConversations.length > 0 ? (
              filteredConversations.map((conv) => {
                // Safety check: ensure messages array exists
                if (!conv.messages || !Array.isArray(conv.messages)) {
                  return null
                }

                const messages = conv.messages
                const hasRating = messages.some(
                  (msg) => msg.feedback?.rating || msg.feedback?.thumbs
                )
                const avgRating = messages.length > 0
                  ? messages
                      .map((msg) => msg.feedback?.rating || 0)
                      .reduce((a, b) => a + b, 0) / messages.length
                  : 0

                return (
                  <div
                    key={conv.session_id}
                    onClick={() => handleConversationClick(conv.session_id)}
                    className={cn(
                      'p-4 rounded-lg border border-border cursor-pointer transition-all hover:shadow-md',
                      selectedConversation?.session_id === conv.session_id
                        ? 'bg-accent'
                        : 'bg-card'
                    )}
                  >
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <MessageSquare className="w-4 h-4 text-muted-foreground" />
                        <span className="text-sm font-medium">
                          {conv.session_id.substring(0, 8)}...
                        </span>
                      </div>
                      {hasRating && (
                        <div className="flex items-center gap-1 text-yellow-500">
                          <Star className="w-4 h-4 fill-current" />
                          <span className="text-xs">{avgRating.toFixed(1)}</span>
                        </div>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground line-clamp-2">
                      {conv.messages?.[0]?.content || 'No messages'}
                    </p>
                    <div className="flex items-center gap-2 mt-2 text-xs text-muted-foreground">
                      <Clock className="w-3 h-3" />
                      {new Date(conv.created_at).toLocaleDateString()}
                    </div>
                  </div>
                )
              }).filter(Boolean)
            ) : (
              <div className="text-center py-12 text-muted-foreground">
                No conversations found
              </div>
            )}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between pt-4">
              <button
                onClick={() => setConversationsPage(Math.max(0, conversationsPage - 1))}
                disabled={conversationsPage === 0}
                className="px-4 py-2 text-sm rounded-lg border border-border hover:bg-accent transition-colors disabled:opacity-50"
              >
                Previous
              </button>
              <span className="text-sm text-muted-foreground">
                Page {conversationsPage + 1} of {totalPages}
              </span>
              <button
                onClick={() =>
                  setConversationsPage(Math.min(totalPages - 1, conversationsPage + 1))
                }
                disabled={conversationsPage >= totalPages - 1}
                className="px-4 py-2 text-sm rounded-lg border border-border hover:bg-accent transition-colors disabled:opacity-50"
              >
                Next
              </button>
            </div>
          )}
        </div>

        {/* Conversation Detail */}
        <div className="lg:col-span-2">
          {selectedConversation ? (
            <div className="rounded-lg border border-border bg-card p-6">
              <div className="mb-6">
                <h3 className="text-lg font-semibold">Conversation Details</h3>
                <p className="text-sm text-muted-foreground mt-1">
                  Session ID: {selectedConversation.session_id}
                </p>
                <p className="text-xs text-muted-foreground">
                  Created: {new Date(selectedConversation.created_at).toLocaleString()}
                </p>
              </div>

              <div className="space-y-4 max-h-[500px] overflow-y-auto custom-scrollbar">
                {selectedConversation.messages?.map((msg) => (
                  <div
                    key={msg.id}
                    className={cn(
                      'p-4 rounded-lg',
                      msg.role === 'user'
                        ? 'bg-primary/10 ml-8'
                        : 'bg-muted mr-8'
                    )}
                  >
                    <div className="flex items-start justify-between mb-2">
                      <span className="text-xs font-medium uppercase text-muted-foreground">
                        {msg.role}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {new Date(msg.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>

                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-border">
                        <p className="text-xs font-medium text-muted-foreground mb-2">
                          Sources ({msg.sources.length})
                        </p>
                        <div className="space-y-2">
                          {msg.sources.slice(0, 3).map((source) => (
                            <div
                              key={source.id}
                              className="text-xs p-2 rounded bg-background/50"
                            >
                              <p className="line-clamp-2">{source.content}</p>
                              <p className="text-muted-foreground mt-1">
                                Score: {source.score.toFixed(3)}
                              </p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {msg.feedback && (
                      <div className="mt-3 pt-3 border-t border-border flex items-center gap-4">
                        {msg.feedback.thumbs && (
                          <div className="flex items-center gap-1">
                            {msg.feedback.thumbs === 'up' ? (
                              <ThumbsUp className="w-4 h-4 text-green-500" />
                            ) : (
                              <ThumbsDown className="w-4 h-4 text-red-500" />
                            )}
                          </div>
                        )}
                        {msg.feedback.rating && (
                          <div className="flex items-center gap-1">
                            <Star className="w-4 h-4 text-yellow-500 fill-current" />
                            <span className="text-xs">{msg.feedback.rating}/5</span>
                          </div>
                        )}
                        {msg.feedback.comment && (
                          <p className="text-xs text-muted-foreground italic">
                            "{msg.feedback.comment}"
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="rounded-lg border border-border bg-card p-12 text-center">
              <MessageSquare className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
              <p className="text-muted-foreground">
                Select a conversation to view details
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
