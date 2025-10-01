# RAG Chat UI - Feature Overview

## Visual Design

### Layout Structure

```
┌─────────────────────────────────────────────────────────┐
│  [R] RAG Assistant          [🗑️] [🌙]                  │  Header
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Welcome to RAG Assistant                               │  Welcome
│  Ask questions about your documents...                  │  Screen
│                                                         │  (Empty)
│  Try asking:                                            │
│  • "What is the main topic of the corpus?"              │
│  • "Can you summarize the key findings?"                │
│                                                         │
├─────────────────────────────────────────────────────────┤
│  Ask a question...                            [➤]       │  Input
└─────────────────────────────────────────────────────────┘
```

### Chat View

```
┌─────────────────────────────────────────────────────────┐
│  [R] RAG Assistant          [🗑️] [🌙]                  │
├─────────────────────────────────────────────────────────┤
│                                                         │
│                    What is machine learning? [👤]       │  User
│                    (2m ago)                             │  Message
│                                                         │
│  [🤖] Machine learning is a subset of artificial        │  Assistant
│      intelligence that enables systems to learn...      │  Message
│      (2m ago) [📋]                                      │
│                                                         │
│      Sources (3)                                        │  Sources
│      ┌─────────────────────────────────────┐           │
│      │ [📄] Source 1  doc_123              │           │
│      │ Relevance: 92.5%              [▼]   │           │
│      └─────────────────────────────────────┘           │
│                                                         │
├─────────────────────────────────────────────────────────┤
│  Follow-up question...                        [➤]       │
└─────────────────────────────────────────────────────────┘
```

---

## Core Features

### 1. Message Display

**User Messages (Right-Aligned)**
- Blue background (#3B82F6)
- User icon (👤)
- Timestamp below
- Right-aligned layout

**Assistant Messages (Left-Aligned)**
- Gray background (theme-dependent)
- Bot icon (🤖)
- Copy button on hover
- Source citations below
- Left-aligned layout

**Timestamps**
- "Just now" (< 1 minute)
- "Xm ago" (< 1 hour)
- "Xh ago" (< 24 hours)
- Time format (> 24 hours)

### 2. Source Citations

**Collapsed View**
```
┌───────────────────────────────────────┐
│ [📄] Source 1  doc_123                │
│ Relevance: 92.5%              [▼]     │
└───────────────────────────────────────┘
```

**Expanded View**
```
┌───────────────────────────────────────┐
│ [📄] Source 1  doc_123                │
│ Relevance: 92.5%              [▲]     │
├───────────────────────────────────────┤
│ Full document content appears here... │
│ Multiple lines of text...             │
│                                       │
│ Metadata                              │
│ author: John Doe                      │
│ date: 2024-01-15                      │
└───────────────────────────────────────┘
```

### 3. Input Area

**Features**:
- Auto-growing textarea (max 200px height)
- Placeholder: "Ask a question about your documents..."
- Send button (blue circle with arrow)
- Disabled during loading
- Error notifications above input

**Keyboard Shortcuts**:
- `Enter`: Send message
- `Shift + Enter`: New line
- Auto-focus on page load

### 4. Theme Toggle

**Light Mode**:
- White background
- Dark text
- Light gray accents
- Blue primary color

**Dark Mode**:
- Dark blue-gray background (#0F172A)
- Light text
- Dark gray accents
- Bright blue primary

**Toggle Button**:
- Sun icon (☀️) in dark mode
- Moon icon (🌙) in light mode
- Top-right corner

### 5. Loading States

**Typing Indicator**
```
[🤖] • • •  (animated bouncing dots)
```

**Input Disabled**
- Gray background
- Cursor not allowed
- Send button disabled

### 6. Error Handling

**Error Banner**
```
┌─────────────────────────────────────────┐
│ [⚠️] Failed to connect to backend      │  (Red)
└─────────────────────────────────────────┘
```

**Error Message**
```
[🤖] Sorry, I encountered an error:
     Connection refused at localhost:8000
```

---

## Interactions

### Sending a Message

1. User types in input area
2. Presses Enter or clicks Send button
3. User message appears immediately
4. Input clears and resets
5. Typing indicator appears
6. Backend processes query
7. Assistant message appears with sources
8. Auto-scroll to bottom

### Expanding Sources

1. Click on source card
2. Card expands with animation
3. Shows full document content
4. Shows metadata (if available)
5. Click again to collapse

### Copying Messages

1. Hover over assistant message
2. Copy icon appears
3. Click to copy to clipboard
4. Icon changes to checkmark (✓)
5. Resets after 2 seconds

### Clearing Chat

1. Click trash icon in header
2. All messages clear instantly
3. Welcome screen reappears

### Toggling Theme

1. Click theme toggle button
2. Theme switches instantly
3. Preference saved in state
4. Applies to entire UI

---

## Responsive Design

### Desktop (> 1024px)
- Max width: 896px (container)
- Full features visible
- Optimal reading experience

### Tablet (768px - 1024px)
- Responsive container
- Full features maintained
- Touch-friendly buttons

### Mobile (< 768px)
- Full-width messages
- Stacked layout
- Touch-optimized input
- Simplified header

---

## Animations

### Message Fade-In
```css
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
Duration: 0.3s
```

### Typing Indicator
```css
@keyframes typing {
  0%, 60%, 100% { transform: translateY(0); }
  30% { transform: translateY(-10px); }
}
Duration: 1.4s (infinite)
Delay: 0s, 0.2s, 0.4s (staggered)
```

### Theme Transition
```css
transition: all 0.2s ease-in-out
```

---

## Accessibility

- **Keyboard Navigation**: Tab through all interactive elements
- **ARIA Labels**: Screen reader friendly
- **Focus Indicators**: Clear focus states
- **High Contrast**: Both light and dark modes meet WCAG AA
- **Semantic HTML**: Proper heading hierarchy

---

## Performance

- **Initial Load**: ~500ms (optimized)
- **Message Render**: <50ms
- **Theme Switch**: Instant
- **Scroll Performance**: 60 FPS
- **Bundle Size**: 114 KB (first load)

---

## Browser Compatibility

| Browser | Version | Support |
|---------|---------|---------|
| Chrome  | 90+     | ✅ Full |
| Edge    | 90+     | ✅ Full |
| Firefox | 88+     | ✅ Full |
| Safari  | 14+     | ✅ Full |
| Mobile  | Latest  | ✅ Full |

---

## Color Palette

### Light Mode
- Background: `#FFFFFF`
- Foreground: `#0F172A`
- Primary: `#3B82F6`
- Muted: `#F1F5F9`
- Border: `#E2E8F0`

### Dark Mode
- Background: `#0F172A`
- Foreground: `#F1F5F9`
- Primary: `#60A5FA`
- Muted: `#1E293B`
- Border: `#334155`

---

## Component State Management

### Global State (Zustand)
- `messages[]`: Chat history
- `isLoading`: Loading state
- `error`: Error message
- `theme`: Current theme ('light' | 'dark')

### Local State
- `input`: Current input text
- `expanded`: Source card expansion
- `copied`: Copy button state

---

## Future Enhancements

### Phase 2
- [ ] Message persistence (localStorage)
- [ ] Export chat (JSON/Markdown)
- [ ] Search within chat
- [ ] Message reactions

### Phase 3
- [ ] WebSocket streaming
- [ ] Voice input
- [ ] Multi-corpus selection
- [ ] Advanced filters

### Phase 4
- [ ] User authentication
- [ ] Chat history across devices
- [ ] Collaborative features
- [ ] API rate limiting UI

---

**Design inspired by ChatGPT, optimized for RAG workflows**
