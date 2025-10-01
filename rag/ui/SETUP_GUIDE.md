# RAG Chat UI - Setup Guide

## Quick Start (3 Steps)

### Step 1: Install Dependencies

```bash
cd C:\eu\ragprojectovv\rag\ui
npm install
```

### Step 2: Start FastAPI Backend

In a separate terminal:

```bash
cd C:\eu\ragprojectovv\rag
python -m rag.scripts.interactive_menu
```

Make sure the backend is accessible at `http://localhost:8000`

### Step 3: Start Next.js UI

```bash
npm run dev
```

Open your browser at **http://localhost:3000**

---

## What You'll See

### Welcome Screen
- Clean interface with RAG Assistant logo
- Suggested questions to get started
- Dark/light mode toggle in header

### Chat Features
- **Ask Questions**: Type in the input at the bottom
- **View Answers**: AI responses with source citations
- **Expand Sources**: Click on source cards to see full document content
- **Copy Messages**: Hover over assistant messages to copy
- **Clear Chat**: Click trash icon in header
- **Switch Theme**: Click sun/moon icon in header

---

## Configuration

### Backend URL

Edit `.env.local` if your backend runs on a different port:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Corpus Path

By default, queries use `data/enriched/corpus.enriched.jsonl`. To change this, modify `/app/api/chat/route.ts`:

```typescript
corpus_path: corpus_path || 'data/enriched/YOUR_CORPUS.jsonl',
```

---

## Troubleshooting

### Issue: "Failed to connect to backend"

**Solution**:
1. Verify backend is running: Open `http://localhost:8000/docs` in browser
2. Check backend health: `curl http://localhost:8000/health`
3. Check console for CORS errors

### Issue: "npm install" fails

**Solution**:
```bash
npm cache clean --force
rm -rf node_modules package-lock.json
npm install
```

### Issue: Port 3000 already in use

**Solution**:
```bash
# Use a different port
PORT=3001 npm run dev
```

---

## Development Workflow

### 1. Making Changes

- **Components**: Edit files in `/components`
- **Styling**: Modify `/app/globals.css` or Tailwind classes
- **API Logic**: Update `/lib/api.ts`
- **State Management**: Modify `/lib/store.ts`

### 2. Testing Changes

```bash
npm run dev
```

Changes will hot-reload automatically.

### 3. Building for Production

```bash
npm run build
npm run start
```

---

## File Structure Reference

```
ui/
├── app/                      # Next.js App Router
│   ├── layout.tsx           # Root layout (metadata, providers)
│   ├── page.tsx             # Main chat page
│   ├── globals.css          # Global styles
│   └── api/chat/route.ts    # API proxy endpoint
│
├── components/              # React components
│   ├── Header.tsx           # Top bar (title, theme toggle, clear)
│   ├── ThemeToggle.tsx      # Dark/light mode button
│   ├── ChatContainer.tsx    # Message list with auto-scroll
│   ├── ChatMessage.tsx      # Message bubble (user/assistant)
│   ├── ChatInput.tsx        # Input area with send button
│   └── SourceCard.tsx       # Collapsible source citation
│
├── lib/                     # Core utilities
│   ├── store.ts             # Zustand state (messages, theme, etc.)
│   ├── api.ts               # FastAPI client (sendQuery, etc.)
│   └── utils.ts             # Helper functions
│
├── public/                  # Static assets
├── .env.local               # Environment variables
├── package.json             # Dependencies
├── tailwind.config.ts       # Tailwind configuration
├── tsconfig.json            # TypeScript configuration
└── README.md                # Full documentation
```

---

## Features Implemented

- [x] ChatGPT-style interface
- [x] User/assistant message bubbles
- [x] Source citations with expand/collapse
- [x] Dark/light mode toggle
- [x] Auto-scrolling chat
- [x] Typing indicator during loading
- [x] Copy message button
- [x] Error handling with notifications
- [x] Responsive design (mobile-friendly)
- [x] Keyboard shortcuts (Enter to send)
- [x] Auto-growing input textarea
- [x] Clear chat functionality
- [x] Timestamp display
- [x] Relevance scores for sources

---

## Next Steps

1. **Customize Styling**: Edit colors in `tailwind.config.ts`
2. **Add More Features**:
   - Message history persistence
   - Export chat functionality
   - Advanced filters
3. **Deploy**: Use Vercel, Netlify, or Docker

---

## Support

For issues:
1. Check browser console (F12)
2. Check backend logs
3. Verify API connectivity: `curl http://localhost:8000/health`

---

**Built with Next.js 14, TypeScript, Tailwind CSS, and Zustand**
