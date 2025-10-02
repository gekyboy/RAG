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

### Verification Protocol (MANDATORY)

**NEVER mark work as complete without verification.**

#### Before ANY Delivery

A task is complete ONLY when:

1. ✅ **Completeness Check**
   - All affected files modified? (not just the one with the error)
   - All related components updated? (if you fix retriever A, check B and C)
   - All edge cases covered?

2. ✅ **Testing Protocol**
   - Start the system (backend + frontend if applicable)
   - Execute the specific feature/fix
   - Run smoke tests on related functionality
   - Check logs for errors/warnings
   - Verify NO regressions

3. ✅ **Agent Handoff**
   - ALWAYS use verification-agent before delivery
   - verification-agent must test end-to-end
   - NO delivery without verification-agent approval
   - If verification fails, fix and re-verify

#### Testing Checklist for Fixes

```bash
# For retrieval/index fixes:
1. Clear cache: python clear_cache.py
2. Start backend: python start.py
3. Wait for embedding completion (100%)
4. Check logs for "✅ Index saved successfully"
5. Restart backend
6. Check logs for "✅ Loaded from cache in < 5s"
7. Make test query via API/UI
8. Verify results returned (no errors)
9. Check logs for NO "Index not built" errors

# For UI fixes:
1. Start full stack: python start.py
2. Open browser to http://localhost:3000
3. Test the specific feature/fix
4. Check browser console for errors
5. Test related features (regression check)
6. Verify NO console errors
```

#### When to Test
- **ALWAYS** after any code change
- **BEFORE** marking task as complete
- **BEFORE** delivering to user
- **AFTER** any fix (to verify the fix works)

#### When NOT to Deliver
- ❌ "I think this should work" → NOT ACCEPTABLE
- ❌ "The code looks correct" → NOT ACCEPTABLE
- ❌ "I fixed the error message" → NOT ACCEPTABLE
- ✅ "I tested it and here's the output" → ACCEPTABLE

#### Definition of "Done"

A task is complete ONLY when ALL of these are TRUE:

1. ✅ **Code written** (implementation)
2. ✅ **Tests passing** (verification)
3. ✅ **System running** (integration)
4. ✅ **Feature working** (acceptance)
5. ✅ **No regressions** (regression testing)
6. ✅ **Logs clean** (no errors/warnings)
7. ✅ **Agent verified** (verification-agent approval)
8. ✅ **Evidence provided** (logs, output, screenshots)
9. ✅ **Documentation updated** (README, QUICKSTART, code comments)
10. ✅ **Repository cleaned** (no temp files, organized structure)

**What "Done" is NOT:**
- ❌ "Code looks good" → NOT done
- ❌ "Tests should pass" → NOT done
- ❌ "I fixed the issue" → NOT done
- ❌ "No errors in my code" → NOT done
- ❌ "Code works but docs outdated" → NOT done
- ❌ "Feature complete but test files in root" → NOT done
- ❌ "Tested but no usage example in docs" → NOT done


**No evidence = No delivery**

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

❌ Delivering untested code
✅ Test before delivery, provide evidence

❌ Not using agents for parallel work
✅ Use agents as orchestrator, delegate tasks
```

## Documentation Maintenance (MANDATORY)

**Documentation is a First-Class Citizen**

### Principles

1. **Keep Documentation Updated**
   - Update docs IMMEDIATELY when changing functionality
   - Delete obsolete documentation files
   - Consolidate redundant documentation
   - Never let docs become stale

2. **One Source of Truth**
   - Avoid duplicate information across multiple files
   - Consolidate overlapping docs into comprehensive guides
   - Use references instead of duplication

3. **Clear Hierarchy**
   - **Root**: User-facing (README, QUICKSTART, CLAUDE)
   - **docs/**: Architecture, features, deployment
   - **Component**: Technical details (rag/*/README.md)

### Rule: "Document While You Build"

**NEVER defer documentation to later. Update immediately:**

- New endpoint? → Update README API section BEFORE marking complete
- New script? → Update QUICKSTART with usage BEFORE marking complete
- Config change? → Document rationale in comments + CLAUDE.md
- Design decision? → Add comment explaining WHY (not just WHAT)

**Implementation is NOT complete until docs are updated.**

### When to Update Documentation

**✅ Always document when:**
- Adding API endpoint → Update README API section
- Creating utility script → Update QUICKSTART with usage example
- Changing config schema → Update config docs + migration notes
- Making design decision → Comment explaining rationale
- Fixing non-obvious bug → Add comment explaining root cause
- Adding feature → Update user-facing docs (README/QUICKSTART)
- Changing model/prompt → Document in best practices or config comments

**❌ Never:**
- "I'll document later" → NO, document NOW
- "Code is self-documenting" → NO, add usage examples
- "User can read code" → NO, user needs high-level guide

### Documentation Cleanup Protocol

**Regularly check for:**
- ❌ Duplicate files (multiple READMEs covering same topic)
- ❌ Historical reports (move to docs/reports/ or delete)
- ❌ Obsolete implementation docs (delete if superseded)
- ❌ Outdated instructions (update or delete)
- ❌ Redundant quickstart guides (consolidate)

**When in doubt:**
- Is this still accurate? → Update or delete
- Is this duplicated elsewhere? → Consolidate
- Is this historical? → Archive to docs/reports/
- Is this user-facing? → Keep in root or update

### Documentation Files to Maintain

**Always keep updated:**
- `README.md` - Main project overview with Quick Start
- `QUICKSTART.md` - Detailed setup and usage guide
- `CLAUDE.md` - Development instructions for AI agents
- `rag/README.md` - Package overview
- `rag/ui/README.md` - UI comprehensive guide
- `docs/architecture.md` - System architecture

**Archive or delete:**
- Implementation reports → `docs/reports/`
- Historical completion reports → `docs/reports/`
- Obsolete deployment docs → `docs/deployment/[platform]/`
- Duplicate quickstarts → Consolidate into one
- Redundant feature docs → Merge into comprehensive guide

## Post-Implementation Cleanup Protocol (MANDATORY)

**BEFORE marking ANY task as complete, verify ALL of these:**

### Code Organization
- [ ] Test files in `tests/` (not root)
- [ ] Scripts in `rag/scripts/` or `tools/` (not root)
- [ ] Temp files deleted (`test_*.json`, `verify_*.py`, etc.)
- [ ] Config files in correct location (no duplicates in root)
- [ ] No orphaned implementation docs in root

### Documentation
- [ ] README.md updated with new features/APIs
- [ ] QUICKSTART.md updated with usage examples
- [ ] CLAUDE.md updated if development workflow changed
- [ ] Code comments added for non-obvious logic
- [ ] Design decisions documented (why, not just what)

### Verification
- [ ] Tests passing (pytest output shown)
- [ ] System running end-to-end (startup logs clean)
- [ ] verification-agent approved (VETO passed)
- [ ] Logs clean (no errors/warnings in production logs)
- [ ] No regressions (related features still work)

**NO DELIVERY without completing ALL checkboxes** ✋

**Example Cleanup Actions**:
```bash
# Move test files to proper location
mv test_*.json tests/fixtures/
mv verify_*.py tests/integration/

# Move utility scripts
mv query_*.py rag/scripts/

# Archive implementation docs
mv *_IMPLEMENTATION.md docs/reports/YYYY-MM-DD-*.md

# Delete temporary files
rm -f test_response.json viz_test.json nul

# Verify root is clean
ls -1 | grep -E '^(test|verify)' || echo "✓ Root clean"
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

### Agent Orchestration Protocol (MANDATORY)

**Your Role: Master Orchestrator (NOT Executor)**

#### Default Mode: Orchestrator

- Analyze the task
- Delegate to specialized agents
- Verify results
- Coordinate handoffs

**Exception**: Only execute directly if:
- User explicitly says "YOU do X" (not "do X")
- Task is trivial (< 30 seconds, single file, no testing needed)
- No agent available for the task

#### Agent Usage Matrix

| Task Type | Agent(s) to Use | Why |
|-----------|-----------------|-----|
| **Any code change** | Specialist → verification-agent | Separation of concerns + quality gate |
| **Retrieval fix/optimization** | rag-retrieval-agent → verification-agent | Retrieval expert, then verify |
| **Backend/pipeline work** | rag-backend-agent → verification-agent | Backend expert, then verify |
| **Testing/QA** | rag-qa-agent | Testing specialist |
| **Bug discovery** | rag-qa-agent (proactive) | Continuous monitoring |
| **Multiple parallel tasks** | Multiple agents in parallel | Maximize throughput |

#### Parallel Agent Execution

**Philosophy**: Maximize throughput by running independent tasks concurrently.

**ALWAYS use parallel agents when:**
- Tasks are independent (no data dependencies)
- Multiple components need changes (different files/modules)
- Implementation + Documentation can happen together
- Implementation + Tests can be prepared simultaneously
- Research + Implementation can run concurrently

**Decision Matrix**:

| Scenario | Parallelize? | Why | Example |
|----------|-------------|-----|---------|
| 2+ independent files | **YES** | Zero dependencies | Fix bug in file A + file B |
| Implementation + Docs | **YES** | Docs don't need code to start | Feature + README update |
| Implementation + Tests | **YES** | Test structure known upfront | Add endpoint + test suite |
| Fix + Verification | **NO** | Must fix before verify | Fix bug → then verify works |
| Multiple API endpoints | **YES** | Each endpoint independent | 3 CRUD endpoints in parallel |
| Research + Complex impl | **YES** | Research informs impl async | Research patterns + draft code |
| Sequential pipeline | **NO** | Steps depend on previous | Ingest → Enrich → Index (order matters) |

**Execution Patterns**:

**PATTERN 1: Investigation + Implementation**
```
Problem with unknown root cause? →
- Agent A: Analyze root cause (logs, code inspection)
- Agent B: Prepare Fix #1 (hypothesis A)
- Agent C: Prepare Fix #2 (hypothesis B)
→ Choose best fix based on analysis A
```

**PATTERN 2: Code + Docs + Tests in Parallel**
```
New feature request? →
- Agent A: Implement feature code
- Agent B: Draft documentation (README, QUICKSTART)
- Agent C: Prepare test structure/fixtures
→ Integrate all three when complete
```

**PATTERN 3: Multi-Component Fix**
```
Bug affects multiple components? →
- Agent A: Fix retriever component
- Agent B: Fix generation component
- Agent C: Update integration tests
→ Integrate + final E2E verification
```

**PATTERN 4: Research-Driven Implementation**
```
Implementation approach unclear? →
- Agent A: Research best practices/examples
- Agent B: Draft initial implementation
→ Refine implementation with insights from research
```

**Parallelization Metrics (Target)**:
- **Parallelization Rate**: >80% of parallelizable tasks executed in parallel
- **Wait Time**: <10% of total time spent waiting for dependencies
- **Integration Overhead**: <20% of time spent integrating parallel work
- **Rework Rate**: <5% of tasks requiring rework due to poor coordination

**Example - Correct Approach (3 Parallel Agents):**
```
Master: "We have a cache persistence bug"

Action: Launch 3 agents in PARALLEL:
1. rag-retrieval-agent: "Fix save/load for ALL retrievers"
2. rag-qa-agent: "Create test suite for cache persistence"
3. rag-backend-agent: "Document cache behavior in README"

Wait for all 3, then:
- Integrate fixes
- Run tests from agent 2
- Verify with verification-agent
- Deliver with updated docs
```

**Example - Wrong Approach (Sequential, No Agents):**
```
Master: Does fix himself (no agents)        ← Wrong: Not delegating
Master: Doesn't write tests                  ← Wrong: No testing
Master: Forgets to update docs               ← Wrong: No docs
Master: Delivers broken code                 ← Wrong: No verification
User: Finds bug ❌                           ← FAILURE
```

**When NOT to Parallelize**:
- Tasks have strict dependencies (A must complete before B starts)
- Integration cost > time saved (very tightly coupled changes)
- Single atomic change (one-line fix in one file)
- Already at optimal throughput (diminishing returns)

#### Agent Handoff Protocol

1. **Task Assignment**
   - Clear task description
   - Success criteria
   - Expected deliverables
   - Testing requirements

2. **Agent Execution**
   - Agent implements
   - Agent self-tests
   - Agent reports back with evidence

3. **Verification Gate**
   - verification-agent receives deliverable
   - Runs independent tests
   - VETO power if quality issues
   - Approves or sends back for fixes

4. **Delivery**
   - Master receives approved work
   - Master does final integration check
   - Master delivers to user with test evidence

**NEVER skip verification-agent for ANY code change.**

#### Proactive Bug Discovery

**Trigger**: After ANY implementation work
**Agent**: rag-qa-agent
**Task**: "Perform smoke test on [component] and report any issues"

**ALWAYS after a fix:**
1. Test the specific fix (did it work?)
2. Test related components (did I break something else?)
3. Test integration points (does it work end-to-end?)

**Bug Discovery Mindset**: Assume code is broken until proven working.
- New code? → Test it
- Fixed code? → Test the fix + related code
- Unchanged code? → Test it anyway (regressions happen)

**Don't wait for errors to appear. Go find them.**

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

**Version**: 5.1 | **Updated**: 2025-10-02 | **Focus**: Enhanced parallelization, documentation discipline, mandatory cleanup protocols
