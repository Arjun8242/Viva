"""index.py: Re-exports FastAPI app and lifecycle helpers from main.py."""
from .main import app, health_check, lifespan, websocket_endpoint

__all__ = ["app", "health_check", "lifespan", "websocket_endpoint"]
