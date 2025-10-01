'use client'

import { cn } from '@/lib/utils'

interface GaugeChartProps {
  value: number
  max?: number
  label: string
  size?: number
  showValue?: boolean
  thresholds?: {
    warning: number
    critical: number
  }
}

export default function GaugeChart({
  value,
  max = 100,
  label,
  size = 120,
  showValue = true,
  thresholds = { warning: 70, critical: 90 },
}: GaugeChartProps) {
  const percentage = Math.min((value / max) * 100, 100)
  const strokeWidth = 8
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  const strokeDashoffset = circumference - (percentage / 100) * circumference

  const getColor = () => {
    if (percentage >= thresholds.critical) return '#ef4444' // red
    if (percentage >= thresholds.warning) return '#f59e0b' // yellow
    return '#10b981' // green
  }

  return (
    <div className="flex flex-col items-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="transform -rotate-90">
          {/* Background circle */}
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="hsl(var(--muted))"
            strokeWidth={strokeWidth}
          />
          {/* Progress circle */}
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={getColor()}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            className="transition-all duration-500"
          />
        </svg>
        {showValue && (
          <div className="absolute inset-0 flex items-center justify-center">
            <span className="text-2xl font-bold" style={{ color: getColor() }}>
              {Math.round(percentage)}%
            </span>
          </div>
        )}
      </div>
      <p className="mt-2 text-sm font-medium text-muted-foreground">{label}</p>
    </div>
  )
}
