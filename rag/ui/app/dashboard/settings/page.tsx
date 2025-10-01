'use client'

import { useState } from 'react'
import { Save, RotateCcw } from 'lucide-react'

export default function SettingsPage() {
  const [settings, setSettings] = useState({
    apiUrl: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
    refreshInterval: 30,
    maxConversations: 50,
    enableWebSocket: true,
    enableNotifications: true,
    defaultTimeRange: '24h',
    theme: 'system',
  })

  const handleSave = () => {
    localStorage.setItem('dashboardSettings', JSON.stringify(settings))
    alert('Settings saved successfully!')
  }

  const handleReset = () => {
    setSettings({
      apiUrl: 'http://localhost:8000',
      refreshInterval: 30,
      maxConversations: 50,
      enableWebSocket: true,
      enableNotifications: true,
      defaultTimeRange: '24h',
      theme: 'system',
    })
  }

  return (
    <div className="space-y-6 max-w-2xl">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-foreground">Settings</h1>
        <p className="text-muted-foreground mt-1">
          Configure dashboard preferences
        </p>
      </div>

      {/* Settings Form */}
      <div className="rounded-lg border border-border bg-card p-6 space-y-6">
        {/* API Settings */}
        <div>
          <h3 className="text-lg font-semibold mb-4">API Configuration</h3>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-2">API Base URL</label>
              <input
                type="text"
                value={settings.apiUrl}
                onChange={(e) =>
                  setSettings({ ...settings, apiUrl: e.target.value })
                }
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              />
            </div>
          </div>
        </div>

        {/* Dashboard Settings */}
        <div>
          <h3 className="text-lg font-semibold mb-4">Dashboard</h3>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-2">
                Auto-refresh Interval (seconds)
              </label>
              <input
                type="number"
                min="5"
                max="300"
                value={settings.refreshInterval}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    refreshInterval: parseInt(e.target.value),
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">
                Default Time Range
              </label>
              <select
                value={settings.defaultTimeRange}
                onChange={(e) =>
                  setSettings({ ...settings, defaultTimeRange: e.target.value })
                }
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              >
                <option value="1h">Last Hour</option>
                <option value="6h">Last 6 Hours</option>
                <option value="24h">Last 24 Hours</option>
                <option value="7d">Last 7 Days</option>
                <option value="30d">Last 30 Days</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">
                Max Conversations to Load
              </label>
              <input
                type="number"
                min="10"
                max="200"
                value={settings.maxConversations}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    maxConversations: parseInt(e.target.value),
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
              />
            </div>
          </div>
        </div>

        {/* Features */}
        <div>
          <h3 className="text-lg font-semibold mb-4">Features</h3>
          <div className="space-y-3">
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={settings.enableWebSocket}
                onChange={(e) =>
                  setSettings({ ...settings, enableWebSocket: e.target.checked })
                }
                className="rounded border-border"
              />
              <div>
                <p className="text-sm font-medium">Enable Real-time Updates</p>
                <p className="text-xs text-muted-foreground">
                  Automatically refresh metrics using WebSocket
                </p>
              </div>
            </label>

            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={settings.enableNotifications}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    enableNotifications: e.target.checked,
                  })
                }
                className="rounded border-border"
              />
              <div>
                <p className="text-sm font-medium">Enable Notifications</p>
                <p className="text-xs text-muted-foreground">
                  Show browser notifications for system alerts
                </p>
              </div>
            </label>
          </div>
        </div>

        {/* Appearance */}
        <div>
          <h3 className="text-lg font-semibold mb-4">Appearance</h3>
          <div>
            <label className="block text-sm font-medium mb-2">Theme</label>
            <select
              value={settings.theme}
              onChange={(e) =>
                setSettings({ ...settings, theme: e.target.value })
              }
              className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
            >
              <option value="light">Light</option>
              <option value="dark">Dark</option>
              <option value="system">System</option>
            </select>
          </div>
        </div>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-3">
        <button
          onClick={handleSave}
          className="flex items-center gap-2 px-6 py-2 rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
        >
          <Save className="w-4 h-4" />
          Save Changes
        </button>
        <button
          onClick={handleReset}
          className="flex items-center gap-2 px-6 py-2 rounded-lg border border-border hover:bg-accent transition-colors"
        >
          <RotateCcw className="w-4 h-4" />
          Reset to Defaults
        </button>
      </div>
    </div>
  )
}
