"""
ThetaWise Video Engine
======================

Modular educational video generation system transforming verified Axiom
solutions into synchronized, multi-renderer animated explainer videos.
"""

from .config import VideoEngineConfig, get_video_config

__all__ = [
    "VideoEngineConfig",
    "get_video_config",
]
