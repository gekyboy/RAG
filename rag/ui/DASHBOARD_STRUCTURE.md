# Dashboard UI Structure Summary

## File Tree

```
rag/ui/
├── app/
│   ├── dashboard/
│   │   ├── layout.tsx                  # Sidebar layout with navigation
│   │   ├── analytics/
│   │   │   └── page.tsx               # Analytics dashboard (NEW)
│   │   ├── health/
│   │   │   └── page.tsx               # System health monitoring (NEW)
│   │   ├── viz/
│   │   │   └── page.tsx               # Embedding visualizations (NEW)
│   │   ├── conversations/
│   │   │   └── page.tsx               # Conversation browser (NEW)
│   │   └── settings/
│   │       └── page.tsx               # Dashboard settings (NEW)
│   ├── layout.tsx                     # Root layout (EXISTING)
│   ├── page.tsx                       # Chat interface (MODIFIED - added dashboard link)
│   └── globals.css                    # Global styles (EXISTING)
│
├── components/
│   ├── dashboard/                     # NEW FOLDER
│   │   ├── MetricCard.tsx            # Metric display card with trends
│   │   ├── LineChart.tsx             # Recharts line chart wrapper
│   │   ├── BarChart.tsx              # Recharts bar chart wrapper
│   │   ├── GaugeChart.tsx            # Circular gauge with thresholds
│   │   ├── AlertPanel.tsx            # System alerts display
│   │   └── DataTable.tsx             # Sortable data table
│   ├── Header.tsx                     # App header (MODIFIED - added dashboard link)
│   ├── ThemeToggle.tsx               # Theme toggle (EXISTING)
│   └── ...                           # Chat components (EXISTING)
│
├── lib/
│   ├── dashboard-api.ts              # Dashboard API client (NEW)
│   ├── dashboard-store.ts            # Dashboard state management (NEW)
│   ├── store.ts                      # Chat state (EXISTING)
│   ├── api.ts                        # Chat API (EXISTING)
│   └── utils.ts                      # Utilities (EXISTING)
│
├── package.json                       # Dependencies (MODIFIED - added chart libs)
├── DASHBOARD_README.md               # Dashboard documentation (NEW)
└── DASHBOARD_STRUCTURE.md            # This file (NEW)
```

## New Dependencies Added

```json
{
  "dependencies": {
    "@react-three/drei": "^9.92.0",
    "@react-three/fiber": "^8.15.0",
    "plotly.js": "^2.27.0",
    "react-plotly.js": "^2.6.0",
    "recharts": "^2.10.0",
    "three": "^0.160.0"
  },
  "devDependencies": {
    "@types/plotly.js": "^2.12.29",
    "@types/react-plotly.js": "^2.6.3",
    "@types/three": "^0.160.0"
  }
}
```

## Dashboard Pages Overview

### 1. Analytics Dashboard (`/dashboard/analytics`)
- **Features**: Query volume, latency, success rate, RAGAS scores
- **Charts**: Line charts (query volume, latency, RAGAS)
- **Tables**: Top queries, failed queries
- **Real-time**: WebSocket updates every 30s
- **Components Used**: MetricCard, LineChart, DataTable, AlertPanel

### 2. System Health (`/dashboard/health`)
- **Features**: CPU, Memory, Disk, GPU monitoring
- **Charts**: Gauge charts (resources), Line chart (history)
- **Status**: Ollama service health
- **Real-time**: Auto-refresh every 5s
- **Components Used**: MetricCard, GaugeChart, LineChart, AlertPanel

### 3. Visualizations (`/dashboard/viz`)
- **Features**: 2D/3D embedding scatter plots
- **Methods**: t-SNE, UMAP, PCA
- **Interactive**: Zoom, pan, rotate, hover tooltips
- **Export**: Download as PNG
- **Components Used**: Plotly (dynamic import)

### 4. Conversations (`/dashboard/conversations`)
- **Features**: Search, filter, browse conversations
- **Filters**: Date range, session ID, rating
- **Details**: Full message history, sources, feedback
- **Export**: CSV export
- **Components Used**: DataTable, custom conversation views

### 5. Settings (`/dashboard/settings`)
- **Features**: API config, refresh intervals, theme
- **Storage**: LocalStorage persistence
- **Reset**: Restore defaults
- **Components Used**: Form inputs, buttons

## Component Library

### MetricCard
```tsx
<MetricCard
  title="Total Queries"
  value={1234}
  icon={BarChart3}
  trend={{ value: 12, direction: 'up' }}
  subtitle="in last 24h"
/>
```

### LineChart
```tsx
<LineChart
  data={chartData}
  lines={[
    { dataKey: 'queries', name: 'Queries', color: '#3b82f6' }
  ]}
  xAxisKey="time"
  height={300}
/>
```

### GaugeChart
```tsx
<GaugeChart
  value={75}
  label="CPU"
  thresholds={{ warning: 70, critical: 90 }}
/>
```

### DataTable
```tsx
<DataTable
  data={queries}
  keyField="id"
  columns={[
    { key: 'query', header: 'Query', sortable: true },
    { key: 'count', header: 'Count', sortable: true }
  ]}
/>
```

## State Management

### Dashboard Store (Zustand)
- **Analytics**: Metrics, queries, time range, loading states
- **Health**: System metrics, alerts, loading states
- **Conversations**: List, filters, pagination, loading states
- **WebSocket**: Connection status, message handling
- **Cache**: TTL-based cache management

### API Client
- **Typed endpoints**: Full TypeScript interfaces
- **Error handling**: Axios interceptors
- **WebSocket**: Auto-reconnect with exponential backoff
- **Retry logic**: Failed request retry

## Responsive Breakpoints

- **Mobile** (`< 768px`): Hamburger menu, stacked cards
- **Tablet** (`768px - 1024px`): Collapsed sidebar, 2-column grids
- **Desktop** (`> 1024px`): Full sidebar, 3-4 column grids

## Theme Support

- **Light theme**: Default
- **Dark theme**: Full coverage
- **System theme**: Auto-detect OS preference
- **CSS variables**: Centralized color scheme

## Next Steps

1. **Install dependencies**:
   ```bash
   cd rag/ui
   npm install
   ```

2. **Start development**:
   ```bash
   npm run dev
   ```

3. **Access dashboard**:
   - Chat: http://localhost:3000
   - Analytics: http://localhost:3000/dashboard/analytics
   - Health: http://localhost:3000/dashboard/health
   - Visualizations: http://localhost:3000/dashboard/viz
   - Conversations: http://localhost:3000/dashboard/conversations
   - Settings: http://localhost:3000/dashboard/settings

4. **Backend integration**:
   - Implement endpoints listed in `DASHBOARD_README.md`
   - Enable CORS for frontend access
   - Setup WebSocket endpoint at `/ws/dashboard`

## Key Features Summary

✅ Professional dashboard layout with sidebar navigation
✅ 5 dashboard pages (Analytics, Health, Viz, Conversations, Settings)
✅ 6 reusable components (MetricCard, LineChart, BarChart, GaugeChart, AlertPanel, DataTable)
✅ Full TypeScript typing for API and state
✅ Real-time updates via WebSocket
✅ Dark/light theme support
✅ Responsive design (mobile, tablet, desktop)
✅ Export functionality (CSV)
✅ Interactive visualizations (2D/3D)
✅ Comprehensive documentation

## Total Files Created/Modified

**Created**: 17 files
- 5 dashboard pages
- 1 dashboard layout
- 6 dashboard components
- 2 library files (API + store)
- 2 documentation files
- 1 package.json update

**Modified**: 2 files
- Header component (added dashboard link)
- Root page (prepared for dashboard integration)

---

**Status**: ✅ Complete
**Version**: 1.0.0
**Date**: 2025-10-01
