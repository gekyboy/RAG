# RAG System UI - Chat Interface & Analytics Dashboard

A modern, production-ready web interface for the RAG (Retrieval-Augmented Generation) system, featuring a ChatGPT-style chat interface and a comprehensive analytics dashboard.

Built with **Next.js 14**, **TypeScript**, **Tailwind CSS**, and **Recharts**.

---

## 🎯 Features

### Chat Interface
- **Modern ChatGPT-style UI** - Clean, intuitive conversation interface
- **Real-time Responses** - Instant question-answering with document retrieval
- **Source Citations** - Expandable cards showing retrieved documents with relevance scores
- **Dark/Light Mode** - Toggle between themes with persistence
- **Responsive Design** - Works on desktop, tablet, and mobile
- **Type-Safe** - Full TypeScript coverage

### Analytics Dashboard
- **Real-time Query Monitoring** - Track query volume, latency, and success rates
- **System Health Dashboard** - Monitor CPU, memory, and GPU usage
- **Interactive 2D/3D Visualizations** - Embedding space exploration with Plotly.js
- **Conversation Browser** - Review and analyze past conversations
- **RAGAS Quality Metrics** - Faithfulness, relevance, and context precision scores
- **WebSocket Real-time Updates** - Live data streaming

---

## 📁 Project Structure

```
ui/
├── app/                          # Next.js App Router
│   ├── dashboard/               # Analytics Dashboard
│   │   ├── layout.tsx          # Dashboard layout with sidebar
│   │   ├── analytics/page.tsx  # Query analytics & metrics
│   │   ├── health/page.tsx     # System health monitoring
│   │   ├── viz/page.tsx        # Embedding visualizations (2D/3D)
│   │   ├── conversations/      # Conversation browser
│   │   └── settings/page.tsx   # Dashboard settings
│   ├── layout.tsx              # Root layout with metadata
│   ├── page.tsx                # Main chat interface (home)
│   ├── globals.css             # Global styles (Tailwind + custom)
│   └── api/
│       └── chat/route.ts       # API proxy to FastAPI backend
├── components/
│   ├── dashboard/              # Dashboard-specific components
│   │   ├── MetricCard.tsx     # Metric display cards
│   │   ├── LineChart.tsx      # Time series charts
│   │   ├── BarChart.tsx       # Bar charts
│   │   ├── GaugeChart.tsx     # Circular gauge
│   │   ├── AlertPanel.tsx     # System alerts
│   │   └── DataTable.tsx      # Sortable data tables
│   ├── Header.tsx              # Top navigation
│   ├── ThemeToggle.tsx         # Dark/light mode toggle
│   ├── ChatContainer.tsx       # Message list with scroll
│   ├── ChatMessage.tsx         # Individual message bubble
│   ├── ChatInput.tsx           # Input area with send button
│   └── SourceCard.tsx          # Collapsible source citation
├── lib/
│   ├── dashboard-api.ts        # Dashboard API client
│   ├── dashboard-store.ts      # Dashboard state management (Zustand)
│   ├── store.ts                # Chat state management (Zustand)
│   ├── api.ts                  # FastAPI client functions
│   └── utils.ts                # Helper functions
├── public/                     # Static assets
├── package.json                # Dependencies
├── tsconfig.json               # TypeScript config
├── tailwind.config.ts          # Tailwind config
├── next.config.js              # Next.js config
├── .env.local                  # Environment variables
└── README.md                   # This file
```

---

## 🚀 Quick Start

### Prerequisites

- **Node.js**: 18.0 or higher
- **npm**: 9.0 or higher
- **FastAPI Backend**: Running on http://localhost:8000

### Installation

#### 1. Install Dependencies

```bash
cd rag/ui
npm install
```

This installs:
- `recharts` - For 2D charts
- `plotly.js` & `react-plotly.js` - For 3D visualizations
- `@react-three/fiber` & `@react-three/drei` - For future 3D enhancements
- `three` - 3D rendering library
- `zustand` - State management
- `axios` - HTTP client
- `lucide-react` - Icons

#### 2. Configure Environment

The `.env.local` file should contain:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Modify if your backend runs on a different port.

#### 3. Start the Backend

Ensure the FastAPI backend is running. From the project root:

```bash
# Use the unified service manager (recommended)
python start.py

# OR start backend only
python start.py --backend-only
```

#### 4. Start the UI

```bash
npm run dev
```

The UI will be available at **http://localhost:3000**

---

## 📱 Application Pages

### Chat Interface (Home)
**URL**: http://localhost:3000

The main chat interface where users ask questions and receive answers with source citations.

**Features**:
- Welcome screen with suggested questions
- Auto-scrolling message history
- Expandable source cards with document content and relevance scores
- Copy message functionality
- Dark/light theme toggle
- Clear chat history button

### Dashboard Pages

Access the dashboard via the "Dashboard" button in the header or navigate directly to:

#### Analytics Dashboard
**URL**: http://localhost:3000/dashboard/analytics

Monitor query performance and quality metrics:
- Real-time query volume (line chart)
- Average latency tracking
- Success rate monitoring
- RAGAS quality scores (faithfulness, relevance, context precision)
- Top queries table with performance stats
- Failed queries alert panel
- Configurable time ranges (1h, 6h, 24h, 7d, 30d)
- Auto-refresh every 30 seconds

#### Health Monitoring
**URL**: http://localhost:3000/dashboard/health

Track system resource usage:
- CPU usage (%) with history
- Memory usage (MB/GB) with history
- GPU usage (%) and VRAM (MB) - if available
- Ollama models status and health
- Active connections count
- Request queue depth
- System alerts and warnings

#### Embedding Visualizations
**URL**: http://localhost:3000/dashboard/viz

Interactive document embedding exploration:
- **2D Scatter Plot** - PCA/t-SNE projections with cluster coloring
- **3D Interactive Plot** - Rotate and zoom through embedding space
- Document hover tooltips with content preview
- Cluster analysis with color coding
- Download visualizations as images

#### Conversations Browser
**URL**: http://localhost:3000/dashboard/conversations

Browse and analyze conversation history:
- Paginated conversation list
- Search and filter conversations
- View full conversation details
- Performance metrics per conversation
- Export conversation data

#### Settings
**URL**: http://localhost:3000/dashboard/settings

Configure dashboard preferences:
- Auto-refresh intervals
- Default time ranges
- Chart preferences
- Theme settings
- Notification preferences

---

## 🎨 User Interface

### Visual Design

The interface uses a modern, clean design inspired by ChatGPT:

**Light Mode:**
- Background: White
- Foreground: Dark gray
- Primary: Blue (#3B82F6)
- Muted: Light gray

**Dark Mode:**
- Background: Dark blue-gray (#0F172A)
- Foreground: Light gray
- Primary: Bright blue (#60A5FA)
- Muted: Dark gray

### Custom Animations

- **Typing indicator** - Bouncing dots during loading
- **Message fade-in** - Smooth appearance of new messages
- **Smooth transitions** - Theme switching and component state changes

---

## 🔌 API Integration

The UI connects to the FastAPI backend via two methods:

### 1. Next.js API Route Proxy

Located at `/app/api/chat/route.ts`, this proxy:
- Avoids CORS issues
- Forwards requests to `http://localhost:8000/api/query`
- Handles errors and retries

### 2. Direct API Calls (Dashboard)

Dashboard components use `dashboard-api.ts` for:
- `/monitoring/analytics` - Query analytics data
- `/monitoring/health` - System health metrics
- `/monitoring/viz/embeddings-2d` - 2D visualization data
- `/monitoring/viz/embeddings-3d` - 3D visualization data
- `/monitoring/conversations` - Conversation history

### Request Format (Chat)

```typescript
{
  "question": "What is the main topic?",
  "corpus_path": "data/enriched/corpus.enriched.jsonl",
  "top_k": 5
}
```

### Response Format (Chat)

```typescript
{
  "answer": "The main topic is...",
  "sources": [
    {
      "id": "doc_1",
      "content": "Document content...",
      "score": 0.92,
      "metadata": {}
    }
  ],
  "query_time": 1.23
}
```

---

## 🧠 State Management

Using **Zustand** for efficient global state:

### Chat State (`lib/store.ts`)

```typescript
interface ChatState {
  messages: Message[]        // Chat history
  isLoading: boolean         // Loading state
  error: string | null       // Error message
  theme: 'light' | 'dark'    // Current theme

  // Actions
  addMessage()               // Add new message
  setLoading()               // Update loading state
  setError()                 // Set error
  toggleTheme()              // Switch theme
  clearMessages()            // Clear chat history
}
```

### Dashboard State (`lib/dashboard-store.ts`)

```typescript
interface DashboardState {
  timeRange: string          // Selected time range
  autoRefresh: boolean       // Auto-refresh toggle
  refreshInterval: number    // Refresh interval (ms)

  // Actions
  setTimeRange()             // Update time range
  toggleAutoRefresh()        // Toggle auto-refresh
  setRefreshInterval()       // Update interval
}
```

---

## 🛠️ Development

### Available Scripts

```bash
npm run dev      # Start development server (http://localhost:3000)
npm run build    # Build for production
npm run start    # Start production server
npm run lint     # Run ESLint (if configured)
```

### Adding New Features

1. **New Component**: Add to `/components` or `/components/dashboard`
2. **New Dashboard Page**: Add to `/app/dashboard/[page-name]/page.tsx`
3. **New API Endpoint**: Add to `/app/api/[endpoint-name]/route.ts`
4. **State Update**: Modify `/lib/store.ts` or `/lib/dashboard-store.ts`
5. **Utility Function**: Add to `/lib/utils.ts`

---

## 🐛 Troubleshooting

### Backend Connection Errors

**Error**: "Failed to connect to backend"

**Solutions**:
1. Verify backend is running: `curl http://localhost:8000/health`
2. Check `.env.local` has correct URL
3. Ensure backend is accessible (no firewall blocking)
4. Check browser console for detailed errors

### UI Not Loading

**Error**: "npm install" fails

**Solutions**:
1. Clear cache: `npm cache clean --force`
2. Delete `node_modules` and `package-lock.json`
3. Run `npm install` again
4. Verify Node.js version (18.0+)

### Dark Mode Not Working

**Solution**:
- Clear browser cache and localStorage
- Verify `localStorage` is enabled in browser
- Check Tailwind config has `darkMode: 'class'`

### Dashboard Charts Not Rendering

**Solutions**:
1. Verify backend monitoring endpoints are working
2. Check browser console for errors
3. Ensure recharts and plotly.js are installed
4. Clear browser cache

---

## ⚡ Performance

- **Initial Load**: ~500ms (production build)
- **Message Render**: <50ms
- **API Calls**: Depends on backend (typically 1-3s)
- **Dashboard Refresh**: ~200ms for analytics data

---

## 🔒 Security

- No sensitive data in client-side code
- API proxy prevents direct backend exposure
- Environment variables for configuration
- CORS handled via Next.js proxy

---

## 🌐 Browser Support

- **Chrome/Edge**: 90+
- **Firefox**: 88+
- **Safari**: 14+

---

## 📋 Future Enhancements

- [ ] WebSocket support for streaming chat responses
- [ ] Message history persistence (localStorage/backend)
- [ ] Multi-corpus selection UI
- [ ] Advanced search filters in dashboard
- [ ] Export chat history to file
- [ ] Voice input for questions
- [ ] Code syntax highlighting in responses
- [ ] Real-time collaboration features
- [ ] PDF export of conversations
- [ ] Advanced embedding clustering algorithms

---

## 📞 Support

For issues or questions:
1. Check this README
2. Review backend logs at backend terminal
3. Check browser console for errors (F12)
4. Verify API endpoint connectivity with curl/Postman

---

**Built with Next.js 14, TypeScript, Tailwind CSS, Recharts, and Plotly.js**

**Version**: 2.0.0
**Last Updated**: 2025-10-02
