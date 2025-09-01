"""
Top-level package for monorepo apps.

This makes 'apps' importable so uvicorn can run:
  uvicorn apps.server.main:app --host 127.0.0.1 --port 8000
"""
__all__ = ["server", "ui"]
