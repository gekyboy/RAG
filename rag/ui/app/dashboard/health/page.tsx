'use client'

import { useEffect, useState } from 'react'
import { Cpu, HardDrive, Activity, Zap, Server, AlertCircle } from 'lucide-react'
import MetricCard from '@/components/dashboard/MetricCard'
import GaugeChart from '@/components/dashboard/GaugeChart'
import LineChart from '@/components/dashboard/LineChart'
import AlertPanel from '@/components/dashboard/AlertPanel'
import { useDashboardStore } from '@/lib/dashboard-store'
import {
  getSystemMetrics,
  getOllamaHealth,
  getSystemAlerts,
} from '@/lib/dashboard-api'
import { cn } from '@/lib/utils'

export default function HealthPage() {
  const {
    systemMetrics,
    systemAlerts,
    healthLoading,
    setSystemMetrics,
    setSystemAlerts,
    setHealthLoading,
    resolveAlert,
    connectWebSocket,
    disconnectWebSocket,
  } = useDashboardStore()

  const [ollamaStatus, setOllamaStatus] = useState<any>(null)
  const [metricsHistory, setMetricsHistory] = useState<any[]>([])

  useEffect(() => {
    // Connect WebSocket for real-time updates
    connectWebSocket()

    // Initial fetch
    fetchData()

    // Auto-refresh every 5s
    const interval = setInterval(fetchData, 5000)

    return () => {
      clearInterval(interval)
      disconnectWebSocket()
    }
  }, [])

  useEffect(() => {
    // Track metrics history for charts
    if (systemMetrics) {
      setMetricsHistory((prev) => {
        const newHistory = [
          ...prev,
          {
            time: new Date().toLocaleTimeString(),
            cpu: systemMetrics.cpu_percent,
            memory: systemMetrics.memory_percent,
            disk: systemMetrics.disk_percent,
          },
        ]
        // Keep last 20 data points
        return newHistory.slice(-20)
      })
    }
  }, [systemMetrics])

  const fetchData = async () => {
    setHealthLoading(true)
    try {
      const [metrics, ollama, alerts] = await Promise.all([
        getSystemMetrics(),
        getOllamaHealth(),
        getSystemAlerts(),
      ])

      setSystemMetrics(metrics)
      setOllamaStatus(ollama)
      setSystemAlerts(alerts)
    } catch (error) {
      console.error('Failed to fetch health data:', error)
    } finally {
      setHealthLoading(false)
    }
  }

  const getOllamaStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
        return 'text-green-500'
      case 'unhealthy':
        return 'text-red-500'
      default:
        return 'text-yellow-500'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-foreground">System Health</h1>
        <p className="text-muted-foreground mt-1">
          Monitor system resources and service status
        </p>
      </div>

      {/* System Alerts */}
      {systemAlerts.length > 0 && (
        <div>
          <h3 className="text-lg font-semibold mb-3">Active Alerts</h3>
          <AlertPanel alerts={systemAlerts} onResolve={resolveAlert} />
        </div>
      )}

      {/* Ollama Status */}
      <div className="rounded-lg border border-border bg-card p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <Server className="w-6 h-6 text-primary" />
            <h3 className="text-lg font-semibold">Ollama Service</h3>
          </div>
          <div className={cn('flex items-center gap-2', getOllamaStatusColor(ollamaStatus?.status))}>
            <div className="w-2 h-2 rounded-full bg-current animate-pulse" />
            <span className="text-sm font-medium capitalize">
              {ollamaStatus?.status || 'unknown'}
            </span>
          </div>
        </div>
        {ollamaStatus?.models && (
          <div className="space-y-2">
            <p className="text-sm text-muted-foreground">
              <span className="font-medium">Models loaded:</span> {ollamaStatus.models.join(', ')}
            </p>
            {ollamaStatus.version && (
              <p className="text-sm text-muted-foreground">
                <span className="font-medium">Version:</span> {ollamaStatus.version}
              </p>
            )}
          </div>
        )}
        {ollamaStatus?.error && (
          <div className="mt-3 p-3 rounded bg-red-500/10 border border-red-500/20">
            <p className="text-sm text-red-500">{ollamaStatus.error}</p>
          </div>
        )}
      </div>

      {/* System Metrics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Request Rate"
          value={`${systemMetrics?.request_rate || 0}/s`}
          icon={Activity}
          subtitle="Requests per second"
        />
        <MetricCard
          title="Error Rate"
          value={`${((systemMetrics?.error_rate || 0) * 100).toFixed(2)}%`}
          icon={AlertCircle}
          valueColor={
            (systemMetrics?.error_rate || 0) > 0.05 ? 'text-red-500' : 'text-green-500'
          }
          subtitle="Percentage of failed requests"
        />
        <MetricCard
          title="Avg Response Time"
          value={`${systemMetrics?.avg_response_time || 0}ms`}
          icon={Zap}
          subtitle="Average latency"
        />
        <MetricCard
          title="Uptime"
          value="99.9%"
          icon={Server}
          trend={{ value: 0.1, direction: 'up' }}
          subtitle="Last 30 days"
        />
      </div>

      {/* Resource Gauges */}
      <div className="rounded-lg border border-border bg-card p-6">
        <h3 className="text-lg font-semibold mb-6">Resource Usage</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
          <GaugeChart
            value={systemMetrics?.cpu_percent || 0}
            label="CPU"
            thresholds={{ warning: 70, critical: 90 }}
          />
          <GaugeChart
            value={systemMetrics?.memory_percent || 0}
            label="Memory"
            thresholds={{ warning: 75, critical: 90 }}
          />
          <GaugeChart
            value={systemMetrics?.disk_percent || 0}
            label="Disk"
            thresholds={{ warning: 80, critical: 95 }}
          />
          {systemMetrics?.gpu_percent !== undefined && (
            <GaugeChart
              value={systemMetrics.gpu_percent}
              label="GPU"
              thresholds={{ warning: 75, critical: 90 }}
            />
          )}
        </div>
      </div>

      {/* Resource History */}
      <div className="rounded-lg border border-border bg-card p-6">
        <h3 className="text-lg font-semibold mb-4">Resource History</h3>
        <LineChart
          data={metricsHistory}
          lines={[
            { dataKey: 'cpu', name: 'CPU %', color: '#3b82f6' },
            { dataKey: 'memory', name: 'Memory %', color: '#10b981' },
            { dataKey: 'disk', name: 'Disk %', color: '#f59e0b' },
          ]}
          xAxisKey="time"
          height={300}
        />
      </div>

      {/* Loading Overlay */}
      {healthLoading && (
        <div className="fixed top-4 right-4 bg-card border border-border rounded-lg p-4 shadow-lg">
          <div className="flex items-center gap-3">
            <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-primary" />
            <p className="text-sm text-muted-foreground">Refreshing...</p>
          </div>
        </div>
      )}
    </div>
  )
}
