'use client'

import { useEffect, useState } from 'react'
import { BarChart3, Clock, CheckCircle, TrendingUp } from 'lucide-react'
import MetricCard from '@/components/dashboard/MetricCard'
import LineChart from '@/components/dashboard/LineChart'
import BarChart from '@/components/dashboard/BarChart'
import DataTable from '@/components/dashboard/DataTable'
import AlertPanel from '@/components/dashboard/AlertPanel'
import { useDashboardStore } from '@/lib/dashboard-store'
import {
  getAnalyticsMetrics,
  getTopQueries,
  getFailedQueries,
} from '@/lib/dashboard-api'

export default function AnalyticsPage() {
  const {
    analyticsMetrics,
    topQueries,
    failedQueries,
    analyticsTimeRange,
    analyticsLoading,
    setAnalyticsMetrics,
    setTopQueries,
    setFailedQueries,
    setAnalyticsTimeRange,
    setAnalyticsLoading,
    connectWebSocket,
    disconnectWebSocket,
  } = useDashboardStore()

  const [refreshInterval, setRefreshInterval] = useState<NodeJS.Timeout | null>(null)

  useEffect(() => {
    // Connect WebSocket for real-time updates
    connectWebSocket()

    // Initial fetch
    fetchData()

    // Setup auto-refresh every 30s
    const interval = setInterval(fetchData, 30000)
    setRefreshInterval(interval)

    return () => {
      if (interval) clearInterval(interval)
      disconnectWebSocket()
    }
  }, [analyticsTimeRange])

  const fetchData = async () => {
    setAnalyticsLoading(true)
    try {
      const [metrics, queries, failed] = await Promise.all([
        getAnalyticsMetrics(analyticsTimeRange),
        getTopQueries(10),
        getFailedQueries(20),
      ])

      setAnalyticsMetrics(metrics)
      setTopQueries(queries)
      setFailedQueries(failed)
    } catch (error) {
      console.error('Failed to fetch analytics data:', error)
    } finally {
      setAnalyticsLoading(false)
    }
  }

  // Transform data for charts
  const queryVolumeData = analyticsMetrics?.query_volume?.timestamps?.length
    ? analyticsMetrics.query_volume.timestamps.map((timestamp, i) => ({
        time: new Date(timestamp).toLocaleTimeString(),
        queries: analyticsMetrics.query_volume.values[i],
      }))
    : []

  const latencyData = analyticsMetrics?.avg_latency?.timestamps?.length
    ? analyticsMetrics.avg_latency.timestamps.map((timestamp, i) => ({
        time: new Date(timestamp).toLocaleTimeString(),
        latency: analyticsMetrics.avg_latency.values[i],
      }))
    : []

  const ragasData = analyticsMetrics?.ragas_scores?.faithfulness?.timestamps?.length
    ? analyticsMetrics.ragas_scores.faithfulness.timestamps.map((timestamp, i) => ({
        time: new Date(timestamp).toLocaleTimeString(),
        faithfulness: analyticsMetrics.ragas_scores.faithfulness.values[i],
        relevance: analyticsMetrics.ragas_scores.relevance.values[i],
        precision: analyticsMetrics.ragas_scores.context_precision.values[i],
      }))
    : []

  // Calculate summary metrics (with safe navigation)
  const totalQueries = analyticsMetrics?.query_volume?.values?.reduce((a, b) => a + b, 0) || 0
  const avgLatency = (analyticsMetrics?.avg_latency?.values?.reduce((a, b) => a + b, 0) || 0) / (analyticsMetrics?.avg_latency?.values?.length || 1)
  const successRate = analyticsMetrics?.success_rate?.values?.[analyticsMetrics.success_rate.values.length - 1] || 0
  const avgFaithfulness = (analyticsMetrics?.ragas_scores?.faithfulness?.values?.reduce((a, b) => a + b, 0) || 0) / (analyticsMetrics?.ragas_scores?.faithfulness?.values?.length || 1)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-foreground">Analytics Dashboard</h1>
          <p className="text-muted-foreground mt-1">
            Monitor query volume, performance, and quality metrics
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={analyticsTimeRange}
            onChange={(e) => setAnalyticsTimeRange(e.target.value as any)}
            className="px-3 py-2 rounded-lg border border-border bg-card text-foreground"
          >
            <option value="1h">Last Hour</option>
            <option value="6h">Last 6 Hours</option>
            <option value="24h">Last 24 Hours</option>
            <option value="7d">Last 7 Days</option>
            <option value="30d">Last 30 Days</option>
          </select>
        </div>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Queries"
          value={totalQueries.toLocaleString()}
          icon={BarChart3}
          trend={{ value: 12, direction: 'up' }}
          subtitle={`in ${analyticsTimeRange}`}
        />
        <MetricCard
          title="Avg Latency"
          value={`${avgLatency.toFixed(0)}ms`}
          icon={Clock}
          trend={{ value: 5, direction: 'down' }}
          subtitle="Response time"
        />
        <MetricCard
          title="Success Rate"
          value={`${(successRate * 100).toFixed(1)}%`}
          icon={CheckCircle}
          trend={{ value: 2, direction: 'up' }}
          valueColor={successRate > 0.95 ? 'text-green-500' : 'text-yellow-500'}
        />
        <MetricCard
          title="Avg Faithfulness"
          value={avgFaithfulness.toFixed(2)}
          icon={TrendingUp}
          trend={{ value: 3, direction: 'up' }}
          subtitle="RAGAS score"
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-lg border border-border bg-card p-6">
          <h3 className="text-lg font-semibold mb-4">Query Volume</h3>
          <LineChart
            data={queryVolumeData}
            lines={[{ dataKey: 'queries', name: 'Queries', color: '#3b82f6' }]}
            xAxisKey="time"
            height={250}
          />
        </div>
        <div className="rounded-lg border border-border bg-card p-6">
          <h3 className="text-lg font-semibold mb-4">Average Latency</h3>
          <LineChart
            data={latencyData}
            lines={[{ dataKey: 'latency', name: 'Latency (ms)', color: '#10b981' }]}
            xAxisKey="time"
            height={250}
          />
        </div>
      </div>

      {/* RAGAS Scores */}
      <div className="rounded-lg border border-border bg-card p-6">
        <h3 className="text-lg font-semibold mb-4">Quality Metrics (RAGAS Scores)</h3>
        <LineChart
          data={ragasData}
          lines={[
            { dataKey: 'faithfulness', name: 'Faithfulness', color: '#3b82f6' },
            { dataKey: 'relevance', name: 'Relevance', color: '#10b981' },
            { dataKey: 'precision', name: 'Context Precision', color: '#f59e0b' },
          ]}
          xAxisKey="time"
          height={300}
        />
      </div>

      {/* Top Queries Table */}
      <div className="rounded-lg border border-border bg-card p-6">
        <h3 className="text-lg font-semibold mb-4">Top Queries</h3>
        <DataTable
          data={topQueries}
          keyField="query"
          columns={[
            {
              key: 'query',
              header: 'Query',
              sortable: true,
              render: (row) => (
                <span className="font-medium text-foreground line-clamp-1">
                  {row.query}
                </span>
              ),
            },
            {
              key: 'count',
              header: 'Count',
              sortable: true,
              width: 'w-24',
              render: (row) => (
                <span className="text-muted-foreground">{row.count}</span>
              ),
            },
            {
              key: 'avg_latency',
              header: 'Avg Latency',
              sortable: true,
              width: 'w-32',
              render: (row) => (
                <span className="text-muted-foreground">
                  {row.avg_latency != null ? `${row.avg_latency.toFixed(0)}ms` : 'N/A'}
                </span>
              ),
            },
            {
              key: 'success_rate',
              header: 'Success Rate',
              sortable: true,
              width: 'w-32',
              render: (row) => (
                <span className={(row.success_rate ?? 0) > 0.95 ? 'text-green-500' : 'text-yellow-500'}>
                  {row.success_rate != null ? `${(row.success_rate * 100).toFixed(1)}%` : 'N/A'}
                </span>
              ),
            },
          ]}
        />
      </div>

      {/* Failed Queries */}
      {failedQueries.length > 0 && (
        <div className="rounded-lg border border-border bg-card p-6">
          <h3 className="text-lg font-semibold mb-4">Recent Failed Queries</h3>
          <AlertPanel
            alerts={failedQueries.map((fq) => ({
              id: fq.timestamp,
              severity: 'warning',
              message: `"${fq.query}" - ${fq.error}`,
              timestamp: fq.timestamp,
              resolved: false,
            }))}
            maxVisible={10}
          />
        </div>
      )}

      {/* Loading Overlay */}
      {analyticsLoading && (
        <div className="fixed inset-0 bg-background/50 flex items-center justify-center z-50">
          <div className="bg-card border border-border rounded-lg p-6 shadow-lg">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto" />
            <p className="text-muted-foreground mt-4">Loading analytics...</p>
          </div>
        </div>
      )}
    </div>
  )
}
