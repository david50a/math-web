"""
Persistent Background Job Manager (Celery/Redis-Ready Interface)
================================================================

Runs video generation asynchronously outside HTTP request threads, persists
state and stage checkpoints in SQLAlchemy (`video_jobs`, `video_lessons`,
`video_assets`), broadcasts live Server-Sent Events (SSE) progress updates,
supports cancellation, safe retries, and recovery of interrupted jobs.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import db
from db import repository

from ..config import VideoEngineConfig, get_video_config
from ..models.api_schema import VideoGenerateRequest
from ..storage import VideoStorage
from .orchestrator import VideoEngineOrchestrator
from .pipeline import PipelineCancelledError


logger = logging.getLogger("thetawise.video.jobs")

TERMINAL_STATES = {"completed", "failed", "cancelled"}


class VideoJobManager:
    """
    Persistent background worker queue backed by SQLAlchemy + ThreadPoolExecutor.
    Designed with a clean enqueue/status/cancel/subscribe contract so a Celery +
    Redis worker backend can be plugged in without changing API callers.
    """

    def __init__(
        self,
        orchestrator: Optional[VideoEngineOrchestrator] = None,
        storage: Optional[VideoStorage] = None,
        config: Optional[VideoEngineConfig] = None,
        max_retries: int = 1,
    ) -> None:
        self.config = config or get_video_config()
        self.storage = storage or VideoStorage(config=self.config)
        self.orchestrator = orchestrator or VideoEngineOrchestrator(config=self.config)
        self.max_retries = max_retries

        self._executor = ThreadPoolExecutor(
            max_workers=max(1, self.config.max_concurrent_jobs),
            thread_name_prefix="tw_video_worker",
        )
        self._cancel_flags: Set[str] = set()
        self._lock = threading.Lock()
        # job_id -> list of (asyncio.AbstractEventLoop, asyncio.Queue)
        self._subscribers: Dict[str, List[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = {}

    def submit_job(
        self,
        user_id: str,
        request: VideoGenerateRequest,
        existing_job_id: Optional[str] = None,
        existing_checkpoint: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Creates (or resets) a persistent VideoJob row and dispatches it asynchronously."""
        req_json = request.model_dump_json()

        with db.get_db_context() as session:
            if existing_job_id:
                job = repository.update_video_job(
                    session,
                    job_id=existing_job_id,
                    status="queued",
                    progress=0.0,
                    stage_message="Queued for regeneration",
                    checkpoint_json=json.dumps(existing_checkpoint or {}),
                    clear_error=True,
                )
                if job is None:
                    raise KeyError(f"VideoJob '{existing_job_id}' not found")
                job_id = job.id
            else:
                job = repository.create_video_job(
                    session,
                    user_id=user_id,
                    request_json=req_json,
                )
                job_id = job.id

            repository.upsert_video_lesson(
                session,
                job_id=job_id,
                language=request.language.value,
                video_format=request.video_format.value,
                explanation_level=request.explanation_level.value,
            )

        with self._lock:
            self._cancel_flags.discard(job_id)

        self._broadcast(job_id, {"job_id": job_id, "status": "queued", "progress": 0.0, "stage_message": "Queued"})
        self._executor.submit(self._run_worker, job_id, request, existing_checkpoint)
        return job_id

    def cancel_job(self, job_id: str, user_id: str) -> bool:
        with db.get_db_context() as session:
            job = repository.get_video_job(session, job_id, user_id=user_id)
            if not job:
                return False
            with self._lock:
                self._cancel_flags.add(job_id)
            if job.status not in TERMINAL_STATES:
                repository.update_video_job(
                    session,
                    job_id=job_id,
                    status="cancelled",
                    stage_message="Cancelled by user",
                )
        self._broadcast(job_id, {"job_id": job_id, "status": "cancelled", "progress": 0.0, "stage_message": "Cancelled"})
        return True

    def is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._cancel_flags

    def recover_incomplete_jobs(self) -> int:
        """Re-enqueues jobs interrupted by a server restart using saved checkpoints."""
        recovered = 0
        try:
            with db.get_db_context() as session:
                stale_jobs = repository.list_recoverable_video_jobs(session)
                items = [
                    (j.id, j.user_id, j.request_json, j.checkpoint_json)
                    for j in stale_jobs
                    if j.request_json
                ]
            for job_id, user_id, req_json, cp_json in items:
                try:
                    req = VideoGenerateRequest.model_validate_json(req_json)
                    cp = json.loads(cp_json) if cp_json else {}
                    self.submit_job(user_id=user_id, request=req, existing_job_id=job_id, existing_checkpoint=cp)
                    recovered += 1
                except Exception as exc:
                    logger.warning("Failed to recover video job %s: %s", job_id, exc)
        except Exception as exc:
            logger.warning("Video job recovery skipped: %s", exc)
        return recovered

    def subscribe(self, job_id: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=64)
        with self._lock:
            self._subscribers.setdefault(job_id, []).append((loop, q))
        return q

    def unsubscribe(self, job_id: str, queue: asyncio.Queue) -> None:
        with self._lock:
            subs = self._subscribers.get(job_id, [])
            self._subscribers[job_id] = [(lp, q) for (lp, q) in subs if q is not queue]
            if not self._subscribers[job_id]:
                self._subscribers.pop(job_id, None)

    def _broadcast(self, job_id: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers.get(job_id, []))
        for loop, queue in subs:
            if loop.is_closed():
                continue
            try:
                loop.call_soon_threadsafe(self._safe_put, queue, payload)
            except Exception:
                pass

    @staticmethod
    def _safe_put(queue: asyncio.Queue, item: Dict[str, Any]) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except Exception:
                pass
        try:
            queue.put_nowait(item)
        except Exception:
            pass

    def _run_worker(
        self,
        job_id: str,
        request: VideoGenerateRequest,
        initial_checkpoint: Optional[Dict[str, Any]] = None,
    ) -> None:
        checkpoint = dict(initial_checkpoint or {})
        attempt = 0

        while True:
            try:
                if self.is_cancelled(job_id):
                    raise PipelineCancelledError("Job cancelled before start.")

                def _on_progress(status: str, progress: float, message: str, cp: Optional[Dict[str, Any]]) -> None:
                    nonlocal checkpoint
                    if cp is not None:
                        checkpoint = cp
                    with db.get_db_context() as session:
                        repository.update_video_job(
                            session,
                            job_id=job_id,
                            status=status,
                            progress=progress,
                            stage_message=message,
                            checkpoint_json=json.dumps(checkpoint),
                        )
                    self._broadcast(
                        job_id,
                        {
                            "job_id": job_id,
                            "status": status,
                            "progress": round(progress, 1),
                            "stage_message": message,
                        },
                    )

                result = self.orchestrator.generate_lesson(
                    job_id=job_id,
                    request=request,
                    existing_checkpoint=checkpoint,
                    on_progress=_on_progress,
                    is_cancelled=lambda: self.is_cancelled(job_id),
                )

                # Persist structured lesson & all generated assets in DB
                with db.get_db_context() as session:
                    lesson = repository.upsert_video_lesson(
                        session,
                        job_id=job_id,
                        language=request.language.value,
                        video_format=request.video_format.value,
                        explanation_level=request.explanation_level.value,
                        solution_json=result.solution.model_dump_json(),
                        lesson_json=result.lesson_plan.model_dump_json(),
                        scene_script_json=result.scene_script.to_json(),
                        duration=result.composed.duration_sec,
                    )

                    # Final MP4 asset
                    final_rel = self.storage.to_relative_path(Path(result.composed.video_path))
                    repository.add_video_asset(
                        session,
                        lesson_id=lesson.id,
                        asset_type="final_video",
                        storage_path=final_rel,
                        duration=result.composed.duration_sec,
                        file_size_bytes=result.composed.file_size_bytes,
                    )

                    # Mixed audio asset
                    mixed_p = Path(result.mixed_audio_path)
                    if mixed_p.is_file():
                        repository.add_video_asset(
                            session,
                            lesson_id=lesson.id,
                            asset_type="mixed_audio",
                            storage_path=self.storage.to_relative_path(mixed_p),
                            duration=result.composed.duration_sec,
                            file_size_bytes=mixed_p.stat().st_size,
                        )

                    # Subtitles assets
                    for asset_type, path_str in (
                        ("subtitles_srt", result.composed.subtitle_srt_path),
                        ("subtitles_vtt", result.composed.subtitle_vtt_path),
                        ("subtitles_ass", result.composed.subtitle_ass_path),
                    ):
                        if path_str and Path(path_str).is_file():
                            p = Path(path_str)
                            repository.add_video_asset(
                                session,
                                lesson_id=lesson.id,
                                asset_type=asset_type,
                                storage_path=self.storage.to_relative_path(p),
                                duration=result.composed.duration_sec,
                                file_size_bytes=p.stat().st_size,
                            )

                    # Scene clip assets
                    for clip in result.scene_clips:
                        cp_path = Path(clip.video_path)
                        if cp_path.is_file():
                            repository.add_video_asset(
                                session,
                                lesson_id=lesson.id,
                                asset_type="scene_video",
                                storage_path=self.storage.to_relative_path(cp_path),
                                duration=clip.duration_sec,
                                file_size_bytes=cp_path.stat().st_size,
                            )

                    repository.update_video_job(
                        session,
                        job_id=job_id,
                        status="completed",
                        progress=100.0,
                        stage_message="Video lesson completed",
                        checkpoint_json=json.dumps(result.checkpoint),
                        clear_error=True,
                    )

                self._broadcast(
                    job_id,
                    {
                        "job_id": job_id,
                        "status": "completed",
                        "progress": 100.0,
                        "stage_message": "Video lesson completed",
                    },
                )
                return

            except PipelineCancelledError:
                with db.get_db_context() as session:
                    repository.update_video_job(
                        session,
                        job_id=job_id,
                        status="cancelled",
                        stage_message="Cancelled by user",
                    )
                self._broadcast(
                    job_id,
                    {"job_id": job_id, "status": "cancelled", "progress": 0.0, "stage_message": "Cancelled"},
                )
                return

            except Exception as exc:
                attempt += 1
                err_msg = str(exc) or exc.__class__.__name__
                logger.error("Video job %s failed (attempt %d): %s\n%s", job_id, attempt, err_msg, traceback.format_exc())

                is_retryable = attempt <= self.max_retries and not isinstance(exc, (ValueError, PermissionError))
                if is_retryable and not self.is_cancelled(job_id):
                    with db.get_db_context() as session:
                        repository.update_video_job(
                            session,
                            job_id=job_id,
                            status="queued",
                            stage_message=f"Retrying from checkpoint (attempt {attempt + 1})...",
                            checkpoint_json=json.dumps(checkpoint),
                            retry_count=attempt,
                        )
                    time.sleep(0.5)
                    continue

                with db.get_db_context() as session:
                    repository.update_video_job(
                        session,
                        job_id=job_id,
                        status="failed",
                        stage_message="Generation failed",
                        checkpoint_json=json.dumps(checkpoint),
                        error=err_msg[:1500],
                        retry_count=attempt,
                    )
                self._broadcast(
                    job_id,
                    {
                        "job_id": job_id,
                        "status": "failed",
                        "progress": 0.0,
                        "stage_message": "Generation failed",
                        "error": err_msg[:400],
                    },
                )
                return


_GLOBAL_JOB_MANAGER: Optional[VideoJobManager] = None
_MANAGER_LOCK = threading.Lock()


def get_video_job_manager() -> VideoJobManager:
    global _GLOBAL_JOB_MANAGER
    if _GLOBAL_JOB_MANAGER is None:
        with _MANAGER_LOCK:
            if _GLOBAL_JOB_MANAGER is None:
                _GLOBAL_JOB_MANAGER = VideoJobManager()
    return _GLOBAL_JOB_MANAGER
