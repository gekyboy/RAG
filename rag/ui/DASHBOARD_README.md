# RAG System Dashboard UI

A professional, responsive analytics and monitoring dashboard for the RAG system built with Next.js 14, TypeScript, and Tailwind CSS.

## Overview

The dashboard provides comprehensive monitoring and analytics capabilities for the RAG system, including:

- Real-time query analytics and performance metrics
- System health monitoring with resource usage
- Interactive document embedding visualizations
- Conversation browsing and analysis
- Configurable settings and preferences

## Architecture

### Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **State Management**: Zustand
- **Charts**: Recharts (time series), Plotly.js (3D visualizations)
- **Icons**: Lucide React
- **HTTP Client**: Axios
- **Real-time**: WebSocket

### Project Structure

```
rag/ui/
├── app/
│   ├── dashboard/
│   │   ├── layout.tsx              # Dashboard layout with sidebar
│   │   ├── analytics/page.tsx      # Analytics dashboard
│   │   ├── health/page.tsx         # System health monitoring
│   │   ├── viz/page.tsx            # Embedding visualizations
│   │   ├── conversations/page.tsx  # Conversation browser
│   │   └── settings/page.tsx       # Dashboard settings
│   ├── layout.tsx                  # Root layout
│   ├── page.tsx                    # Chat interface (home)
│   └── globals.css                 # Global styles
├── components/
│   ├── dashboard/
│   │   ├── MetricCard.tsx          # Metric display card
│   │   ├── LineChart.tsx           # Time series chart
│   │   ├── BarChart.tsx            # Bar chart component
│   │   ├── GaugeChart.tsx          # Circular gauge
│   │   ├── AlertPanel.tsx          # System alerts display
│   │   └── DataTable.tsx           # Sortable data table
│   ├── Header.tsx                  # App header
│   ├── ThemeToggle.tsx             # Dark/light theme toggle
│   └── ...                         # Chat components
├── lib/
│   ├── dashboard-api.ts            # Dashboard API client
│   ├── dashboard-store.ts          # Dashboard state management
│   ├── store.ts                    # Chat state management
│   └── utils.ts                    # Utility functions
└── package.json                    # Dependencies
```

## Features

### 1. Analytics Dashboard (`/dashboard/analytics`)

**Purpose**: Monitor query volume, performance, and quality metrics

**Key Features**:
- Real-time query volume tracking (line chart)
- Average latency over time
- Success rate monitoring
- RAGAS quality scores (faithfulness, relevance, context precision)
- Top queries table with performance stats
- Failed queries alert panel
- Configurable time ranges (1h, 6h, 24h, 7d, 30d)
- Auto-refresh every 30 seconds
- WebSocket real-time updates

**Metrics Displayed**:
- Total queries in time range
- Average latency (ms)
- Success rate (%)
- Average faithfulness score

**UI Description**:
The analytics page features a clean, card-based layout with metric cards at the top showing key KPIs with trend indicators. Below are interactive line charts showing query volume and latency over time. The RAGAS scores are displayed in a multi-line chart for easy comparison. A sortable table shows top queries with their statistics, and a color-coded alert panel displays recent failures.

### 2. System Health (`/dashboard/health`)

**Purpose**: Monitor system resources and service status

**Key Features**:
- Real-time system metrics (CPU, Memory, Disk, GPU)
- Circular gauge charts for resource usage
- Color-coded thresholds (green < 70%, yellow < 90%, red >= 90%)
- Ollama service status indicator
- System alerts panel
- Request rate and error rate metrics
- Resource history chart (last 20 data points)
- Auto-refresh every 5 seconds

**Metrics Displayed**:
- CPU usage (%)
- Memory usage (%)
- Disk usage (%)
- GPU usage (% - optional)
- Request rate (requests/second)
- Error rate (%)
- Average response time (ms)

**UI Description**:
The health page features a status card for the Ollama service with a pulsing indicator (green for healthy, red for unhealthy). Below are four metric cards showing request rate, error rate, response time, and uptime. Four circular gauge charts display resource usage with color-coded warnings. A line chart at the bottom tracks resource usage over time.

### 3. Embedding Visualizations (`/dashboard/viz`)

**Purpose**: Visualize document embeddings in 2D/3D space

**Key Features**:
- Interactive scatter plots (2D and 3D)
- Multiple dimensionality reduction methods (t-SNE, UMAP, PCA)
- Cluster coloring with legend
- Query point visualization (red diamond)
- Hover tooltips showing document text
- Download plot as PNG
- Dimension toggle (2D/3D)
- Optional query input to visualize query position

**Controls**:
- Method selector (t-SNE, UMAP, PCA)
- Dimension selector (2D, 3D)
- Query input field
- Refresh button
- Download button

**UI Description**:
The visualization page features a control panel at the top with method/dimension selectors and query input. The main area displays an interactive Plotly chart where users can zoom, pan, and rotate (3D). Each cluster is shown in a different color, with the query point (if provided) displayed as a red diamond. Below the chart are summary cards showing document count, cluster count, and method.

### 4. Conversation Browser (`/dashboard/conversations`)

**Purpose**: Browse and analyze chat conversation history

**Key Features**:
- Searchable conversation list
- Advanced filters (date range, rating, session ID)
- Conversation detail view with full message history
- Source display for each assistant response
- Feedback display (thumbs up/down, star ratings, comments)
- Export to CSV
- Pagination (20 conversations per page)

**Filters Available**:
- Start date
- End date
- Session ID
- Has rating (checkbox)

**UI Description**:
The conversations page uses a two-column layout. The left column shows a scrollable list of conversations with session IDs, first message preview, and creation date. Selected conversations highlight in accent color. The right column displays the full conversation with messages in alternating colors (user messages in blue tint, assistant in gray). Each message shows timestamp, content, sources (if applicable), and feedback. An export button allows downloading all conversations as CSV.

### 5. Settings (`/dashboard/settings`)

**Purpose**: Configure dashboard preferences

**Features**:
- API base URL configuration
- Auto-refresh interval (5-300 seconds)
- Default time range selection
- Max conversations to load
- Enable/disable WebSocket
- Enable/disable notifications
- Theme selection (light/dark/system)
- Save to localStorage
- Reset to defaults

**UI Description**:
The settings page presents a clean form with sections for API Configuration, Dashboard preferences, Features (toggles), and Appearance. Two buttons at the bottom allow saving changes or resetting to defaults.

### 6. Dashboard Layout

**Features**:
- Collapsible sidebar navigation
- Mobile-responsive (hamburger menu)
- Breadcrumb navigation in sidebar
- Active page highlighting
- Dark/light theme support
- Version display in sidebar footer

**Navigation Items**:
- Chat (home page)
- Analytics
- Visualizations
- System Health
- Conversations
- Settings

**UI Description**:
The dashboard layout features a left sidebar (64px collapsed, 256px expanded) with logo, navigation links with icons, and theme toggle at the bottom. On desktop, a chevron button toggles sidebar width. On mobile, a hamburger menu slides the sidebar in/out with a backdrop overlay. The main content area is scrollable and centered with padding.

## Reusable Components

### MetricCard

Displays a single metric with icon, value, trend, and subtitle.

**Props**:
- `title`: Metric name
- `value`: Current value (string or number)
- `icon`: Lucide icon component
- `trend`: Optional trend data (value, direction)
- `subtitle`: Additional context
- `valueColor`: Custom color for value

**Usage**:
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

Time series line chart with multiple series support.

**Props**:
- `data`: Array of data points
- `lines`: Array of line configurations (dataKey, name, color)
- `xAxisKey`: Key for x-axis values
- `height`: Chart height (default 300)
- `showGrid`: Show grid lines (default true)
- `showLegend`: Show legend (default true)

### BarChart

Horizontal or vertical bar chart.

**Props**:
- `data`: Array of data points
- `bars`: Array of bar configurations
- `xAxisKey`: Key for x-axis
- `height`: Chart height
- `layout`: 'horizontal' or 'vertical'

### GaugeChart

Circular progress gauge with color-coded thresholds.

**Props**:
- `value`: Current value (0-max)
- `max`: Maximum value (default 100)
- `label`: Gauge label
- `size`: Gauge size in pixels (default 120)
- `thresholds`: Warning and critical thresholds

### AlertPanel

Display system alerts with severity colors.

**Props**:
- `alerts`: Array of alert objects
- `onResolve`: Callback for resolving alerts
- `maxVisible`: Max alerts to show (default 5)

### DataTable

Sortable, filterable data table.

**Props**:
- `data`: Array of data objects
- `columns`: Column configurations (key, header, render, sortable, width)
- `keyField`: Unique key field
- `emptyMessage`: Message when no data

## API Integration

### Dashboard API Client (`lib/dashboard-api.ts`)

All dashboard API calls are centralized in this file with full TypeScript typing.

**Endpoints**:
- `GET /analytics/metrics?time_range={range}` - Analytics metrics
- `GET /analytics/top-queries?limit={n}` - Top queries
- `GET /analytics/failed-queries?limit={n}` - Failed queries
- `GET /monitoring/system` - System metrics
- `GET /monitoring/ollama` - Ollama health
- `GET /monitoring/alerts` - System alerts
- `GET /visualization/embeddings?method={method}&query={query}` - Embedding data
- `GET /conversations?limit={n}&offset={n}` - Conversations list
- `GET /conversations/{session_id}` - Single conversation
- `GET /conversations/export?format={csv|json}` - Export conversations

**WebSocket**:
- `WS /ws/dashboard` - Real-time updates

The `DashboardWebSocket` class handles automatic reconnection with exponential backoff.

### State Management (`lib/dashboard-store.ts`)

Zustand store managing all dashboard state:

**State Sections**:
- Analytics metrics and queries
- System health metrics and alerts
- Conversations list and filters
- WebSocket connection status
- Cache management with TTL

**Key Features**:
- Automatic cache invalidation
- WebSocket message handling
- Real-time metric updates
- Filter state persistence

## Styling

### Theme System

The dashboard uses CSS custom properties for theming:

```css
:root {
  --background: 0 0% 100%;
  --foreground: 222.2 84% 4.9%;
  --primary: 221.2 83.2% 53.3%;
  /* ... */
}

.dark {
  --background: 222.2 84% 4.9%;
  --foreground: 210 40% 98%;
  /* ... */
}
```

All components automatically adapt to theme changes.

### Responsive Design

- **Mobile (<768px)**: Sidebar hidden, hamburger menu, stacked cards
- **Tablet (768-1024px)**: Collapsed sidebar, 2-column grids
- **Desktop (>1024px)**: Full sidebar, 3-4 column grids

### Custom Animations

- Fade-in animations for new content
- Smooth transitions on hover states
- Loading spinners
- Pulsing status indicators
- Chart update animations

## Installation

```bash
cd rag/ui
npm install
```

**New Dependencies**:
- `recharts` - 2D charts
- `plotly.js` - 3D visualizations
- `react-plotly.js` - React wrapper for Plotly
- `@react-three/fiber` - 3D rendering (for future enhancements)
- `@react-three/drei` - 3D helpers
- `three` - 3D library

## Development

```bash
# Start dev server
npm run dev

# Open http://localhost:3000

# Build for production
npm run build

# Start production server
npm start
```

## Environment Variables

Create `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Integration with Backend

The dashboard expects the following backend endpoints to be available:

### Required Endpoints

1. **Analytics**:
   - `GET /analytics/metrics` - Time series metrics
   - `GET /analytics/top-queries` - Top query statistics
   - `GET /analytics/failed-queries` - Failed query logs

2. **Monitoring**:
   - `GET /monitoring/system` - System resource metrics
   - `GET /monitoring/ollama` - Ollama service health
   - `GET /monitoring/alerts` - Active system alerts

3. **Visualization**:
   - `GET /visualization/embeddings` - Document embedding coordinates

4. **Conversations**:
   - `GET /conversations` - Conversation list
   - `GET /conversations/{id}` - Conversation details
   - `GET /conversations/export` - Export conversations

5. **WebSocket**:
   - `WS /ws/dashboard` - Real-time updates

### Response Formats

All responses should follow the TypeScript interfaces defined in `lib/dashboard-api.ts`.

## Performance Considerations

### Optimizations

- Dynamic imports for heavy libraries (Plotly)
- Virtual scrolling for long conversation lists
- Debounced search inputs
- Memoized chart data transformations
- WebSocket connection pooling
- Automatic cache invalidation

### Best Practices

- Use `'use client'` only when necessary
- Leverage Next.js SSR for static content
- Implement error boundaries
- Add loading states for all async operations
- Use React.memo for expensive components

## Accessibility

- Semantic HTML throughout
- ARIA labels on interactive elements
- Keyboard navigation support
- High contrast mode support
- Focus indicators
- Screen reader friendly

## Future Enhancements

1. **Advanced Visualizations**:
   - 3D embedding explorer with React Three Fiber
   - Interactive cluster analysis
   - Query path visualization

2. **Analytics**:
   - Custom metric dashboards
   - Anomaly detection alerts
   - Performance regression tracking

3. **Conversations**:
   - Conversation replay
   - Bulk operations
   - Advanced search (regex, filters)

4. **Settings**:
   - Custom dashboard layouts
   - Widget configuration
   - Alert rules configuration

5. **Collaboration**:
   - Shared dashboards
   - Annotation system
   - Export to PDF/reports

## Troubleshooting

### WebSocket Connection Fails

- Check `NEXT_PUBLIC_API_URL` environment variable
- Ensure backend WebSocket endpoint is running
- Check browser console for connection errors

### Charts Not Rendering

- Verify data format matches TypeScript interfaces
- Check browser console for errors
- Ensure `plotly.js` loaded (check Network tab)

### Slow Performance

- Reduce auto-refresh intervals
- Limit data points in time series
- Enable WebSocket for real-time updates instead of polling

## Contributing

When adding new dashboard features:

1. Create TypeScript interfaces in `dashboard-api.ts`
2. Add API functions with error handling
3. Update Zustand store with new state
4. Create reusable components in `components/dashboard/`
5. Build page using existing components
6. Add responsive styles
7. Test dark/light themes
8. Update this README

## License

Part of the RAG System project.

---

**Dashboard Version**: 1.0.0
**Last Updated**: 2025-10-01
**Next.js Version**: 14.2.33
**React Version**: 18.3.1
