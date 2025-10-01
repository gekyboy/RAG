'use client'

import { AlertTriangle, Info, XCircle, X } from 'lucide-react'
import { cn } from '@/lib/utils'
import { SystemAlert } from '@/lib/dashboard-api'

interface AlertPanelProps {
  alerts: SystemAlert[]
  onResolve?: (alertId: string) => void
  maxVisible?: number
}

export default function AlertPanel({
  alerts,
  onResolve,
  maxVisible = 5,
}: AlertPanelProps) {
  const activeAlerts = alerts.filter((a) => !a.resolved).slice(0, maxVisible)

  if (activeAlerts.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-card p-6">
        <div className="flex items-center gap-3 text-muted-foreground">
          <Info className="w-5 h-5" />
          <p className="text-sm">No active alerts</p>
        </div>
      </div>
    )
  }

  const getAlertIcon = (severity: string) => {
    switch (severity) {
      case 'critical':
        return <XCircle className="w-5 h-5" />
      case 'warning':
        return <AlertTriangle className="w-5 h-5" />
      default:
        return <Info className="w-5 h-5" />
    }
  }

  const getAlertColor = (severity: string) => {
    switch (severity) {
      case 'critical':
        return 'border-red-500 bg-red-500/10 text-red-500'
      case 'warning':
        return 'border-yellow-500 bg-yellow-500/10 text-yellow-500'
      default:
        return 'border-blue-500 bg-blue-500/10 text-blue-500'
    }
  }

  return (
    <div className="space-y-3">
      {activeAlerts.map((alert) => (
        <div
          key={alert.id}
          className={cn(
            'rounded-lg border p-4 transition-all',
            getAlertColor(alert.severity)
          )}
        >
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-3 flex-1">
              {getAlertIcon(alert.severity)}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium">{alert.message}</p>
                <p className="text-xs opacity-75 mt-1">
                  {new Date(alert.timestamp).toLocaleString()}
                </p>
              </div>
            </div>
            {onResolve && (
              <button
                onClick={() => onResolve(alert.id)}
                className="p-1 rounded hover:bg-background/50 transition-colors"
                title="Resolve alert"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}
