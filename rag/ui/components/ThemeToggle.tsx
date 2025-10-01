'use client'

import { useChatStore } from '@/lib/store'
import { Moon, Sun } from 'lucide-react'

export default function ThemeToggle() {
  const { theme, toggleTheme } = useChatStore()

  return (
    <button
      onClick={toggleTheme}
      className="p-2 rounded-lg hover:bg-accent text-muted-foreground hover:text-foreground transition-colors"
      title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
    >
      {theme === 'light' ? (
        <Moon className="w-5 h-5" />
      ) : (
        <Sun className="w-5 h-5" />
      )}
    </button>
  )
}
