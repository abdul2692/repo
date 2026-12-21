"""Vercel FastAPI entrypoint exposing the ASGI application."""
from app.main import app

__all__ = ["app"]
