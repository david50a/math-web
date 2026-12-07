"""
Isolated Video Asset Storage
============================

Stores all generated videos, scene clips, audio tracks, and subtitles strictly
outside publicly served directories, with canonical path traversal validation,
deterministic scene caching, and retention cleanup.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import time
from pathlib import Path
from typing import Optional

from ..config import VideoEngineConfig, get_video_config


ALLOWED_ASSET_EXTENSIONS = {".mp4", ".wav", ".m4a", ".mp3", ".srt", ".vtt", ".ass", ".json", ".png", ".jpg"}


class VideoStorage:
    """Secure, path-validated local storage manager for video jobs and asset cache."""

    def __init__(self, root_dir: Optional[Path] = None, config: Optional[VideoEngineConfig] = None) -> None:
        cfg = config or get_video_config()
        self.root = Path(root_dir or cfg.storage_root).resolve()
        self.jobs_root = self.root / "jobs"
        self.cache_root = self.root / "cache"
        self.jobs_root.mkdir(parents=True, exist_ok=True)
        self.cache_root.mkdir(parents=True, exist_ok=True)

    def _assert_safe_id(self, identifier: str) -> str:
        clean = (identifier or "").strip()
        if not clean or "/" in clean or "\\" in clean or ".." in clean or "\x00" in clean:
            raise ValueError(f"Unsafe identifier: '{identifier}'")
        return clean

    def get_job_dir(self, job_id: str) -> Path:
        safe_id = self._assert_safe_id(job_id)
        d = (self.jobs_root / safe_id).resolve()
        self._verify_within_root(d)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def resolve_safe_path(self, relative_path: str) -> Path:
        """Resolves a DB-stored relative path strictly inside `self.root`."""
        if not relative_path or "\x00" in relative_path:
            raise ValueError("Empty or invalid storage path.")
        norm_rel = relative_path.replace("\\", "/").lstrip("/")
        if ".." in norm_rel.split("/"):
            raise PermissionError("Directory traversal detected in storage path.")

        candidate = (self.root / norm_rel).resolve()
        self._verify_within_root(candidate)

        if candidate.suffix.lower() not in ALLOWED_ASSET_EXTENSIONS:
            raise PermissionError(f"Disallowed asset file extension: '{candidate.suffix}'")
        return candidate

    def to_relative_path(self, absolute_path: Path) -> str:
        resolved = absolute_path.resolve()
        self._verify_within_root(resolved)
        return resolved.relative_to(self.root).as_posix()

    def scene_cache_key(self, scene_json: str, width: int, height: int, fps: int, backend: str) -> str:
        payload = f"{backend}:{width}x{height}@{fps}:{scene_json}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]

    def get_cached_scene(self, cache_key: str) -> Optional[Path]:
        safe_key = self._assert_safe_id(cache_key)
        p = (self.cache_root / "scenes" / f"{safe_key}.mp4").resolve()
        self._verify_within_root(p)
        return p if p.is_file() and p.stat().st_size > 1000 else None

    def put_cached_scene(self, cache_key: str, source_mp4: Path) -> Path:
        safe_key = self._assert_safe_id(cache_key)
        dst_dir = self.cache_root / "scenes"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = (dst_dir / f"{safe_key}.mp4").resolve()
        self._verify_within_root(dst)
        tmp = dst.with_suffix(".tmp.mp4")
        shutil.copy2(source_mp4, tmp)
        os.replace(tmp, dst)
        return dst

    def delete_job_files(self, job_id: str) -> bool:
        safe_id = self._assert_safe_id(job_id)
        d = (self.jobs_root / safe_id).resolve()
        self._verify_within_root(d)
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
            return True
        return False

    def cleanup_expired_cache(self, max_age_days: int = 30) -> int:
        cutoff = time.time() - max_age_days * 86400
        removed = 0
        for p in self.cache_root.rglob("*"):
            if p.is_file() and p.stat().st_mtime < cutoff:
                try:
                    p.unlink()
                    removed += 1
                except Exception:
                    pass
        return removed

    def _verify_within_root(self, candidate: Path) -> None:
        try:
            if os.path.commonpath([str(self.root), str(candidate)]) != str(self.root):
                raise PermissionError("Resolved path escapes isolated video storage root.")
        except ValueError as exc:
            raise PermissionError("Invalid cross-drive path.") from exc
