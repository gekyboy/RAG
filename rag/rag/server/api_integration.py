"""
API integration code for new core infrastructure components.

This file demonstrates how to integrate:
- Correlation ID tracking
- Conversation logging to SQLite
- Session management for multi-turn conversations
- Cache for query results

To integrate: Add these imports and methods to api.py
"""

import time
from typing import Optional
from fastapi import Request

from ..core.logging_system import get_current_correlation_id, log_conversation
from ..core.log_storage import get_log_storage
from ..core.cache import get_query_cache, generate_cache_key
from ..core.session import get_session_manager


async def enhanced_query_rag(request: Request, query_request):
    """
    Enhanced query_rag endpoint with full infrastructure integration.

    Features:
    - Correlation ID tracking (from middleware)
    - Query result caching
    - Conversation logging to SQLite
    - Session management
    """
    # Get correlation ID from request state (set by middleware)
    correlation_id = getattr(request.state, 'correlation_id', None)

    # Check cache first
    cache = get_query_cache()
    cache_key = generate_cache_key(
        query_request.question,
        query_request.top_k,
        query_request.temperature
    )

    cached_result = cache.get(cache_key)
    if cached_result:
        # Add cache hit metadata
        cached_result["metadata"]["from_cache"] = True
        return cached_result

    # Track execution time
    start_time = time.time()

    # Execute pipeline (existing code)
    # result = pipeline.run(query_request.question)
    # ... existing query logic ...

    # Example result structure
    result = {
        "question": query_request.question,
        "answer": "Generated answer here...",
        "contexts": [],  # Retrieved contexts
        "metadata": {
            "num_contexts": 5,
            "was_regenerated": False,
            "regeneration_attempts": 0,
            "from_cache": False,
        }
    }

    duration_ms = int((time.time() - start_time) * 1000)

    # Cache the result
    cache.set(cache_key, result, ttl=300)  # 5 minutes TTL

    # Log conversation to database
    try:
        log_storage = get_log_storage()
        log_storage.store_conversation(
            question=result["question"],
            answer=result["answer"],
            contexts=result["contexts"],
            metadata=result["metadata"],
            session_id=query_request.session_id if hasattr(query_request, 'session_id') else None,
            correlation_id=correlation_id,
            duration_ms=duration_ms,
        )

        # Also use structured logging
        log_conversation(
            question=result["question"],
            answer=result["answer"],
            contexts=result["contexts"],
            metadata=result["metadata"],
            session_id=query_request.session_id if hasattr(query_request, 'session_id') else None,
        )
    except Exception as e:
        # Don't fail request if logging fails
        print(f"Failed to log conversation: {e}")

    # Update session if session_id provided
    if hasattr(query_request, 'session_id') and query_request.session_id:
        try:
            session_manager = get_session_manager()
            session_manager.add_message(
                session_id=query_request.session_id,
                role="user",
                content=result["question"],
            )
            session_manager.add_message(
                session_id=query_request.session_id,
                role="assistant",
                content=result["answer"],
                metadata=result["metadata"],
            )
        except Exception as e:
            print(f"Failed to update session: {e}")

    return result


def add_cache_endpoints(app):
    """
    Add cache management endpoints to FastAPI app.

    Example endpoints:
    - GET /api/cache/stats - Get cache statistics
    - DELETE /api/cache/clear - Clear all caches
    """
    from fastapi import APIRouter

    router = APIRouter(prefix="/api/cache", tags=["cache"])

    @router.get("/stats")
    async def get_cache_stats():
        """Get cache statistics."""
        from ..core.cache import get_embedding_cache, get_query_cache

        embedding_cache = get_embedding_cache()
        query_cache = get_query_cache()

        return {
            "embedding_cache": embedding_cache.stats(),
            "query_cache": query_cache.stats(),
        }

    @router.delete("/clear")
    async def clear_caches():
        """Clear all caches."""
        from ..core.cache import get_embedding_cache, get_query_cache

        embedding_cache = get_embedding_cache()
        query_cache = get_query_cache()

        embedding_cache.clear()
        query_cache.clear()

        return {"status": "ok", "message": "All caches cleared"}

    @router.post("/cleanup")
    async def cleanup_expired():
        """Clean up expired cache entries."""
        from ..core.cache import get_embedding_cache, get_query_cache

        embedding_cache = get_embedding_cache()
        query_cache = get_query_cache()

        embedding_removed = embedding_cache.cleanup_expired()
        query_removed = query_cache.cleanup_expired()

        return {
            "status": "ok",
            "removed": {
                "embedding_cache": embedding_removed,
                "query_cache": query_removed,
            }
        }

    app.include_router(router)


def add_session_endpoints(app):
    """
    Add session management endpoints to FastAPI app.

    Example endpoints:
    - POST /api/sessions - Create new session
    - GET /api/sessions/{session_id} - Get session
    - DELETE /api/sessions/{session_id} - Delete session
    - GET /api/sessions/{session_id}/messages - Get messages
    """
    from fastapi import APIRouter, HTTPException

    router = APIRouter(prefix="/api/sessions", tags=["sessions"])

    @router.post("")
    async def create_session(metadata: Optional[dict] = None):
        """Create new conversation session."""
        session_manager = get_session_manager()
        session = session_manager.create_session(metadata=metadata or {})
        return session.to_dict()

    @router.get("/{session_id}")
    async def get_session(session_id: str):
        """Get session by ID."""
        session_manager = get_session_manager()
        session = session_manager.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return session.to_dict()

    @router.delete("/{session_id}")
    async def delete_session(session_id: str):
        """Delete session."""
        session_manager = get_session_manager()
        deleted = session_manager.delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"status": "ok", "message": "Session deleted"}

    @router.get("/{session_id}/messages")
    async def get_messages(session_id: str, limit: Optional[int] = None):
        """Get messages from session."""
        session_manager = get_session_manager()
        messages = session_manager.get_messages(session_id, limit=limit)
        if messages is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return {"messages": [msg.to_dict() for msg in messages]}

    @router.get("")
    async def list_sessions():
        """List all active sessions."""
        session_manager = get_session_manager()
        sessions = session_manager.list_sessions(active_only=True)
        return {
            "sessions": [s.to_dict() for s in sessions],
            "stats": session_manager.stats(),
        }

    app.include_router(router)


def add_analytics_endpoints(app):
    """
    Add analytics endpoints for logs and conversations.

    Example endpoints:
    - GET /api/analytics/conversations - Get conversation analytics
    - GET /api/analytics/logs - Query logs
    """
    from fastapi import APIRouter

    router = APIRouter(prefix="/api/analytics", tags=["analytics"])

    @router.get("/conversations")
    async def get_conversation_analytics(
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
    ):
        """Get conversation analytics."""
        log_storage = get_log_storage()
        analytics = log_storage.get_conversation_analytics(
            start_time=start_time,
            end_time=end_time,
        )
        return analytics

    @router.get("/conversations/history")
    async def get_conversation_history(
        session_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ):
        """Get conversation history."""
        log_storage = get_log_storage()
        conversations = log_storage.get_conversations(
            session_id=session_id,
            limit=limit,
            offset=offset,
        )
        return {"conversations": conversations}

    @router.get("/logs")
    async def get_logs(
        level: Optional[str] = None,
        module: Optional[str] = None,
        correlation_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ):
        """Query logs."""
        log_storage = get_log_storage()
        logs = log_storage.get_logs(
            level=level,
            module=module,
            correlation_id=correlation_id,
            limit=limit,
            offset=offset,
        )
        return {"logs": logs}

    app.include_router(router)


# Example: How to integrate into existing api.py

def setup_enhanced_endpoints(app):
    """
    Setup all enhanced endpoints.

    Add this call in api.py after creating FastAPI app:

    ```python
    from .api_integration import setup_enhanced_endpoints
    setup_enhanced_endpoints(app)
    ```
    """
    add_cache_endpoints(app)
    add_session_endpoints(app)
    add_analytics_endpoints(app)
