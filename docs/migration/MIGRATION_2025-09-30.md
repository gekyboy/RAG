# Migration Guide - Repository Cleanup 2025-09-30

## Overview

Complete repository reorganization from legacy multi-implementation chaos to clean, unified RAG architecture.

## What Changed

### ✅ New Structure
```
ragprojectovv/
├── .claude/agents/          # 7 RAG-specialized agents (not trading)
├── rag/                     # UNIFIED RAG package (from rag_clean/)
│   ├── core/               # Config, logger, Ollama client
│   ├── enrichment/         # NER, graph, metadata
│   ├── retrieval/          # TF-IDF, BM25, embedding, hybrid
│   ├── generation/         # Prompt, LLM, validator
│   ├── pipeline/           # Orchestration
│   ├── vectorstores/       # Base interfaces
│   └── chat/               # Base interfaces
├── docs/governance/        # Multi-agent coordination
├── configs/                # YAML configs
├── data/                   # Corpus, enriched, indices
├── benchmark/              # Unified benchmark suite
├── tests/                  # Test suite (to be expanded)
├── CLAUDE.md               # Updated with RAG best practices
├── setup.py               # Package installation
└── requirements.txt        # Dependencies
```

### ❌ Removed (500+ files)
- **Legacy Python**: chat_rag*.py, run_rag_optimized.py, extract_paths.py, patch_configs.py
- **Batch files**: All *.bat files (15+)
- **Legacy implementations**: rag_local/, nuovorag/, old rag/
- **Apps/UI**: apps/, packages/ (no UI in this version)
- **Obsolete tests**: bench/, bench_opt/, ingest_test/, retrieval_test/, schema_test/
- **Results**: chat_results/, reports/, results_llama/, results_optimized/
- **Tools**: tools/, templates/
- **IDE**: .cursor/, Cursor/, .pytest_cache/
- **Docs**: ~10 obsolete MD files

## Breaking Changes

### File Paths
```diff
- chat_rag.py                     → rag/scripts/query_rag.py
- run_rag_optimized.py            → rag/pipeline/query_pipeline.py
- *.bat files                     → python -m rag.scripts.*
- rag_local/rag/                  → rag/ (consolidated)
- tools/                          → rag/scripts/
```

### Entry Points
```diff
- python chat_rag.py              → python -m rag.scripts.query_rag
- ottimizza_rag.bat               → python -m rag.scripts.interactive_menu
- run_rag_optimized.py            → from rag.pipeline import QueryPipeline
```

### Imports
```diff
- from rag_local.rag.core         → from rag.core
- from tools.enhanced_ner         → from rag.enrichment
- from tools.enhanced_retrieval   → from rag.retrieval
```

## Migration Steps

### For Users

1. **Update virtual environment**:
   ```bash
   cd rag
   pip install -e .
   ```

2. **Update scripts**:
   ```bash
   # Old
   python chat_rag.py

   # New
   python -m rag.scripts.interactive_menu
   ```

3. **Update config paths**:
   ```bash
   # Old
   configs/config.fast.yaml

   # New
   rag/configs/fast.yaml
   ```

### For Developers

1. **Update imports**:
   ```python
   # Old
   from rag_local.rag.core.config import load_config

   # New
   from rag.core.config import load_config
   ```

2. **Use new CLI**:
   ```bash
   rag-query --corpus data/enriched/corpus.jsonl --question "..."
   rag-enrich --input data/corpus/raw.jsonl --output data/enriched/enriched.jsonl
   rag-menu  # Interactive wizard
   ```

3. **Follow CLAUDE.md**:
   - ALWAYS use OllamaClient from core
   - ALWAYS extend BaseRetriever for new retrievers
   - NEVER hardcode configs
   - NEVER create .bat files

## Agent System

### New Agents (7 RAG-specialized)
1. **rag-backend-agent**: Core, pipeline, Ollama integration
2. **rag-enrichment-agent**: NER, graph, metadata
3. **rag-retrieval-agent**: Retrieval optimization
4. **rag-generation-agent**: Prompt engineering, LLM
5. **rag-qa-agent**: Testing, validation, monitoring
6. **verification-agent**: Final quality gatekeeper
7. **rag-devops-agent**: Environment, Ollama, deployment

### Removed Agents
- trading-agent, frontend-agent, datascience-agent, security-agent (not applicable)

## Rollback

If needed, restore previous state:
```bash
git checkout backup/pre-cleanup-2025-09-30
```

## Testing

```bash
cd rag
pytest tests/ -v
```

_Note: Test suite minimal, to be expanded by agents_

## Support

- Check `CLAUDE.md` for development guidelines
- See `rag/README.md` for usage instructions
- Review `rag/QUICKSTART.md` for step-by-step guide
- Check `docs/governance/` for multi-agent system

---

**Migration Date**: 2025-09-30
**Backup Branch**: `backup/pre-cleanup-2025-09-30`
**Files Removed**: 500+
**Files Added**: 100+
**Net Change**: Much cleaner repository 🎉
