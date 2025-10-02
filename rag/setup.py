from setuptools import setup, find_packages

setup(
    name="rag",
    version="1.0.0",
    description="RAG System with Clean Architecture",
    author="RAG Team",
    packages=find_packages(),
    install_requires=[
        # Core
        "pydantic>=2.6.0",
        "pyyaml>=6.0",
        "httpx>=0.27.0",
        "requests>=2.31.0",

        # Retrieval & Vector Stores
        "scikit-learn>=1.3.0",
        "rank-bm25>=0.2.0",
        "numpy>=1.26.0",
        "scipy>=1.11.0",
        "faiss-cpu>=1.7.4",  # CPU-only by default, use extras for GPU
        "chromadb>=0.4.0",
        "qdrant-client>=1.7.0",

        # Enrichment
        "networkx>=3.0",

        # Server
        "fastapi>=0.110.0",
        "uvicorn[standard]>=0.23.0",
        "python-multipart>=0.0.9",

        # PDF Processing
        "pymupdf>=1.23.0",

        # Utilities
        "tqdm>=4.66.0",
        "rich>=13.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=8.2.0",
            "pytest-asyncio>=0.23.0",
            "pytest-cov>=5.0.0",
            "black>=24.0.0",
            "isort>=5.13.0",
            "flake8>=7.0.0",
            "mypy>=1.8.0",
        ],
        "gpu": [
            "faiss-gpu>=1.7.4",  # Replaces faiss-cpu for GPU support
        ],
        "ml": [
            "torch>=2.3.0",
            "sentence-transformers>=3.0.0",
        ],
        "monitoring": [
            "psutil>=5.9.0",
            "pynvml>=11.5.0",  # GPU monitoring
        ],
    },
    python_requires=">=3.11",
    entry_points={
        "console_scripts": [
            "rag-query=rag.scripts.query_rag:main",
            "rag-enrich=rag.scripts.enrich_corpus:main",
            "rag-menu=rag.scripts.interactive_menu:main",
        ],
    },
)
