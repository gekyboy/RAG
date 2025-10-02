import axios from 'axios'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
})

// Types
export interface MetricValue {
  value: number
  timestamp: string
  metadata?: Record<string, any>
}

export interface TimeSeriesMetric {
  timestamps: string[]
  values: number[]
  label: string
}

export interface AnalyticsMetrics {
  query_volume: TimeSeriesMetric
  avg_latency: TimeSeriesMetric
  success_rate: TimeSeriesMetric
  ragas_scores: {
    faithfulness: TimeSeriesMetric
    relevance: TimeSeriesMetric
    context_precision: TimeSeriesMetric
  }
}

export interface TopQuery {
  query: string
  count: number
  avg_latency: number
  success_rate: number
}

export interface FailedQuery {
  query: string
  error: string
  timestamp: string
  session_id?: string
}

export interface SystemMetrics {
  cpu_percent: number
  memory_percent: number
  disk_percent: number
  gpu_percent?: number
  gpu_memory_percent?: number
  request_rate: number
  error_rate: number
  avg_response_time: number
}

export interface OllamaHealth {
  status: 'healthy' | 'unhealthy' | 'unknown'
  models: string[]
  version?: string
  error?: string
}

export interface SystemAlert {
  id: string
  severity: 'critical' | 'warning' | 'info'
  message: string
  timestamp: string
  resolved: boolean
}

export interface EmbeddingPoint {
  id: string
  coords: number[]
  text: string
  metadata?: Record<string, any>
  cluster?: number
}

export interface VisualizationData {
  documents: EmbeddingPoint[]
  query_point?: EmbeddingPoint
  clusters: number
  method: 'tsne' | 'umap' | 'pca'
}

export interface Conversation {
  session_id: string
  messages: ConversationMessage[]
  created_at: string
  updated_at: string
  metadata?: Record<string, any>
}

export interface ConversationMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  sources?: Array<{
    id: string
    content: string
    score: number
  }>
  feedback?: {
    rating?: number
    thumbs?: 'up' | 'down'
    comment?: string
  }
}

// API Functions

// Analytics
export async function getAnalyticsMetrics(
  timeRange: '1h' | '6h' | '24h' | '7d' | '30d' = '24h'
): Promise<AnalyticsMetrics> {
  const response = await api.get('/api/dashboard/analytics', {
    params: { time_range: timeRange },
  })
  return response.data
}

export async function getTopQueries(limit: number = 10): Promise<TopQuery[]> {
  const response = await api.get('/api/analytics/top-queries', {
    params: { limit },
  })
  return response.data.queries || []
}

export async function getFailedQueries(limit: number = 20): Promise<FailedQuery[]> {
  const response = await api.get('/api/analytics/failed-queries', {
    params: { limit },
  })
  return response.data.queries || []
}

// System Health
export async function getSystemMetrics(): Promise<SystemMetrics> {
  const response = await api.get('/api/dashboard/metrics')
  return response.data
}

export async function getOllamaHealth(): Promise<OllamaHealth> {
  const response = await api.get('/api/dashboard/health')
  return response.data
}

export async function getSystemAlerts(
  includeResolved: boolean = false
): Promise<SystemAlert[]> {
  const response = await api.get('/api/dashboard/alerts', {
    params: { include_resolved: includeResolved },
  })
  return response.data.alerts || []
}

// Visualizations
export async function getVisualizationData(
  method: 'tsne' | 'umap' | 'pca' = 'tsne',
  query?: string
): Promise<VisualizationData> {
  const response = await api.post('/api/viz/projection', {
    method,
    n_components: 2,
    query,
  })
  return response.data
}

// Conversations
export async function getConversations(
  limit: number = 50,
  offset: number = 0,
  filters?: {
    startDate?: string
    endDate?: string
    hasRating?: boolean
    sessionId?: string
  }
): Promise<{ conversations: Conversation[]; total: number }> {
  const response = await api.get('/api/analytics/conversations', {
    params: { limit, offset, ...filters },
  })
  return response.data
}

export async function getConversation(sessionId: string): Promise<Conversation> {
  const response = await api.get(`/api/analytics/conversations/${sessionId}`)
  return response.data
}

export async function exportConversations(
  format: 'csv' | 'json' = 'csv'
): Promise<Blob> {
  const response = await api.get('/api/analytics/conversations/export', {
    params: { format },
    responseType: 'blob',
  })
  return response.data
}

// WebSocket connection for real-time updates
export class DashboardWebSocket {
  private ws: WebSocket | null = null
  private reconnectTimeout: NodeJS.Timeout | null = null
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5

  constructor(
    private url: string = API_BASE_URL.replace('http', 'ws') + '/api/dashboard/ws',
    private onMessage?: (data: any) => void,
    private onError?: (error: Event) => void
  ) {}

  connect() {
    try {
      this.ws = new WebSocket(this.url)

      this.ws.onopen = () => {
        console.log('Dashboard WebSocket connected')
        this.reconnectAttempts = 0
      }

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          this.onMessage?.(data)
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error)
        }
      }

      this.ws.onerror = (error) => {
        console.error('WebSocket error:', error)
        this.onError?.(error)
      }

      this.ws.onclose = () => {
        console.log('Dashboard WebSocket disconnected')
        this.attemptReconnect()
      }
    } catch (error) {
      console.error('Failed to create WebSocket:', error)
      this.attemptReconnect()
    }
  }

  private attemptReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('Max reconnection attempts reached')
      return
    }

    this.reconnectAttempts++
    const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000)

    this.reconnectTimeout = setTimeout(() => {
      console.log(`Reconnecting... (attempt ${this.reconnectAttempts})`)
      this.connect()
    }, delay)
  }

  disconnect() {
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout)
    }
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
  }

  send(data: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    } else {
      console.warn('WebSocket is not connected')
    }
  }
}

export default api
