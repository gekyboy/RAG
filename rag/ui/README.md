# RAG Chat UI

A modern, ChatGPT-style chat interface for the RAG (Retrieval-Augmented Generation) system built with Next.js 14, TypeScript, and Tailwind CSS.

## Features

- **Modern Chat Interface**: Clean, ChatGPT-inspired design
- **Real-time Responses**: Instant question-answering with document retrieval
- **Source Citations**: Expandable cards showing retrieved documents with relevance scores
- **Dark/Light Mode**: Toggle between themes
- **Responsive Design**: Works on desktop, tablet, and mobile
- **Type-Safe**: Full TypeScript coverage
- **State Management**: Zustand for efficient state handling

## Prerequisites

- **Node.js**: 18.0 or higher
- **npm**: 9.0 or higher
- **FastAPI Backend**: Running on http://localhost:8000

## Quick Start

### 1. Install Dependencies

```bash
cd C:\eu\ragprojectovv\rag\ui
npm install
```

### 2. Configure Environment

The `.env.local` file is already configured with:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Modify if your backend runs on a different port.

### 3. Start the Backend

Ensure the FastAPI backend is running:

```bash
# In a separate terminal
cd C:\eu\ragprojectovv\rag
python -m rag.scripts.interactive_menu
```

Or start the API server directly (if available).

### 4. Start the UI

```bash
npm run dev
```

The UI will be available at **http://localhost:3000**

## Project Structure

```
ui/
├── app/                    # Next.js App Router
│   ├── layout.tsx         # Root layout with metadata
│   ├── page.tsx           # Main chat page
│   ├── globals.css        # Global styles (Tailwind + custom)
│   └── api/
│       └── chat/
│           └── route.ts   # API proxy to FastAPI backend
├── components/            # React components
│   ├── Header.tsx         # Top navigation with title and controls
│   ├── ThemeToggle.tsx    # Dark/light mode toggle
│   ├── ChatContainer.tsx  # Message list with scroll
│   ├── ChatMessage.tsx    # Individual message bubble
│   ├── ChatInput.tsx      # Input area with send button
│   └── SourceCard.tsx     # Collapsible source citation
├── lib/                   # Utilities and logic
│   ├── store.ts           # Zustand state management
│   ├── api.ts             # FastAPI client functions
│   └── utils.ts           # Helper functions
├── public/                # Static assets
├── package.json           # Dependencies
├── tsconfig.json          # TypeScript config
├── tailwind.config.ts     # Tailwind config
├── next.config.js         # Next.js config
├── .env.local             # Environment variables
└── README.md              # This file
```

## Component Overview

### Header
- Displays app title and logo
- Clear chat button
- Dark/light mode toggle

### ChatContainer
- Auto-scrolling message list
- Welcome screen when empty
- Typing indicator during loading

### ChatMessage
- User messages (right-aligned, blue)
- Assistant messages (left-aligned, gray)
- Timestamp and copy button
- Expandable source citations

### ChatInput
- Auto-growing textarea
- Send button (disabled during loading)
- Keyboard shortcuts (Enter to send, Shift+Enter for new line)
- Error notifications

### SourceCard
- Collapsible document cards
- Document ID and relevance score
- Full document content when expanded
- Metadata display

## API Integration

The UI connects to the FastAPI backend via:

1. **Next.js API Route** (`/app/api/chat/route.ts`):
   - Acts as a proxy to avoid CORS issues
   - Forwards requests to `http://localhost:8000/api/query`

2. **Client Functions** (`/lib/api.ts`):
   - `sendQuery(question)`: Send question to backend
   - `checkBackendHealth()`: Verify backend is running

### Request Format

```typescript
{
  "question": "What is the main topic?",
  "corpus_path": "data/enriched/corpus.enriched.jsonl",
  "top_k": 5
}
```

### Response Format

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

## State Management

Using **Zustand** for global state:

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

## Styling

- **Tailwind CSS**: Utility-first styling
- **CSS Variables**: Theme-aware colors
- **Custom Animations**:
  - Typing indicator (bouncing dots)
  - Message fade-in
  - Smooth transitions

### Theme Colors

**Light Mode:**
- Background: White
- Foreground: Dark gray
- Primary: Blue
- Muted: Light gray

**Dark Mode:**
- Background: Dark blue-gray
- Foreground: Light gray
- Primary: Bright blue
- Muted: Dark gray

## Development

### Scripts

```bash
npm run dev      # Start development server
npm run build    # Build for production
npm run start    # Start production server
npm run lint     # Run ESLint (if configured)
```

### Adding New Features

1. **New Component**: Add to `/components`
2. **New API Endpoint**: Add to `/app/api`
3. **State Update**: Modify `/lib/store.ts`
4. **Utility Function**: Add to `/lib/utils.ts`

## Troubleshooting

### Backend Connection Errors

**Error**: "Failed to connect to backend"

**Solutions**:
1. Verify backend is running: `curl http://localhost:8000/health`
2. Check `.env.local` has correct URL
3. Ensure no CORS issues (proxy should handle this)

### UI Not Loading

**Error**: "npm install" fails

**Solutions**:
1. Clear cache: `npm cache clean --force`
2. Delete `node_modules` and `package-lock.json`
3. Run `npm install` again

### Dark Mode Not Working

**Solution**:
- Clear browser cache
- Check `localStorage` is enabled
- Verify Tailwind config has `darkMode: 'class'`

## Browser Support

- Chrome/Edge: 90+
- Firefox: 88+
- Safari: 14+

## Performance

- **Initial Load**: ~500ms
- **Message Render**: <50ms
- **API Calls**: Depends on backend (typically 1-3s)

## Security

- No sensitive data in client-side code
- API proxy prevents direct backend exposure
- Environment variables for configuration

## Future Enhancements

- [ ] WebSocket support for streaming responses
- [ ] Message history persistence (localStorage)
- [ ] Multi-corpus selection
- [ ] Advanced search filters
- [ ] Export chat history
- [ ] Voice input
- [ ] Code syntax highlighting in responses

## License

Part of the RAG project. See main repository for license information.

## Support

For issues or questions:
1. Check this README
2. Review backend logs
3. Check browser console for errors
4. Verify API endpoint connectivity

---

**Built with Next.js 14, TypeScript, and Tailwind CSS**
