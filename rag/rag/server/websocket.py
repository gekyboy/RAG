"""
WebSocket handler for streaming RAG chat.
"""

import json
from typing import Optional, Dict, Any
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime

from .models import StreamChunk
from ..core.logger import get_logger
from ..core.exceptions import RAGException
from ..pipeline.query_pipeline import QueryPipeline

logger = get_logger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections and sessions.

    Handles multiple concurrent connections and tracks session state.
    """

    def __init__(self):
        """Initialize connection manager."""
        self.active_connections: Dict[str, WebSocket] = {}
        self.session_data: Dict[str, Dict[str, Any]] = {}

    async def connect(self, websocket: WebSocket, client_id: str):
        """
        Accept and register new WebSocket connection.

        Args:
            websocket: WebSocket connection
            client_id: Unique client identifier
        """
        await websocket.accept()
        self.active_connections[client_id] = websocket
        self.session_data[client_id] = {
            "connected_at": datetime.now().isoformat(),
            "message_count": 0,
        }
        logger.info(f"Client {client_id} connected. Active connections: {len(self.active_connections)}")

    def disconnect(self, client_id: str):
        """
        Remove connection and cleanup session data.

        Args:
            client_id: Client identifier
        """
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        if client_id in self.session_data:
            del self.session_data[client_id]
        logger.info(f"Client {client_id} disconnected. Active connections: {len(self.active_connections)}")

    async def send_chunk(self, client_id: str, chunk: StreamChunk):
        """
        Send streaming chunk to client.

        Args:
            client_id: Client identifier
            chunk: Stream chunk to send
        """
        if client_id in self.active_connections:
            websocket = self.active_connections[client_id]
            await websocket.send_text(chunk.model_dump_json())

    async def send_error(self, client_id: str, error: str, details: Optional[Dict] = None):
        """
        Send error message to client.

        Args:
            client_id: Client identifier
            error: Error message
            details: Optional error details
        """
        chunk = StreamChunk(
            type="error",
            content=error,
            data=details,
        )
        await self.send_chunk(client_id, chunk)


# Global connection manager
manager = ConnectionManager()


async def handle_websocket_chat(
    websocket: WebSocket,
    pipeline: QueryPipeline,
    client_id: str,
):
    """
    Handle WebSocket chat session with streaming responses.

    Args:
        websocket: WebSocket connection
        pipeline: Initialized QueryPipeline
        client_id: Unique client identifier
    """
    await manager.connect(websocket, client_id)

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            question = message_data.get("message", "")

            if not question or not question.strip():
                await manager.send_error(
                    client_id,
                    "Empty question received",
                    {"message": "Question cannot be empty"}
                )
                continue

            logger.info(f"Client {client_id} query: {question[:100]}...")
            manager.session_data[client_id]["message_count"] += 1

            try:
                # Step 1: Retrieve contexts
                await manager.send_chunk(
                    client_id,
                    StreamChunk(
                        type="status",
                        content="Retrieving relevant documents...",
                    )
                )

                contexts = pipeline.retriever.search(
                    question,
                    top_k=pipeline.config.retrieval.top_k,
                )

                # Step 2: Send contexts
                await manager.send_chunk(
                    client_id,
                    StreamChunk(
                        type="contexts",
                        content=f"Retrieved {len(contexts)} documents",
                        data={
                            "num_contexts": len(contexts),
                            "contexts": [
                                {
                                    "content": ctx.get("content", "")[:200] + "...",
                                    "score": ctx.get("score", 0.0),
                                }
                                for ctx in contexts[:3]  # Send only top 3 for preview
                            ]
                        }
                    )
                )

                # Step 3: Build prompt
                await manager.send_chunk(
                    client_id,
                    StreamChunk(
                        type="status",
                        content="Generating answer...",
                    )
                )

                prompt = pipeline.prompt_builder.build(question, contexts)

                # Step 4: Stream generation
                # Enable streaming for this query
                original_stream_setting = pipeline.llm_generator.config.stream
                pipeline.llm_generator.config.stream = True

                try:
                    # Get streaming generator
                    response_stream = pipeline.llm_generator.generate(
                        prompt,
                        stream=True
                    )

                    # Stream tokens to client
                    full_response = ""
                    for token in response_stream:
                        if token:
                            full_response += token
                            await manager.send_chunk(
                                client_id,
                                StreamChunk(
                                    type="token",
                                    content=token,
                                )
                            )

                    # Restore original setting
                    pipeline.llm_generator.config.stream = original_stream_setting

                    if not full_response.strip():
                        raise RAGException("Empty response from LLM")

                    # Step 5: Validate (optional - for now just send done)
                    await manager.send_chunk(
                        client_id,
                        StreamChunk(
                            type="done",
                            content="Query completed",
                            data={
                                "question": question,
                                "answer": full_response.strip(),
                                "num_contexts": len(contexts),
                                "message_count": manager.session_data[client_id]["message_count"],
                            }
                        )
                    )

                except Exception as gen_error:
                    # Restore stream setting on error
                    pipeline.llm_generator.config.stream = original_stream_setting
                    raise gen_error

            except RAGException as e:
                logger.error(f"RAG error for client {client_id}: {e}")
                await manager.send_error(
                    client_id,
                    f"RAG pipeline error: {str(e)}",
                    {"type": "RAGException"}
                )

            except Exception as e:
                logger.error(f"Unexpected error for client {client_id}: {e}", exc_info=True)
                await manager.send_error(
                    client_id,
                    f"Internal error: {str(e)}",
                    {"type": type(e).__name__}
                )

    except WebSocketDisconnect:
        logger.info(f"Client {client_id} disconnected normally")
        manager.disconnect(client_id)

    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}", exc_info=True)
        manager.disconnect(client_id)
