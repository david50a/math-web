"""FastAPI routes for the ThetaWise Video Engine."""

from .video_routes import router as video_router

__all__ = ["video_router"]
