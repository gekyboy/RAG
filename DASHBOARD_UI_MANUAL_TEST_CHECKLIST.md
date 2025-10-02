# Dashboard UI Manual Test Checklist

## Testing Prerequisites
- Backend running: http://localhost:8000
- Frontend running: http://localhost:3000
- Browser: Chrome/Edge with DevTools

## Test 1: Visualization Dashboard
**URL:** http://localhost:3000/dashboard/viz

### Visual Checks
- [ ] Page loads without crashes
- [ ] No TypeErrors in console
- [ ] Plotly chart renders (scatter plot)
- [ ] Method selector visible (tsne/umap/pca)
- [ ] Dimension selector visible (2D/3D)
- [ ] Info panel shows document count (not NaN)
- [ ] Loading states work properly

### Interaction Tests
- [ ] Change method (tsne → umap → pca)
- [ ] Change dimension (2D ↔ 3D)
- [ ] Hover over points (tooltips appear)
- [ ] No crashes when switching methods
- [ ] No crashes when switching dimensions

### Console Checks
- [ ] No "Cannot read properties of undefined" errors
- [ ] No TypeErrors
- [ ] Network tab shows 200 OK for /api/viz/projection
- [ ] Response body matches format: {documents: [...], clusters: N, method: "tsne"}

## Test 2: Analytics Dashboard
**URL:** http://localhost:3000/dashboard/analytics

### Visual Checks
- [ ] Page loads without crashes
- [ ] Metric cards render (4 cards visible)
- [ ] Charts render (Query Volume, Latency, RAGAS Scores)
- [ ] Time range selector works
- [ ] Top queries table renders
- [ ] No NaN values displayed

### Data Validation
- [ ] Query Volume shows values (or "No data yet")
- [ ] Avg Latency shows values (or "N/A" if null)
- [ ] Success Rate shows values (or "N/A" if null)
- [ ] RAGAS scores chart renders (or empty state)
- [ ] Top queries table shows data or "No data"

### Interaction Tests
- [ ] Change time range (1h/6h/24h/7d/30d)
- [ ] Charts update on time range change
- [ ] No crashes when switching time ranges
- [ ] Metric cards update properly

### Console Checks
- [ ] No TypeErrors
- [ ] No "Cannot read properties of undefined" errors
- [ ] Network tab shows 200 OK for /api/dashboard/analytics
- [ ] Response body has all required fields:
  - query_volume: {timestamps: [], values: [], label: "..."}
  - avg_latency: {timestamps: [], values: [], label: "..."} or null
  - success_rate: {timestamps: [], values: [], label: "..."} or null
  - ragas_scores: {faithfulness: {...}, relevance: {...}, context_precision: {...}}

## Test 3: Health Dashboard
**URL:** http://localhost:3000/dashboard/health

### Visual Checks
- [ ] Page loads without crashes
- [ ] System metrics display
- [ ] Ollama status shows (connected/disconnected)
- [ ] Resource gauges render
- [ ] No errors in console

## Test 4: Conversations Dashboard
**URL:** http://localhost:3000/dashboard/conversations

### Visual Checks
- [ ] Page loads without crashes
- [ ] Shows "No conversations found" or conversation list
- [ ] No crashes on empty data
- [ ] Table renders properly if data exists

## Test 5: Edge Cases

### Empty Database
**Setup:** Delete logs/analytics.db, restart backend

- [ ] Analytics dashboard shows "No data yet" gracefully
- [ ] No crashes
- [ ] Shows empty states instead of errors
- [ ] Console has NO TypeErrors

### Network Errors
**Setup:** Stop backend while frontend is open

- [ ] Dashboards show error messages (not crash)
- [ ] Error boundaries catch failures
- [ ] User sees "Failed to fetch" or similar
- [ ] Console may show network errors (acceptable)
- [ ] NO "Cannot read properties of undefined" errors

### Null/Undefined Data
**Setup:** Normal operation (API may return null for some fields)

- [ ] avg_latency null → shows "N/A"
- [ ] success_rate null → shows "N/A"
- [ ] Empty arrays → show empty charts (not crash)
- [ ] Missing fields → graceful degradation

## Browser Console Requirements

### MUST NOT see:
- ❌ TypeError: Cannot read properties of undefined (reading 'X')
- ❌ TypeError: Cannot read property 'X' of undefined
- ❌ Unhandled promise rejection
- ❌ Failed to compile (frontend build errors)

### Acceptable:
- ⚠️ Network errors (if backend is down)
- ⚠️ Warning about missing data
- ⚠️ Info messages

## Network Tab Requirements

### API Endpoints
All should return 200 OK:
- POST /api/viz/projection
- GET /api/dashboard/analytics?time_range=24h
- GET /api/dashboard/health
- GET /api/conversations

### Response Format Validation

**Visualization API:**
```json
{
  "documents": [
    {
      "id": "0",
      "coords": [-3.82, -18.12],
      "text": "...",
      "metadata": {},
      "cluster": 0
    }
  ],
  "clusters": 1,
  "method": "tsne"
}
```

**Analytics API:**
```json
{
  "query_volume": {
    "timestamps": [...],
    "values": [...],
    "label": "Query Volume"
  },
  "avg_latency": {
    "timestamps": [...],
    "values": [...],
    "label": "Avg Latency (ms)"
  } or null,
  "success_rate": {
    "timestamps": [...],
    "values": [...],
    "label": "Success Rate (%)"
  } or null,
  "ragas_scores": {
    "faithfulness": {...},
    "relevance": {...},
    "context_precision": {...}
  }
}
```

## Test Results Template

### Test Run: [DATE]

**Backend:**
- Version: [commit hash]
- Status: ✅ Running / ❌ Down
- Logs: [any relevant startup messages]

**Frontend:**
- Version: [commit hash]
- Status: ✅ Running / ❌ Down
- Build: ✅ Success / ❌ Failed

**Test Results:**

| Dashboard | Load | Render | Interaction | Console | Network | Result |
|-----------|------|--------|-------------|---------|---------|--------|
| Viz       | ✅   | ✅     | ✅          | ✅      | ✅      | PASS   |
| Analytics | ✅   | ✅     | ✅          | ✅      | ✅      | PASS   |
| Health    | ✅   | ✅     | ✅          | ✅      | ✅      | PASS   |
| Conv      | ✅   | ✅     | ✅          | ✅      | ✅      | PASS   |

**Edge Cases:**
- Empty DB: ✅ PASS
- Network Error: ✅ PASS
- Null Data: ✅ PASS

**Overall:** ✅ APPROVED / ❌ REJECTED

**Evidence:**
- Screenshots: [attach]
- Console logs: [attach]
- Network traces: [attach]
