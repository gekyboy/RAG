from setuptools import setup, find_packages

setup(
    name="rag",
    version="1.0.0",
    description="RAG System with Clean Architecture",
    author="Your Name",
    packages=find_packages(),
    install_requires=[
        "pydantic>=2.0.0",
        "pyyaml>=6.0",
        "httpx>=0.24.0",
        "scikit-learn>=1.3.0",
        "rank-bm25>=0.2.0",
        "networkx>=3.0",
        "numpy>=1.24.0",
    ],
    python_requires=">=3.11",
    entry_points={
        "console_scripts": [
            "rag-query=rag.scripts.query_rag:main",
            "rag-enrich=rag.scripts.enrich_corpus:main",
            "rag-menu=rag.scripts.interactive_menu:main",
        ],
    },
)
