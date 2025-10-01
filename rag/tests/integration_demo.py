"""
Integration demo showing all new core infrastructure components working together.

This demonstrates:
- Correlation ID tracking
- Structured logging
- Log storage
- Caching
- Session management
- Request queue
"""

import asyncio
import tempfile
from pathlib import Path

# Import all new components
from rag.core.logging_system import (
    get_structured_logger,
    CorrelationContext,
    log_conversation,
)
from rag.core.log_storage import LogStorage
from rag.core.cache import get_query_cache, cache_query_results
from rag.core.session import get_session_manager
from rag.core.queue import get_request_queue, Priority


def demo_logging_and_correlation():
    """Demo structured logging with correlation IDs."""
    print("\n=== Demo 1: Structured Logging & Correlation IDs ===")

    logger = get_structured_logger("demo.logging")

    # Use correlation context
    with CorrelationContext("demo-corr-123") as corr_id:
        logger.info(
            "Processing user request",
            extra_fields={
                "user_id": "user-456",
                "action": "query",
                "correlation_id": corr_id,
            }
        )

        logger.info("Request completed successfully")

    print(f"✅ Logged with correlation ID: demo-corr-123")


def demo_log_storage():
    """Demo SQLite log storage."""
    print("\n=== Demo 2: Log Storage ===")

    # Create temporary database
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    storage = LogStorage(db_path)

    # Store logs
    storage.store_log("INFO", "demo.module", "Test log 1", "corr-1")
    storage.store_log("ERROR", "demo.module", "Test error", "corr-2")

    # Store conversation
    conv_id = storage.store_conversation(
        question="What is machine learning?",
        answer="Machine learning is a subset of AI...",
        contexts=[{"content": "ML context 1"}, {"content": "ML context 2"}],
        metadata={"num_contexts": 2, "model": "llama3:8b"},
        quality_score=0.92,
        duration_ms=234,
    )

    # Query logs
    all_logs = storage.get_logs(limit=10)
    error_logs = storage.get_logs(level="ERROR")

    # Get analytics
    analytics = storage.get_conversation_analytics()

    print(f"✅ Stored {len(all_logs)} logs")
    print(f"✅ Stored conversation (ID: {conv_id})")
    print(f"✅ Analytics: {analytics['total_conversations']} conversations")
    print(f"   Avg quality: {analytics['avg_quality_score']}")
    print(f"   Avg duration: {analytics['avg_duration_ms']}ms")

    # Cleanup
    Path(db_path).unlink(missing_ok=True)


def demo_caching():
    """Demo query result caching."""
    print("\n=== Demo 3: Caching ===")

    cache = get_query_cache()

    # Simulate expensive query
    @cache_query_results(ttl=300)
    def expensive_query(question: str) -> dict:
        return {
            "question": question,
            "answer": "This is a cached answer",
            "contexts": [],
        }

    # First call - cache miss
    result1 = expensive_query("What is X?")
    stats1 = cache.stats()

    # Second call - cache hit
    result2 = expensive_query("What is X?")
    stats2 = cache.stats()

    print(f"✅ First call - Cache misses: {stats1['misses']}, Hits: {stats1['hits']}")
    print(f"✅ Second call - Cache misses: {stats2['misses']}, Hits: {stats2['hits']}")
    print(f"✅ Hit rate: {stats2['hit_rate']}%")


def demo_session_management():
    """Demo conversation session management."""
    print("\n=== Demo 4: Session Management ===")

    manager = get_session_manager()

    # Create session
    session = manager.create_session(metadata={"user_id": "demo-user"})
    session_id = session.session_id

    # Add conversation
    manager.add_message(session_id, "user", "Hello!")
    manager.add_message(session_id, "assistant", "Hi there! How can I help?")
    manager.add_message(session_id, "user", "What is RAG?")
    manager.add_message(
        session_id,
        "assistant",
        "RAG stands for Retrieval-Augmented Generation...",
    )

    # Get context
    context = manager.get_context(session_id, max_messages=4)

    # Get stats
    stats = manager.stats()

    print(f"✅ Created session: {session_id}")
    print(f"✅ Messages in session: {len(session.messages)}")
    print(f"✅ Context size: {len(context)} messages")
    print(f"✅ Total sessions: {stats['total_sessions']}")
    print(f"✅ Total messages: {stats['total_messages']}")


async def demo_request_queue():
    """Demo async request queue with priority."""
    print("\n=== Demo 5: Request Queue ===")

    # Create queue
    queue = await get_request_queue(
        max_workers=3,
        rate_limit=(10, 1.0)  # 10 requests per second
    )

    results = []

    # Define handler
    async def process_request(request_num: int, priority_name: str):
        await asyncio.sleep(0.1)  # Simulate work
        results.append((request_num, priority_name))

    # Enqueue requests with different priorities
    await queue.enqueue(process_request, 1, "low", priority=Priority.LOW)
    await queue.enqueue(process_request, 2, "normal", priority=Priority.NORMAL)
    await queue.enqueue(process_request, 3, "high", priority=Priority.HIGH)
    await queue.enqueue(process_request, 4, "high", priority=Priority.HIGH)

    # Wait for processing
    await asyncio.sleep(1.0)

    # Get metrics
    metrics = queue.metrics()

    print(f"✅ Processed {len(results)} requests")
    print(f"✅ Queue metrics:")
    print(f"   - Processed: {metrics['processed_count']}")
    print(f"   - Processing rate: {metrics['processing_rate']} req/s")
    print(f"   - Avg wait time: {metrics['avg_wait_time']}s")

    # Stop queue
    await queue.stop()


def demo_integrated_workflow():
    """Demo all components working together in a realistic workflow."""
    print("\n=== Demo 6: Integrated Workflow ===")

    # Setup
    logger = get_structured_logger("demo.workflow")
    cache = get_query_cache()
    manager = get_session_manager()

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    storage = LogStorage(db_path)

    # Simulate RAG query workflow
    with CorrelationContext("workflow-demo") as corr_id:
        # 1. Start session
        session = manager.create_session(metadata={"user_id": "demo-user"})

        # 2. Log request
        logger.info(
            "RAG query started",
            extra_fields={
                "session_id": session.session_id,
                "correlation_id": corr_id,
            }
        )

        # 3. Check cache
        question = "What is machine learning?"
        cache_key = f"query_{question}"
        cached_result = cache.get(cache_key)

        if cached_result is None:
            # 4. Process query (simulated)
            result = {
                "question": question,
                "answer": "Machine learning is...",
                "contexts": [{"content": "Context 1"}],
                "metadata": {"from_cache": False},
            }

            # 5. Cache result
            cache.set(cache_key, result, ttl=300)
        else:
            result = cached_result
            result["metadata"]["from_cache"] = True

        # 6. Add to session
        manager.add_message(session.session_id, "user", question)
        manager.add_message(session.session_id, "assistant", result["answer"])

        # 7. Log conversation to storage
        storage.store_conversation(
            question=question,
            answer=result["answer"],
            contexts=result["contexts"],
            metadata=result["metadata"],
            session_id=session.session_id,
            correlation_id=corr_id,
            duration_ms=123,
        )

        # 8. Log completion
        logger.info(
            "RAG query completed",
            extra_fields={
                "from_cache": result["metadata"]["from_cache"],
                "duration_ms": 123,
            }
        )

    # Get final stats
    session_stats = manager.stats()
    cache_stats = cache.stats()
    conv_analytics = storage.get_conversation_analytics()

    print(f"✅ Workflow completed with correlation ID: {corr_id}")
    print(f"✅ Session ID: {session.session_id}")
    print(f"✅ Cached result: {result['metadata']['from_cache']}")
    print(f"✅ Messages in session: {len(session.messages)}")
    print(f"✅ Total conversations logged: {conv_analytics['total_conversations']}")

    # Cleanup
    Path(db_path).unlink(missing_ok=True)


def main():
    """Run all demos."""
    print("=" * 60)
    print("Core Infrastructure Integration Demo")
    print("=" * 60)

    # Run synchronous demos
    demo_logging_and_correlation()
    demo_log_storage()
    demo_caching()
    demo_session_management()
    demo_integrated_workflow()

    # Run async demo
    print("\n")
    asyncio.run(demo_request_queue())

    print("\n" + "=" * 60)
    print("✅ All demos completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
