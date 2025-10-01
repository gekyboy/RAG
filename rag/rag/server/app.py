"""
Main FastAPI application entry point.

This module exports the FastAPI app for use with Uvicorn.
"""

from .api import app

__all__ = ["app"]
