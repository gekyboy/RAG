#!/usr/bin/env python
"""
RAG System FastAPI Server Startup Script.

Usage:
    python server_start.py [--host HOST] [--port PORT] [--reload]

Examples:
    python server_start.py
    python server_start.py --host 0.0.0.0 --port 8000
    python server_start.py --reload  # Development mode with auto-reload
"""

import argparse
import sys
from pathlib import Path

# Add rag to path if needed
rag_path = Path(__file__).parent
if str(rag_path) not in sys.path:
    sys.path.insert(0, str(rag_path))


def main():
    """Start the FastAPI server."""
    parser = argparse.ArgumentParser(
        description="Start RAG System FastAPI Server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind to (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to bind to (default: 8000)",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes (default: 1)",
    )
    parser.add_argument(
        "--log-level",
        choices=["critical", "error", "warning", "info", "debug"],
        default="info",
        help="Logging level (default: info)",
    )

    args = parser.parse_args()

    # Import uvicorn here to avoid import errors if not installed
    try:
        import uvicorn
    except ImportError:
        print("Error: uvicorn not installed. Install with: pip install uvicorn[standard]")
        sys.exit(1)

    # Server configuration
    config = {
        "app": "rag.server.api:app",
        "host": args.host,
        "port": args.port,
        "log_level": args.log_level,
    }

    # Development mode
    if args.reload:
        config["reload"] = True
        config["reload_dirs"] = [str(rag_path / "rag")]
        print(f"\nStarting RAG Server in DEVELOPMENT mode...")
        print(f"  - Auto-reload enabled")
    else:
        config["workers"] = args.workers
        print(f"\nStarting RAG Server in PRODUCTION mode...")
        print(f"  - Workers: {args.workers}")

    print(f"  - Host: {args.host}")
    print(f"  - Port: {args.port}")
    print(f"  - Log level: {args.log_level}")
    print(f"\nServer will be available at: http://{args.host}:{args.port}")
    print(f"API Documentation: http://{args.host}:{args.port}/docs")
    print(f"WebSocket Chat: ws://{args.host}:{args.port}/ws/chat\n")

    # Start server
    try:
        uvicorn.run(**config)
    except KeyboardInterrupt:
        print("\n\nServer stopped by user")
    except Exception as e:
        print(f"\nError starting server: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
