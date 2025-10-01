# Dashboard UI - Quick Start Guide

## Installation

### 1. Install Dependencies

```bash
cd rag/ui
npm install
```

This will install all required dependencies including:
- `recharts` - For 2D charts
- `plotly.js` & `react-plotly.js` - For 3D visualizations
- `@react-three/fiber` & `@react-three/drei` - For future 3D enhancements
- `three` - 3D rendering library

### 2. Configure Environment

Create `.env.local` in the `rag/ui` directory:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 3. Start Development Server

```bash
npm run dev
```

The UI will be available at http://localhost:3000

## Dashboard Pages

### Chat Interface (Home)
**URL**: http://localhost:3000
- Existing ChatGPT-style interface
- "Dashboard" button in header to access analytics

### Analytics Dashboard
**URL**: http://localhost:3000/dashboard/analytics
- Query volume charts
- Performance metrics (latency, success rate)
- RAGAS quality scores
- Top queries table
- Failed queries panel

### System Health
**URL**: http://localhost:3000/dashboard/health
- CPU, Memory, Disk, GPU gauges
- Ollama service status
- System alerts
- Resource history chart
- Auto-refresh every 5 seconds

### Visualizations
**URL**: http://localhost:3000/dashboard/viz
- 2D/3D document embedding plots
- Multiple methods: t-SNE, UMAP, PCA
- Interactive zoom/pan/rotate
- Query point visualization
- Cluster coloring

### Conversations
**URL**: http://localhost:3000/dashboard/conversations
- Browse all conversations
- Search and filter capabilities
- View full conversation history
- See sources and feedback
- Export to CSV

### Settings
**URL**: http://localhost:3000/dashboard/settings
- Configure API URL
- Set refresh intervals
- Enable/disable WebSocket
- Theme preferences

## Backend Requirements

The dashboard expects these endpoints to be available:

### Analytics Endpoints
```
GET /analytics/metrics?time_range=24h
GET /analytics/top-queries?limit=10
GET /analytics/failed-queries?limit=20
```

### Monitoring Endpoints
```
GET /monitoring/system
GET /monitoring/ollama
GET /monitoring/alerts
```

### Visualization Endpoints
```
GET /visualization/embeddings?method=tsne&query=optional
```

### Conversation Endpoints
```
GET /conversations?limit=20&offset=0
GET /conversations/{session_id}
GET /conversations/export?format=csv
```

### WebSocket Endpoint
```
WS /ws/dashboard
```

## Testing the Dashboard

### 1. Test Navigation
- Click "Dashboard" button in header
- Navigate between dashboard pages using sidebar
- Verify active page highlighting
- Test mobile menu (resize browser)

### 2. Test Theme Toggle
- Click theme toggle in sidebar
- Verify all components update correctly
- Check charts render properly in both themes

### 3. Test Responsive Design
- Resize browser to mobile width (< 768px)
- Verify hamburger menu appears
- Check card stacking
- Test sidebar collapse/expand

### 4. Test Charts
- Wait for data to load
- Hover over chart points
- Verify tooltips appear
- Check legend interactions

### 5. Test Real-time Updates
- Keep dashboard open
- Verify auto-refresh indicators
- Check WebSocket connection status
- Observe metric updates

## Common Issues & Solutions

### Issue: Charts not rendering
**Solution**:
- Check browser console for errors
- Verify data format matches TypeScript interfaces
- Ensure `plotly.js` loaded (check Network tab)

### Issue: WebSocket connection fails
**Solution**:
- Verify `NEXT_PUBLIC_API_URL` in `.env.local`
- Check backend WebSocket endpoint is running
- Look for CORS issues in browser console

### Issue: Sidebar not collapsing on mobile
**Solution**:
- Clear browser cache
- Check responsive breakpoints in `tailwind.config.ts`
- Verify no CSS conflicts

### Issue: Dark theme not working
**Solution**:
- Check `globals.css` has theme variables
- Verify theme toggle updates localStorage
- Ensure `dark` class added to `<html>` element

## Building for Production

```bash
# Build optimized production bundle
npm run build

# Start production server
npm start
```

The production build will:
- Optimize assets
- Minify JavaScript/CSS
- Generate static pages where possible
- Enable React production mode

## Deployment Checklist

- [ ] Install all dependencies
- [ ] Configure environment variables
- [ ] Test all dashboard pages
- [ ] Verify theme switching
- [ ] Check responsive design
- [ ] Test API integration
- [ ] Enable WebSocket connection
- [ ] Build production bundle
- [ ] Test production build locally
- [ ] Deploy to hosting platform
- [ ] Configure CORS on backend
- [ ] Test deployed dashboard

## Next Steps

See `DASHBOARD_README.md` for:
- Detailed feature documentation
- Component API reference
- Customization guide
- Performance optimization tips
- Architecture details

---

**Quick Start Version**: 1.0.0
**Last Updated**: 2025-10-01
**Next.js Version**: 14.2.33
