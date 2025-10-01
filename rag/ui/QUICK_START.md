# RAG Chat UI - Quick Start

## 🚀 Get Started in 3 Steps

### Step 1: Install Dependencies (First Time Only)

```bash
cd C:\eu\ragprojectovv\rag\ui
npm install
```

**Wait**: ~30 seconds for 181 packages to install

---

### Step 2: Start the Backend

**Open a new terminal**:

```bash
cd C:\eu\ragprojectovv\rag
python -m rag.scripts.interactive_menu
```

**Verify**: Backend should be running at http://localhost:8000

---

### Step 3: Start the UI

**In your original terminal**:

```bash
npm run dev
```

**Access**: Open http://localhost:3000 in your browser

---

## ✅ You're Ready!

You should see:
- Welcome screen: "Welcome to RAG Assistant"
- Input box at bottom: "Ask a question about your documents..."
- Theme toggle (sun/moon icon) in top right

### Try It Out

1. Type a question like: **"What is the main topic of the corpus?"**
2. Press **Enter** or click the **Send** button
3. Watch the assistant respond with citations!

---

## 🎨 UI Features

| Feature | How to Use |
|---------|------------|
| **Send Message** | Type and press Enter |
| **View Sources** | Click on source cards to expand |
| **Copy Message** | Hover over assistant message, click copy icon |
| **Clear Chat** | Click trash icon in header |
| **Dark Mode** | Click sun/moon icon in header |
| **New Line** | Shift + Enter in input |

---

## 🔧 Troubleshooting

### Backend Won't Connect?

```bash
# Check if backend is running
curl http://localhost:8000/health

# If not, start it
cd C:\eu\ragprojectovv\rag
python -m rag.scripts.interactive_menu
```

### UI Won't Start?

```bash
# Clear and reinstall
cd C:\eu\ragprojectovv\rag\ui
rm -rf node_modules .next
npm install
npm run dev
```

### Port 3000 Already in Use?

```bash
# Use a different port
PORT=3001 npm run dev
```

---

## 📚 Documentation

| File | What's Inside |
|------|---------------|
| `README.md` | Complete user documentation |
| `SETUP_GUIDE.md` | Detailed setup instructions |
| `UI_FEATURES.md` | Visual feature overview |
| `IMPLEMENTATION_SUMMARY.md` | Technical implementation details |
| `package-scripts.md` | NPM commands reference |

---

## 🎯 Next Steps

1. **Explore**: Try different questions
2. **Customize**: Edit theme in `tailwind.config.ts`
3. **Extend**: Add new components in `/components`
4. **Deploy**: Use Vercel, Docker, or static export

---

## 💡 Tips

- **Keyboard Shortcuts**: Enter to send, Shift+Enter for new line
- **Auto-Scroll**: Messages automatically scroll to bottom
- **Responsive**: Works great on mobile too!
- **Copy Friendly**: Click copy icon on any assistant message

---

## 🎪 Demo Workflow

```
1. User types: "What is machine learning?"
   ↓
2. Message appears on right (blue bubble)
   ↓
3. Typing indicator shows (three dots)
   ↓
4. Assistant responds on left (gray bubble)
   ↓
5. Sources appear below (expandable cards)
   ↓
6. Click source to see full document
   ↓
7. Hover to copy message
   ↓
8. Continue conversation!
```

---

## 🌟 That's It!

You now have a professional ChatGPT-style interface for your RAG system.

**Happy chatting!** 🤖💬

---

**Need Help?**
- Check browser console (F12) for errors
- Verify backend logs
- Review documentation in `/ui` folder
