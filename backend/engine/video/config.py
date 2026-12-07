"""
Configuration for the ThetaWise Video Engine.

Designed for CPU-first operation with optional GPU acceleration and
memory-safe defaults tuned for workstation GPUs (e.g. NVIDIA RTX 3050 6 GB VRAM).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, Tuple

from pydantic import BaseModel, Field


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = BACKEND_DIR / "storage" / "video_engine"


class ResolutionPreset(BaseModel):
    width: int
    height: int
    fps: int
    video_bitrate: str
    crf: int


QUALITY_PRESETS: Dict[str, Dict[str, ResolutionPreset]] = {
    "landscape": {
        "low": ResolutionPreset(width=854, height=480, fps=15, video_bitrate="1200k", crf=28),
        "medium": ResolutionPreset(width=1280, height=720, fps=30, video_bitrate="2800k", crf=23),
        "high": ResolutionPreset(width=1920, height=1080, fps=30, video_bitrate="5000k", crf=20),
    },
    "vertical": {
        "low": ResolutionPreset(width=480, height=854, fps=15, video_bitrate="1200k", crf=28),
        "medium": ResolutionPreset(width=720, height=1280, fps=30, video_bitrate="2800k", crf=23),
        "high": ResolutionPreset(width=1080, height=1920, fps=30, video_bitrate="5000k", crf=20),
    },
}


class VideoEngineConfig(BaseModel):
    """Runtime settings for rendering, audio, caching, storage, and security limits."""

    storage_root: Path = Field(default_factory=lambda: Path(os.getenv("THETAWISE_VIDEO_STORAGE", str(DEFAULT_STORAGE_DIR))))
    cache_enabled: bool = Field(default_factory=lambda: os.getenv("THETAWISE_VIDEO_CACHE", "true").lower() in ("1", "true", "yes"))
    max_concurrent_jobs: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_VIDEO_WORKERS", "2")))
    max_concurrent_scene_renders: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_SCENE_CONCURRENCY", "1")))
    scene_render_timeout_sec: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_SCENE_TIMEOUT", "120")))
    composition_timeout_sec: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_COMPOSE_TIMEOUT", "180")))
    max_lesson_duration_sec: float = Field(default_factory=lambda: float(os.getenv("THETAWISE_MAX_DURATION", "300.0")))
    max_scenes_per_lesson: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_MAX_SCENES", "24")))

    # Hardware / GPU optionality (CPU-first default; RTX 3050 6GB VRAM aware)
    use_gpu_encoding: bool = Field(default_factory=lambda: os.getenv("THETAWISE_USE_GPU", "false").lower() in ("1", "true", "yes"))
    max_vram_mb: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_MAX_VRAM_MB", "4096")))
    ffmpeg_preset: str = Field(default_factory=lambda: os.getenv("THETAWISE_FFMPEG_PRESET", "veryfast"))
    ffmpeg_threads: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_FFMPEG_THREADS", "4")))

    # External binary / service paths
    ffmpeg_bin: str = Field(default_factory=lambda: os.getenv("FFMPEG_BIN", "ffmpeg"))
    ffprobe_bin: str = Field(default_factory=lambda: os.getenv("FFPROBE_BIN", "ffprobe"))
    piper_bin: str = Field(default_factory=lambda: os.getenv("PIPER_BIN", "piper"))
    piper_model_en: str = Field(default_factory=lambda: os.getenv("PIPER_MODEL_EN", ""))
    piper_model_he: str = Field(default_factory=lambda: os.getenv("PIPER_MODEL_HE", ""))
    ollama_base_url: str = Field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    ollama_model: str = Field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "llama3"))
    remotion_project_dir: Path = Field(
        default_factory=lambda: Path(
            os.getenv(
                "THETAWISE_REMOTION_DIR",
                str(BACKEND_DIR.parent / "frontend" / "remotion"),
            )
        )
    )

    # Tier quotas
    free_daily_video_limit: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_FREE_DAILY_VIDEOS", "5")))
    premium_daily_video_limit: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_PRO_DAILY_VIDEOS", "100")))
    asset_retention_days: int = Field(default_factory=lambda: int(os.getenv("THETAWISE_VIDEO_RETENTION_DAYS", "30")))

    def get_resolution(self, video_format: str = "landscape", quality: str = "high") -> ResolutionPreset:
        fmt = video_format if video_format in QUALITY_PRESETS else "landscape"
        qual = quality if quality in QUALITY_PRESETS[fmt] else "high"
        return QUALITY_PRESETS[fmt][qual]

    def get_dimensions(self, video_format: str = "landscape", quality: str = "high") -> Tuple[int, int]:
        preset = self.get_resolution(video_format, quality)
        return preset.width, preset.height


@lru_cache(maxsize=1)
def get_video_config() -> VideoEngineConfig:
    return VideoEngineConfig()
