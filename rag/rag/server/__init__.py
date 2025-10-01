"""
FastAPI Server for RAG System.

Provides REST and WebSocket APIs for querying the RAG pipeline.
"""

from .api import app
from .models import QueryRequest, QueryResponse, HealthResponse

__all__ = ["app", "QueryRequest", "QueryResponse", "HealthResponse"]
