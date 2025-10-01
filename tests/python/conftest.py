from __future__ import annotations

import sys
import json
import tempfile
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional

import pytest
import pytest_asyncio
from fastapi import FastAPI
import httpx

# Ensure repository root is on sys.path for imports (pytest can run from various cwd)
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Add rag package to path
_RAG_PATH = _REPO_ROOT / "rag"
if str(_RAG_PATH) not in sys.path:
    sys.path.insert(0, str(_RAG_PATH))

# Import core modules
from rag.core.config import load_config, PipelineConfig, OllamaConfig  # noqa: E402
from rag.core.ollama_client import OllamaClient  # noqa: E402
from rag.core.logger import get_logger  # noqa: E402
from rag.server.api import app as fastapi_app  # noqa: E402

logger = get_logger(__name__)

# ============================================================================
# Path Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Repository root directory."""
    return _REPO_ROOT


@pytest.fixture(scope="session")
def fixtures_dir(repo_root: Path) -> Path:
    """Test fixtures directory."""
    return repo_root / "tests" / "fixtures"


@pytest.fixture(scope="session")
def test_data_dir(tmp_path_factory) -> Path:
    """Temporary directory for test data."""
    return tmp_path_factory.mktemp("test_data")


# ============================================================================
# Configuration Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def test_config_path(repo_root: Path) -> Path:
    """Path to test configuration."""
    return repo_root / "rag" / "configs" / "evaluation.yaml"


@pytest.fixture(scope="session")
def test_config(test_config_path: Path) -> PipelineConfig:
    """Load test configuration."""
    return load_config(str(test_config_path))


@pytest.fixture
def ollama_config(test_config: PipelineConfig) -> OllamaConfig:
    """Ollama configuration for tests."""
    return test_config.ollama


@pytest.fixture
def minimal_config() -> PipelineConfig:
    """Minimal test configuration."""
    return PipelineConfig()


# ============================================================================
# Ollama Client Fixtures
# ============================================================================

@pytest.fixture
def ollama_client(ollama_config: OllamaConfig) -> OllamaClient:
    """Ollama client for tests."""
    client = OllamaClient(ollama_config)
    yield client
    client.close()


@pytest_asyncio.fixture
async def async_ollama_client(ollama_config: OllamaConfig) -> OllamaClient:
    """Async Ollama client for tests."""
    client = OllamaClient(ollama_config)
    yield client
    client.close()


@pytest.fixture
def mock_ollama_responses() -> Dict[str, Any]:
    """Mock responses for Ollama API."""
    return {
        "embeddings": {
            "embedding": [0.1] * 1024  # BGE-M3 dimension
        },
        "generate": {
            "response": "This is a test response from Ollama.",
            "done": True,
            "context": [1, 2, 3],
            "total_duration": 1000000000,
            "load_duration": 100000000,
            "prompt_eval_count": 10,
            "prompt_eval_duration": 200000000,
            "eval_count": 20,
            "eval_duration": 700000000
        }
    }


# ============================================================================
# Test Data Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def sample_corpus(fixtures_dir: Path) -> List[Dict[str, Any]]:
    """Load sample corpus for testing."""
    corpus_path = fixtures_dir / "sample_corpus.json"
    with open(corpus_path) as f:
        return json.load(f)


@pytest.fixture(scope="session")
def test_queries(fixtures_dir: Path) -> List[Dict[str, Any]]:
    """Load test queries."""
    queries_path = fixtures_dir / "test_queries.json"
    with open(queries_path) as f:
        return json.load(f)


@pytest.fixture
def sample_documents() -> List[Dict[str, Any]]:
    """Sample documents for quick tests."""
    return [
        {
            "id": "test_001",
            "content": "Python is a high-level programming language.",
            "metadata": {"source": "test", "category": "programming"}
        },
        {
            "id": "test_002",
            "content": "Machine learning is a subset of artificial intelligence.",
            "metadata": {"source": "test", "category": "ai"}
        },
        {
            "id": "test_003",
            "content": "RAG combines retrieval and generation for better answers.",
            "metadata": {"source": "test", "category": "rag"}
        }
    ]


@pytest.fixture
def sample_query() -> str:
    """Simple test query."""
    return "What is Python?"


@pytest.fixture
def sample_contexts() -> List[str]:
    """Sample context documents."""
    return [
        "Python is a high-level, interpreted programming language known for its simplicity.",
        "Python supports multiple programming paradigms including procedural, object-oriented, and functional programming.",
        "Python has a large standard library and active community."
    ]


# ============================================================================
# Benchmark Fixtures
# ============================================================================

@pytest.fixture
def benchmark_queries(test_queries: List[Dict[str, Any]]) -> List[str]:
    """Extract just query strings for benchmarks."""
    return [q["query"] for q in test_queries if q.get("type") != "out_of_scope"]


@pytest.fixture
def ground_truth_dataset(test_queries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Ground truth dataset for evaluation."""
    return [
        {
            "query": q["query"],
            "expected_answer": q.get("expected_answer"),
            "relevant_docs": q.get("relevant_docs", []),
            "difficulty": q.get("difficulty", "medium"),
            "type": q.get("type", "factual")
        }
        for q in test_queries
        if q.get("type") != "out_of_scope"
    ]


# ============================================================================
# FastAPI Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def app() -> FastAPI:
    """Provide the FastAPI application for ASGI tests."""
    return fastapi_app


@pytest_asyncio.fixture
async def async_client(app: FastAPI):
    """
    Async HTTPX client wired to the FastAPI ASGI app.
    Use this to perform requests without network I/O.
    """
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


# ============================================================================
# Database & Storage Fixtures
# ============================================================================

@pytest.fixture
def temp_corpus_file(test_data_dir: Path, sample_corpus: List[Dict[str, Any]]) -> Path:
    """Create temporary corpus file."""
    corpus_file = test_data_dir / "temp_corpus.jsonl"
    with open(corpus_file, "w") as f:
        for doc in sample_corpus:
            f.write(json.dumps(doc) + "\n")
    return corpus_file


@pytest.fixture
def temp_index_dir(test_data_dir: Path) -> Path:
    """Temporary directory for vector indices."""
    index_dir = test_data_dir / "indices"
    index_dir.mkdir(exist_ok=True)
    yield index_dir
    # Cleanup
    if index_dir.exists():
        shutil.rmtree(index_dir)


# ============================================================================
# Cleanup Fixtures
# ============================================================================

@pytest.fixture(autouse=True)
def cleanup_temp_files():
    """Cleanup temporary files after each test."""
    yield
    # Cleanup happens here after test completes


# ============================================================================
# Skip Conditions
# ============================================================================

@pytest.fixture(scope="session")
def ollama_available(ollama_config: OllamaConfig) -> bool:
    """Check if Ollama is available."""
    try:
        client = OllamaClient(ollama_config)
        # Try a simple request
        import httpx
        response = httpx.get(f"{ollama_config.host}/api/tags", timeout=5.0)
        client.close()
        return response.status_code == 200
    except Exception as e:
        logger.warning(f"Ollama not available: {e}")
        return False


def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "performance: Performance tests")
    config.addinivalue_line("markers", "regression: Regression tests")
    config.addinivalue_line("markers", "slow: Slow tests")
    config.addinivalue_line("markers", "requires_ollama: Tests requiring Ollama")


def pytest_collection_modifyitems(config, items):
    """Modify test collection."""
    # Skip tests requiring Ollama if not available
    skip_ollama = pytest.mark.skip(reason="Ollama not available")

    for item in items:
        if "requires_ollama" in item.keywords:
            # Check if Ollama is available
            try:
                ollama_config = OllamaConfig()
                import httpx
                response = httpx.get(f"{ollama_config.host}/api/tags", timeout=5.0)
                if response.status_code != 200:
                    item.add_marker(skip_ollama)
            except Exception:
                item.add_marker(skip_ollama)
