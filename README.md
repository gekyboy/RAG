# RAG System - Retrieval-Augmented Generation

Modern, production-ready RAG (Retrieval-Augmented Generation) system with Clean Architecture, FastAPI backend, and ChatGPT-style UI.

## 🎯 Features

- ✅ **Clean Architecture** - Modular, maintainable, testable codebase
- ✅ **KISS Principle** - Simple, explicit design (no magic)
- ✅ **Hybrid Retrieval** - TF-IDF + BM25 + Embedding with RRF fusion
- ✅ **Local LLM** - Powered by Ollama (privacy-first, no API costs)
- ✅ **Modern UI** - ChatGPT-style interface with Next.js 14
- ✅ **FastAPI Backend** - REST + WebSocket APIs with streaming
- ✅ **Docker Ready** - One-command deployment with docker-compose
- ✅ **Cross-Platform** - Works on Windows, Linux, macOS

---

## 📁 Project Structure

```
ragprojectovv/
├── rag/                          # 🎯 Main RAG Package
│   ├── rag/                     # Core Python package
│   │   ├── core/               # Config, logger, Ollama client, exceptions
│   │   ├── retrieval/          # TF-IDF, BM25, Embedding, Hybrid retrievers
│   │   ├── generation/         # Prompt builder, LLM generator, validator
│   │   ├── enrichment/         # NER, graph builder, metadata enricher
│   │   ├── pipeline/           # Enrichment, indexing, query pipelines
│   │   ├── server/             # FastAPI REST + WebSocket APIs
│   │   ├── vectorstores/       # Base classes for vector stores
│   │   └── chat/               # Base classes for chat sessions
│   │
│   ├── ui/                      # Next.js 14 ChatGPT-style UI
│   │   ├── app/                # Next.js App Router
│   │   ├── components/         # React components
│   │   └── lib/                # API client, state management
│   │
│   ├── scripts/                 # CLI tools
│   │   ├── interactive_menu.py # Interactive wizard
│   │   ├── query_rag.py        # Direct query CLI
│   │   └── enrich_corpus.py    # Corpus enrichment
│   │
│   ├── configs/                 # YAML configurations
│   ├── tests/                   # Test suite
│   ├── examples/                # Usage examples
│   ├── Dockerfile               # Backend container
│   ├── docker-compose.yml       # Multi-service deployment
│   └── setup.py                 # Package installation
│
├── data/                        # Data storage
│   ├── corpus/                 # Original documents (.jsonl)
│   ├── enriched/               # Enriched corpus with metadata
│   └── indices/                # Vector indices
│
├── benchmark/                   # Performance benchmarks
├── tests/                       # Integration tests
├── docs/                        # Documentation
│   ├── governance/             # Multi-agent system docs
│   └── migration/              # Migration guides
│
├── .claude/                     # Agent configurations
├── start.py                     # Unified service manager (start backend + frontend)
├── clear_cache.py               # Cache management utility
├── CLAUDE.md                    # Development guide for Claude Code
├── QUICKSTART.md                # Quick reference guide
└── README.md                    # This file
```

---

## ⚡ Quick Start

### 🚀 Fastest Way: One-Command Launch

```bash
# Clone the repository
git clone <repository-url>
cd ragprojectovv

# Start everything (backend + frontend)
python start.py
```

**First run:** Builds embeddings cache (~90s for 712 documents)
**Subsequent runs:** Loads from cache in 2-5 seconds! ⚡

**Access:**
- 💬 **Chat UI**: http://localhost:3000
- 📊 **Dashboard**: http://localhost:3000/dashboard/analytics
- 🔌 **API Docs**: http://localhost:8000/docs

**Stop:** Press `Ctrl+C` - kills all processes automatically (no zombies!)

---

### One-Time Setup (First Time Only)

```bash
# Run automated setup (does everything!)
python setup.py
```

**What it does:**
- ✅ Checks Python 3.11+
- ✅ Detects CUDA/GPU and installs appropriate dependencies
- ✅ Creates directory structure
- ✅ Installs all Python dependencies (CPU or GPU optimized)
- ✅ Checks/guides Ollama installation
- ✅ Pulls required models (bge-m3, llama3.2:3b)
- ✅ Verifies installation
- ✅ Shows next steps with environment info

### Prerequisites

The setup script will check and guide you, but you need:

- **Python 3.11+** - [Download](https://www.python.org/downloads/)
- **Ollama** - [Download](https://ollama.com/download)
  - Windows: Download installer
  - macOS: Download .dmg
  - Linux: `curl -fsSL https://ollama.com/install.sh | sh`

### 🎮 GPU/CUDA Support

**setup.py automatically detects your environment** and installs the correct dependencies:

#### ✅ CUDA GPU Detected
- Installs `faiss-gpu` for hardware-accelerated vector search
- **Up to 10x faster** retrieval on large corpora
- Requires NVIDIA GPU with CUDA 11.x or 12.x

#### 💻 CPU-Only Mode (Default)
- Installs `faiss-cpu` (works everywhere)
- No GPU required
- Slightly slower but fully functional

**To verify GPU support after setup:**
```bash
nvidia-smi  # Should show your GPU
python -c "import faiss; print('GPU support:', faiss.get_num_gpus() > 0)"
```

**Re-run setup.py after installing CUDA** to get GPU acceleration:
```bash
# Install CUDA, then:
python setup.py
```

### Manual Installation (Alternative)

<details>
<summary>Click to expand manual installation steps</summary>

#### Option 1: Native Installation

```bash
# 1. Install RAG package
cd rag
pip install -e .

# 2. Pull Ollama models
ollama pull bge-m3:latest                    # Embedding model (1.2 GB)
ollama pull llama3.2:3b-instruct-q4_K_M     # Generation model (2 GB)

# 3. Install UI dependencies
cd ui
npm install
cd ../..

# 4. Start everything from project root
python start.py
```

**Access**:
- Chat UI: http://localhost:3000
- Dashboard: http://localhost:3000/dashboard/analytics
- Backend API: http://localhost:8000/docs

**See** `QUICKSTART.md` for advanced options (--rebuild, --clear-cache, etc.)

#### Option 2: Docker Deployment (Production)

```bash
cd rag

# Start all services (backend + ollama)
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

**Access**:
- Backend API: http://localhost:8000/docs
- Ollama: http://localhost:11434

**Documentation**: See `docs/deployment/docker/` for detailed Docker guides.

</details>

---

## 🎮 Usage

### Interactive Menu (Easiest)

```bash
cd rag
python -m rag.scripts.interactive_menu
```

Interactive wizard for:
- Enriching corpus
- Building indices
- Querying RAG system

### Direct Query (Programmatic)

```bash
cd rag
python -m rag.scripts.query_rag \
  --corpus ../data/corpus.quality.jsonl \
  --question "What is the luminosity limit for visual inspection?"
```

### Python API

```python
from rag.core.config import load_config
from rag.pipeline import QueryPipeline

# Load configuration
config = load_config("configs/default.yaml")

# Create pipeline
pipeline = QueryPipeline(config)

# Query
result = pipeline.run("What is machine learning?")

print(f"Answer: {result['answer']}")
print(f"Sources: {len(result['contexts'])} documents")
```

### 🗄️ Database Query Tool

Interactively query conversation history stored in SQLite:

```bash
python rag/scripts/query_conversations.py
```

**Features**:
- View recent conversations with RAGAS metrics
- Search by session ID
- Get statistics (avg faithfulness, latency, error rates)
- Keyword search across questions/answers
- Export conversations to JSON
- Execute custom SQL queries

**Database Location**: `logs/analytics.db`

### REST API

```bash
# Health check
curl http://localhost:8000/health

# Query RAG
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the luminosity limit?", "top_k": 5}'

# Get conversations history
curl http://localhost:8000/api/analytics/conversations?limit=10&hasRating=true

# Get specific conversation by session ID
curl http://localhost:8000/api/analytics/conversations/abc123

# Filter conversations by date range
curl "http://localhost:8000/api/analytics/conversations?startDate=2025-01-01&endDate=2025-01-31"
```

**API Parameters**:
- `limit` (int, default 50): Max conversations to return
- `offset` (int, default 0): Pagination offset
- `startDate` (ISO string): Filter by start date
- `endDate` (ISO string): Filter by end date
- `hasRating` (bool): Filter by feedback presence
- `sessionId` (string): Filter by specific session

### WebSocket Streaming

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/chat');

ws.onopen = () => {
  ws.send(JSON.stringify({
    question: "Explain machine learning",
    corpus_path: "data/corpus.quality.jsonl"
  }));
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(data);  // Streaming tokens
};
```

---

## 🔧 Configuration

### YAML Config Files

**Location**: `rag/configs/`

- **`default.yaml`** - Balanced speed/quality
- **`fast.yaml`** - Speed-optimized
- **`quality.yaml`** - Quality-optimized

### Key Settings

```yaml
ollama:
  host: http://localhost:11434
  embedding_model: bge-m3:latest
  generation_model: llama3:8b

retrieval:
  top_k: 5
  weights:
    tfidf: 0.3      # Lexical
    bm25: 0.3       # Probabilistic
    embedding: 0.4  # Semantic

generation:
  prompt:
    template: detailed  # concise | detailed | technical
  llm:
    temperature: 0.1
    max_tokens: 500
```

---

## 🧪 Testing

```bash
cd rag

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=rag --cov-report=html

# Run specific tests
pytest tests/unit/test_config.py -v
```

---

## 📚 Documentation

### For Users:
- **[QUICKSTART.md](rag/QUICKSTART.md)** - Step-by-step tutorial
- **[UI README](rag/ui/README.md)** - UI setup and features
- **[Server README](rag/rag/server/README.md)** - API documentation

### For Developers:
- **[CLAUDE.md](CLAUDE.md)** - Development guide for Claude Code
- **[MIGRATION.md](MIGRATION.md)** - Migration notes
- **[Architecture](docs/architecture.md)** - System design

### For DevOps:
- **[Docker Deployment](rag/DOCKER_DEPLOYMENT.md)** - Production deployment
- **[Docker Quickstart](rag/DOCKER_QUICKSTART.md)** - Fast reference

---

## 🏗️ Architecture

```
┌─────────────┐
│     UI      │  Next.js 14 (ChatGPT-style)
└──────┬──────┘
       │ HTTP/WebSocket
┌──────▼──────┐
│  FastAPI    │  REST + WebSocket APIs
└──────┬──────┘
       │
┌──────▼──────┐
│  Pipeline   │  Query orchestration
└──────┬──────┘
       │
    ┌──┴───┬───────┬──────────┐
    │      │       │          │
┌───▼──┐ ┌─▼─┐  ┌──▼───┐  ┌──▼──┐
│Retri-│ │Gen│  │Enrich│  │Chat │
│eval  │ │   │  │      │  │     │
└───┬──┘ └─┬─┘  └──┬───┘  └──┬──┘
    │      │       │         │
┌───▼──────▼───────▼─────────▼──┐
│          Core Layer           │
│  (Config, Logger, Ollama)     │
└──────────────┬─────────────────┘
               │
        ┌──────▼──────┐
        │   Ollama    │  Local LLM
        └─────────────┘
```

---

## 🚀 Deployment

### Production Checklist

- [ ] Ollama models downloaded
- [ ] Corpus indexed
- [ ] Environment variables configured
- [ ] CORS settings updated
- [ ] Logs directory exists
- [ ] Health checks passing

### Environment Variables

**Backend** (`.env`):
```bash
OLLAMA_HOST=http://localhost:11434
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=info
```

**UI** (`.env.local`):
```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Docker Production

```bash
cd rag

# Build and start
docker-compose up -d

# Scale backend (if needed)
docker-compose up -d --scale backend=3

# Health check
curl http://localhost:8000/health
```

---

## 🤝 Contributing

This is a Clean Architecture RAG system following KISS principles. When contributing:

1. **Read** `CLAUDE.md` for development guidelines
2. **Extend** `BaseRetriever`, `BaseEnricher` for new components
3. **Use** existing `OllamaClient` (never create new HTTP clients)
4. **Configure** via YAML (never hardcode)
5. **Test** thoroughly before submitting

---

## 📝 License

MIT License - see LICENSE file for details

---

## 🙏 Acknowledgments

- **Ollama** for local LLM infrastructure
- **FastAPI** for modern Python APIs
- **Next.js** for React framework
- **Anthropic Claude** for development assistance

---

**Version**: 1.0.0
**Last Updated**: 2025-09-30
**Status**: ✅ Production Ready
