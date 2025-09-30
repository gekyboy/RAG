# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Quick Start

### Essential Commands

```bash
# Run interactive RAG menu (primary entry point)
python -m rag.scripts.interactive_menu

# Query RAG directly
python -m rag.scripts.query_rag --corpus data/enriched/corpus.enriched.jsonl --question "Your question here"

# Enrich corpus
python -m rag.scripts.enrich_corpus --input data/corpus/corpus.quality.jsonl --output data/enriched/corpus.enriched.jsonl

# Testing
pytest tests/ -v                               # All tests
pytest tests/unit/ -v                          # Unit tests only
pytest tests/integration/ -v                   # Integration tests
pytest --cov=rag --cov-report=html tests/     # With coverage

# Code Quality
black rag/ tests/                              # Format code
isort rag/ tests/                              # Sort imports
flake8 rag/ tests/                             # Linting
mypy rag/                                      # Type checking

# Development Setup
cd rag_clean
pip install -e .                               # Install package in editable mode
```

### Dependencies
- **Python**: 3.11 or higher
- **Ollama**: Running on http://localhost:11434
- **Required Models**:
  ```bash
  ollama pull bge-m3:latest          # Embedding model
  ollama pull llama3:8b              # Generation model
  ```

## Architecture Overview

The system follows **Clean Architecture** with **KISS Principle**:

```
External World → Pipeline → Components → Core
                    ↑           ↑         ↑
                Orchestration  Logic  Foundation
```

### Core Layers

1. **Core Layer** (`rag/core/`)
   - Pure foundational logic, minimal dependencies
   - `config.py`: Pydantic configuration management
   - `logger.py`: Centralized logging
   - `ollama_client.py`: HTTP client with retry/pooling
   - `exceptions.py`: Custom exception hierarchy

2. **Component Layers** (`rag/enrichment/`, `rag/retrieval/`, `rag/generation/`)
   - **Enrichment**: NER extraction, graph building, metadata enhancement
   - **Retrieval**: TF-IDF, BM25, embedding, hybrid retrieval
   - **Generation**: Prompt building, LLM generation, response validation

3. **Pipeline Layer** (`rag/pipeline/`)
   - Orchestrates components for use cases
   - `EnrichmentPipeline`: Corpus → Enriched corpus
   - `IndexingPipeline`: Corpus → Retriever indices
   - `QueryPipeline`: Query → Answer with sources

4. **Scripts Layer** (`rag/scripts/`)
   - CLI tools for user interaction
   - `interactive_menu.py`: Wizard interface
   - `query_rag.py`: Direct query CLI
   - `enrich_corpus.py`: Batch enrichment CLI

5. **Vector Stores** (`rag/vectorstores/`)
   - Base interfaces for future ChromaDB/FAISS/Qdrant integration

6. **Chat** (`rag/chat/`)
   - Base interfaces for future session management

### Dependency Rule
**All dependencies point inward toward core**. The core layer has zero external dependencies (except standard library and Pydantic).

## Critical Paths & Rules

### Primary Entry Point
```bash
# ONLY use this entry point for RAG system
python -m rag.scripts.interactive_menu

# OR for direct queries
python -m rag.scripts.query_rag --corpus <path> --question "..."
```

### Key Files & Components

| Component | Location | Purpose |
|-----------|----------|---------|
| **Config** | `rag/core/config.py` | ALWAYS use for configuration (NEVER hardcode) |
| **Ollama Client** | `rag/core/ollama_client.py` | ALWAYS use for HTTP calls (NEVER create new clients) |
| **Base Retriever** | `rag/retrieval/base.py` | ALWAYS extend for new retrievers |
| **Hybrid Retriever** | `rag/retrieval/hybrid_retriever.py` | PRIMARY retriever (RRF fusion) |
| **Query Pipeline** | `rag/pipeline/query_pipeline.py` | END-TO-END orchestration |
| **Prompt Builder** | `rag/generation/prompt_builder.py` | CENTRALIZED prompt templates |
| **Configs** | `configs/*.yaml` | NEVER hardcode - use YAML configs |

### Forbidden Paths (Obsolete/Wrong)

| Path | Reason | Use Instead |
|------|--------|-------------|
| `chat_rag*.py` | Obsolete | `rag/scripts/query_rag.py` |
| `run_rag_optimized.py` | Obsolete | `rag/pipeline/query_pipeline.py` |
| `rag_local/` | Old implementation | `rag/` (from rag_clean/) |
| `tools/` | Old scripts | `rag/scripts/` |
| `*.bat` files | Not cross-platform | Python scripts |
| `apps/` | No server/UI | Use CLI |

### Critical Rules

**ALWAYS:**
- Use `rag/` package (from rag_clean/) as source of truth
- Extend `BaseRetriever` for new retrieval methods
- Use `OllamaClient` from core (never duplicate HTTP logic)
- Use YAML configurations from `configs/`
- Import from centralized modules (no code duplication)
- Read files before editing them
- Run tests and show REAL output
- Use Pydantic models for data validation
- Type hint everything

**NEVER:**
- Create .bat files (use Python for cross-platform compatibility)
- Hardcode Ollama endpoints or model names
- Duplicate HTTP client code
- Bypass configuration system
- Create separate RAG implementations
- Fake test results or hide failures
- Break existing tests
- Import from obsolete paths

## Development Workflow

### Testing Protocol

```bash
# MANDATORY: Run tests FIRST before claiming completion
pytest tests/ -v

# Show real output, fix ALL failures before proceeding
pytest --cov=rag --cov-report=term-missing tests/

# Specific test suites
pytest tests/unit/test_ner.py -v
pytest tests/unit/test_retrieval.py -v
pytest tests/unit/test_config.py -v
```

**Testing Rules:**
1. Run tests FIRST
2. Report REAL results (never fake success)
3. Fix ALL failures before proceeding
4. Show output to user
5. Maintain 80%+ test coverage

### Using Core Configuration

**Config System** - All settings via YAML:
```python
from rag.core.config import load_config

# Load configuration
config = load_config("configs/default.yaml")

# Access settings
embedding_model = config.ollama.embedding_model
top_k = config.retrieval.top_k
temperature = config.generation.llm.temperature

# NEVER hardcode:
# embedding_model = "bge-m3:latest"  # ❌ Wrong
```

### Using Ollama Client

**OllamaClient** - Centralized HTTP client:
```python
from rag.core.ollama_client import OllamaClient
from rag.core.config import load_config

config = load_config("configs/default.yaml")
client = OllamaClient(config.ollama)

# Embeddings
embeddings = await client.embeddings(
    model="bge-m3:latest",
    texts=["text1", "text2"]
)

# Generation
response = await client.generate(
    model="llama3:8b",
    prompt="Your prompt here",
    temperature=0.1
)

# NEVER create raw requests.post() or httpx calls
```

### Extending Base Classes

**BaseRetriever** - For new retrieval methods:
```python
from rag.retrieval.base import BaseRetriever
from typing import List, Dict, Any

class NewRetriever(BaseRetriever):  # ✅ Correct
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        # Initialize your retriever

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Implement retrieval logic"""
        # Your implementation
        return results

# ❌ Wrong - not extending BaseRetriever:
class AnotherRetriever:
    pass
```

### Configuration Pattern

```python
# ❌ Wrong - hardcoding
top_k = 5
embedding_model = "bge-m3:latest"

# ✅ Correct - use YAML config
from rag.core.config import load_config
config = load_config('configs/default.yaml')
top_k = config.retrieval.top_k
embedding_model = config.ollama.embedding_model
```

## Common Mistakes → Correct Approach

```yaml
❌ Creating new RAG script files
✅ Use rag/scripts/ or extend existing

❌ Hardcoding Ollama endpoints
✅ Use config.ollama.host

❌ Duplicating HTTP client code
✅ Use OllamaClient from core

❌ Creating .bat files
✅ Use Python cross-platform scripts

❌ Claiming tests pass when failing
✅ Show real output, fix issues first

❌ Not type hinting
✅ Add type hints everywhere

❌ Importing from old paths (rag_local/, tools/)
✅ Import from rag/ package

❌ Bypassing BaseRetriever
✅ Extend base classes

❌ Modifying files without reading first
✅ Always read files before editing
```

## Multi-Agent System (Optional Context)

The codebase uses a **multi-agent development system** with specialized agents for different domains.

### Agent Structure
```
Claude/CTO (Master Orchestrator)
├── Verification-Agent     → Quality gatekeeper (FINAL_APPROVAL)
├── RAG-Backend-Agent      → Core, Pipeline, Ollama integration
├── RAG-Enrichment-Agent   → NER, Graph, Metadata
├── RAG-Retrieval-Agent    → Retrieval optimization
├── RAG-Generation-Agent   → Prompt engineering, LLM tuning
├── RAG-QA-Agent           → Testing, Validation, Monitoring
└── RAG-DevOps-Agent       → Ollama setup, Deployment
```

### Agent Locations
- **Configurations**: `.claude/agents/[agent-name].md`
- **Diaries**: `docs/governance/diary/[agent-name]/diary.md` (max 400 lines)
- **Open Tickets**: `docs/governance/tickets/aperti/`
- **Closed Tickets**: `docs/governance/tickets/chiusi/`

### Ticket Format
```
[YYYY-MM-DD]-[AGENT]-[NUMBER]-[PRIORITY].md
Priority: CRITICAL|HIGH|MEDIUM|LOW
Status: OPEN|IN_PROGRESS|BLOCKED|TESTING|CLOSED
```

### When to Use Agents
- **Verification**: ALWAYS after ANY implementation claim (mandatory verification protocol)
- **Backend**: Core modules, pipelines, Ollama integration
- **Enrichment**: NER, graph building, metadata enhancement
- **Retrieval**: Retriever optimization, hybrid search tuning
- **Generation**: Prompt engineering, LLM response improvements
- **QA**: Test execution, validation, continuous monitoring
- **DevOps**: Environment setup, Ollama configuration, deployment

### Verification Protocol
**CRITICAL**: Nothing is complete without `verification-agent` approval
1. Implementation by specialist agent
2. Self-test with evidence
3. Submit to verification-agent
4. Pass verification checklist
5. Get VERIFIED stamp
6. ONLY THEN mark complete

**No exceptions** - unverified work is rejected immediately.

## Project Structure Quick Reference

```
ragprojectovv/
├── rag/                    # Main package (Clean Architecture)
│   ├── core/              # Config, logger, Ollama client, exceptions
│   ├── enrichment/        # NER, graph builder, metadata enricher
│   ├── retrieval/         # TF-IDF, BM25, embedding, hybrid
│   ├── generation/        # Prompt builder, LLM generator, validator
│   ├── pipeline/          # Enrichment, indexing, query pipelines
│   ├── vectorstores/      # Base classes for vector stores
│   ├── chat/              # Base classes for chat sessions
│   └── scripts/           # CLI tools (menu, query, enrich)
├── tests/                  # Test suite
│   ├── unit/              # Unit tests (80% of tests)
│   ├── integration/       # Integration tests (20%)
│   └── conftest.py        # Shared fixtures
├── configs/                # YAML configurations
│   ├── default.yaml       # Balanced config
│   ├── fast.yaml          # Speed-optimized
│   └── quality.yaml       # Quality-optimized
├── data/                   # Data directories
│   ├── corpus/            # Original documents
│   ├── enriched/          # Enriched corpus
│   └── indices/           # Vector indices
├── docs/                   # Documentation
│   ├── architecture.md    # System architecture
│   ├── governance/        # Agent diaries and tickets
│   └── migration/         # Migration documentation
├── benchmark/              # Benchmark suite
├── examples/               # Usage examples
├── setup.py                # Package setup
├── requirements.txt        # Dependencies
├── pytest.ini              # Test configuration
└── README.md               # User documentation
```

## Design Patterns

### Strategy Pattern
Interchangeable retrievers/enrichers with common interface.

### Template Method Pattern
`BaseRetriever`, `BaseEnricher` define structure, subclasses implement specifics.

### Builder Pattern
`PromptBuilder` constructs prompts step-by-step.

### Facade Pattern
Pipeline classes provide simple interface to complex subsystems.

### Dependency Injection
Config and clients passed explicitly, no globals.

## Performance Requirements

- **Ollama Calls**: Async with retry and connection pooling
- **Retrieval**: < 1s for top-k=10
- **Generation**: Streaming support for long responses
- **Memory**: Monitor with large corpus (> 10k documents)
- **Test Coverage**: Maintain 80%+ coverage

## Configuration Schema

### OllamaConfig
```yaml
ollama:
  host: http://localhost:11434
  timeout: 30
  max_retries: 3
  embedding_model: bge-m3:latest
  generation_model: llama3:8b
```

### RetrievalConfig
```yaml
retrieval:
  top_k: 5
  weights:
    tfidf: 0.3
    bm25: 0.3
    embedding: 0.4
  fusion_method: rrf  # Reciprocal Rank Fusion
```

### GenerationConfig
```yaml
generation:
  prompt:
    template: detailed  # concise|detailed|technical
    include_citations: true
    max_context_length: 2000
  llm:
    temperature: 0.1
    max_tokens: 500
    top_p: 0.9
  validation:
    enabled: true
    max_retries: 2
```

## Reference Documentation

For detailed information:
- **[README.md](README.md)**: User-facing overview
- **[QUICKSTART.md](rag_clean/QUICKSTART.md)**: Step-by-step guide
- **[docs/architecture.md](rag_clean/docs/architecture.md)**: Detailed architecture
- **[PROJECT_SUMMARY.md](rag_clean/PROJECT_SUMMARY.md)**: Project summary

---

**Philosophy**: "The smartest solution is often the simplest one. Before adding ANY new code, ask: 'Can I just use an existing component?' If yes, DO THAT AND STOP. Over-engineering simple problems is not intelligence, it's complexity disguised as sophistication."

**Version**: 5.0 | **Updated**: 2025-09-30 | **Focus**: Clean RAG architecture with KISS principles
