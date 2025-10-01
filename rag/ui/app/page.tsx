'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import Header from '@/components/Header'
import ChatContainer from '@/components/ChatContainer'
import ChatInput from '@/components/ChatInput'
import { useChatStore } from '@/lib/store'

export default function Home() {
  const { theme } = useChatStore()
  const router = useRouter()

  useEffect(() => {
    // Apply theme to document
    if (theme === 'dark') {
      document.documentElement.classList.add('dark')
    } else {
      document.documentElement.classList.remove('dark')
    }
  }, [theme])

  return (
    <div className="flex flex-col h-screen bg-background">
      <Header />
      <div className="flex-1 overflow-hidden">
        <ChatContainer />
      </div>
      <div className="border-t border-border bg-background">
        <ChatInput />
      </div>
    </div>
  )
}
