"""
FastAPI Routes for the ThetaWise Video Engine
=============================================

Endpoints:
- POST   /api/video/generate
- GET    /api/video/jobs
- GET    /api/video/{job_id}
- GET    /api/video/{job_id}/progress   (Server-Sent Events)
- GET    /api/video/{job_id}/result     (Authenticated MP4 / VTT / SRT)
- POST   /api/video/{job_id}/regenerate
- DELETE /api/video/{job_id}
- POST   /api/video/{job_id}/ask-step   ("Why did we do this?")
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse

import db
from db import repository
from security import (
    decode_jwt_token,
    detect_prompt_injection,
    get_client_ip,
    limiter,
    log_security_event,
    sanitize_ai_response,
    sanitize_input_text,
)

from ..config import get_video_config
from ..core.job_manager import TERMINAL_STATES, VideoJobManager, get_video_job_manager
from ..models.api_schema import (
    AskAboutStepRequest,
    AskAboutStepResponse,
    SceneSummaryItem,
    VideoGenerateRequest,
    VideoJobResponse,
    VideoRegenerateRequest,
)
from ..models.lesson_schema import LessonPlan
from ..models.scene_schema import EquationPrimitive, EquationTransformPrimitive, SceneScript, VideoFormat
from ..models.solution_schema import NormalizedSolution
from ..storage import VideoStorage


router = APIRouter(prefix="/api/video", tags=["ThetaWise Video Engine"])


def _resolve_authenticated_user(
    authorization: Optional[str] = Header(None),
    session_token: Optional[str] = Cookie(None),
    token: Optional[str] = Query(None),
):
    """
    Authenticates the request using the exact same JWT + DB session token
    resolution as `backend/main.py::get_user_by_token`.
    Also accepts `?token=` for EventSource (SSE) and HTML5 `<track>` streams.
    """
    raw_token = authorization or (f"Bearer {session_token}" if session_token else None) or token
    if not raw_token:
        raise HTTPException(status_code=401, detail="Authentication credentials required.")

    clean_token = raw_token.replace("Bearer ", "").strip()
    if not clean_token:
        raise HTTPException(status_code=401, detail="Authentication credentials required.")

    jwt_payload = decode_jwt_token(clean_token)
    if jwt_payload and jwt_payload.get("sub"):
        with db.get_db_context() as session:
            user = repository.get_user_by_id(session, jwt_payload["sub"])
            if user:
                return user

    token_hash = hashlib.sha256(clean_token.encode("utf-8")).hexdigest()
    with db.get_db_context() as session:
        user = repository.get_user_by_token_hash(session, token_hash)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid or expired session token.")
        expires_at = user.session_expires_at or 0.0
        if expires_at and expires_at < time.time():
            repository.revoke_session(session, token_hash)
            raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
        return user


def _build_job_response(job_id: str, user_id: str) -> VideoJobResponse:
    with db.get_db_context() as session:
        job = repository.get_video_job(session, job_id, user_id=user_id)
        if not job:
            raise HTTPException(status_code=404, detail="Video job not found.")

        lesson = repository.get_video_lesson_by_job_id(session, job.id)
        assets = repository.list_lesson_assets(session, lesson.id) if lesson else []

        problem_str = None
        if job.request_json:
            try:
                problem_str = json.loads(job.request_json).get("problem")
            except Exception:
                pass

        lesson_title = None
        objectives: List[str] = []
        prior: List[str] = []
        final_ans = None
        final_ans_ltx = None
        scenes_out: List[SceneSummaryItem] = []
        steps_out: List[Dict[str, Any]] = []

        if lesson and lesson.solution_json:
            try:
                sol = NormalizedSolution.model_validate_json(lesson.solution_json)
                problem_str = sol.problem_input
                final_ans = sol.final_answer
                final_ans_ltx = sol.final_answer_latex
                steps_out = [
                    {
                        "step_id": s.step_id,
                        "step_index": s.step_index,
                        "title": s.title,
                        "description": s.description,
                        "latex": s.expression.latex if s.expression else "",
                        "rule_used": s.rule_used,
                    }
                    for s in sol.steps
                ]
            except Exception:
                pass

        if lesson and lesson.lesson_json:
            try:
                lp = LessonPlan.model_validate_json(lesson.lesson_json)
                lesson_title = lp.title
                objectives = lp.learning_objectives
                prior = lp.prior_knowledge
            except Exception:
                pass

        if lesson and lesson.scene_script_json:
            try:
                scr = SceneScript.from_json(lesson.scene_script_json)
                for sc in scr.scenes:
                    formula_ltx = None
                    for el in sc.elements:
                        if isinstance(el, EquationTransformPrimitive):
                            formula_ltx = el.to_latex
                            break
                        if isinstance(el, EquationPrimitive):
                            formula_ltx = el.latex
                            break
                    scenes_out.append(
                        SceneSummaryItem(
                            scene_id=sc.scene_id,
                            order=sc.order,
                            title=sc.title,
                            phase_label=sc.phase_label,
                            start_time_sec=sc.start_time_sec,
                            duration_sec=sc.duration_sec,
                            narration=sc.narration.text,
                            step_refs=sc.step_refs,
                            formula_latex=formula_ltx,
                            backend=sc.renderer.backend.value,
                        )
                    )
            except Exception:
                pass

        asset_types = {a.asset_type for a in assets}
        result_url = f"/api/video/{job.id}/result" if (job.status == "completed" and "final_video" in asset_types) else None
        vtt_url = f"/api/video/{job.id}/result?asset=vtt" if "subtitles_vtt" in asset_types else None
        srt_url = f"/api/video/{job.id}/result?asset=srt" if "subtitles_srt" in asset_types else None

        return VideoJobResponse(
            job_id=job.id,
            status=job.status,
            progress=round(float(job.progress or 0.0), 1),
            stage_message=job.stage_message or "",
            created_at=job.created_at.isoformat() if job.created_at else None,
            updated_at=job.updated_at.isoformat() if job.updated_at else None,
            error=job.error,
            retry_count=int(job.retry_count or 0),
            problem=problem_str,
            language=lesson.language if lesson else "en",
            format=lesson.format if lesson else "landscape",
            explanation_level=lesson.explanation_level if lesson else "intermediate",
            duration_sec=round(float(lesson.duration or 0.0), 3) if lesson else 0.0,
            result_url=result_url,
            subtitles_vtt_url=vtt_url,
            subtitles_srt_url=srt_url,
            lesson_title=lesson_title,
            learning_objectives=objectives,
            prior_knowledge=prior,
            final_answer=final_ans,
            final_answer_latex=final_ans_ltx,
            scenes=scenes_out,
            steps=steps_out,
        )


def _enforce_tier_and_quota(user, req: VideoGenerateRequest) -> None:
    cfg = get_video_config()
    is_premium = bool(user.is_premium)

    if not is_premium and req.quality == "high":
        raise HTTPException(
            status_code=403,
            detail="1080p High-Definition video lessons require a Pro subscription. Select Low or Medium quality, or upgrade to Pro.",
        )

    daily_limit = cfg.premium_daily_video_limit if is_premium else cfg.free_daily_video_limit
    since = datetime.utcnow() - timedelta(hours=24)
    with db.get_db_context() as session:
        used_today = repository.count_user_video_jobs_since(session, user.id, since)
    if used_today >= daily_limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily video lesson limit ({daily_limit}) reached for your current plan.",
        )


@router.post("/generate", response_model=VideoJobResponse, status_code=202)
async def generate_video_lesson(
    req: VideoGenerateRequest,
    raw_req: Request,
    user=Depends(_resolve_authenticated_user),
    manager: VideoJobManager = Depends(get_video_job_manager),
):
    """Starts an asynchronous ThetaWise Video Engine job and returns immediately."""
    client_ip = get_client_ip(raw_req)
    is_limited, retry_after = limiter.check_rate_limit(f"video_gen:{user.id}", max_requests=10, window_seconds=60)
    if is_limited:
        raise HTTPException(status_code=429, detail=f"Too many video generation requests. Wait {retry_after}s.")

    clean_problem = sanitize_input_text(req.problem, max_len=2000, field_name="Problem")
    is_inj, pat = detect_prompt_injection(clean_problem)
    if is_inj:
        log_security_event("VIDEO_PROMPT_INJECTION_BLOCKED", "ALERT", client_ip, "/api/video/generate", {"pattern": pat})
        raise HTTPException(status_code=400, detail="Disallowed prompt pattern detected in exercise input.")

    _enforce_tier_and_quota(user, req)

    sanitized_req = req.model_copy(update={"problem": clean_problem})
    job_id = manager.submit_job(user_id=user.id, request=sanitized_req)
    return _build_job_response(job_id, user.id)


@router.get("/jobs", response_model=List[VideoJobResponse])
async def list_video_jobs(
    limit: int = Query(default=20, ge=1, le=50),
    user=Depends(_resolve_authenticated_user),
):
    with db.get_db_context() as session:
        jobs = repository.list_user_video_jobs(session, user.id, limit=limit)
        job_ids = [j.id for j in jobs]
    return [_build_job_response(jid, user.id) for jid in job_ids]


@router.get("/{job_id}", response_model=VideoJobResponse)
async def get_video_job_status(
    job_id: str,
    user=Depends(_resolve_authenticated_user),
):
    return _build_job_response(job_id, user.id)


@router.get("/{job_id}/progress")
async def stream_video_job_progress(
    job_id: str,
    raw_req: Request,
    user=Depends(_resolve_authenticated_user),
    manager: VideoJobManager = Depends(get_video_job_manager),
):
    """Streams live video generation stage & progress updates over Server-Sent Events (SSE)."""
    # Verify ownership upfront
    initial = _build_job_response(job_id, user.id)

    async def event_generator():
        first_payload = {
            "job_id": initial.job_id,
            "status": initial.status,
            "progress": initial.progress,
            "stage_message": initial.stage_message,
            "error": initial.error,
        }
        yield f"data: {json.dumps(first_payload)}\n\n"
        if initial.status in TERMINAL_STATES:
            return

        loop = asyncio.get_running_loop()
        queue = manager.subscribe(job_id, loop)
        try:
            while True:
                if await raw_req.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=10.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("status") in TERMINAL_STATES:
                        break
                except asyncio.TimeoutError:
                    # Heartbeat + authoritative DB check
                    with db.get_db_context() as session:
                        j = repository.get_video_job(session, job_id, user_id=user.id)
                        if not j:
                            break
                        snap = {
                            "job_id": j.id,
                            "status": j.status,
                            "progress": round(float(j.progress or 0.0), 1),
                            "stage_message": j.stage_message or "",
                            "error": j.error,
                        }
                    yield f"data: {json.dumps(snap)}\n\n"
                    if snap["status"] in TERMINAL_STATES:
                        break
        finally:
            manager.unsubscribe(job_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{job_id}/result")
async def get_video_job_result(
    job_id: str,
    asset: str = Query(default="video", pattern="^(video|vtt|srt)$"),
    user=Depends(_resolve_authenticated_user),
):
    """Authenticated, ownership-verified delivery of generated MP4 or subtitles."""
    asset_type_map = {
        "video": ("final_video", "video/mp4", f"thetawise_{job_id[:8]}.mp4"),
        "vtt": ("subtitles_vtt", "text/vtt; charset=utf-8", f"thetawise_{job_id[:8]}.vtt"),
        "srt": ("subtitles_srt", "application/x-subrip; charset=utf-8", f"thetawise_{job_id[:8]}.srt"),
    }
    db_type, media_type, filename = asset_type_map[asset]

    with db.get_db_context() as session:
        job = repository.get_video_job(session, job_id, user_id=user.id)
        if not job:
            raise HTTPException(status_code=404, detail="Video job not found.")
        if asset == "video" and job.status != "completed":
            raise HTTPException(status_code=409, detail=f"Video is not ready yet (current status: {job.status}).")

        lesson = repository.get_video_lesson_by_job_id(session, job.id)
        if not lesson:
            raise HTTPException(status_code=404, detail="Video lesson record not found.")

        assets = repository.list_lesson_assets(session, lesson.id, asset_type=db_type)
        if not assets:
            raise HTTPException(status_code=404, detail=f"Requested asset '{asset}' not found for this lesson.")
        rel_path = assets[-1].storage_path

    storage = VideoStorage()
    try:
        full_path = storage.resolve_safe_path(rel_path)
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=403, detail=str(exc))

    if not full_path.is_file():
        raise HTTPException(status_code=404, detail="Stored video asset file is missing on disk.")

    return FileResponse(path=str(full_path), media_type=media_type, filename=filename)


@router.post("/{job_id}/regenerate", response_model=VideoJobResponse, status_code=202)
async def regenerate_video_lesson(
    job_id: str,
    req: VideoRegenerateRequest,
    user=Depends(_resolve_authenticated_user),
    manager: VideoJobManager = Depends(get_video_job_manager),
):
    """Regenerates an existing lesson with updated level, language, format, or style."""
    with db.get_db_context() as session:
        job = repository.get_video_job(session, job_id, user_id=user.id)
        if not job:
            raise HTTPException(status_code=404, detail="Video job not found.")
        if not job.request_json:
            raise HTTPException(status_code=400, detail="Original request parameters unavailable for regeneration.")
        prev_req = VideoGenerateRequest.model_validate_json(job.request_json)

    updates = req.model_dump(exclude_none=True)
    new_req = prev_req.model_copy(update=updates)
    _enforce_tier_and_quota(user, new_req)

    # Keep verified solution checkpoint if only pedagogy/language/format changed
    reused_cp = {"solution_ready": True}
    manager.submit_job(
        user_id=user.id,
        request=new_req,
        existing_job_id=job_id,
        existing_checkpoint=reused_cp,
    )
    return _build_job_response(job_id, user.id)


@router.delete("/{job_id}")
async def delete_video_lesson(
    job_id: str,
    user=Depends(_resolve_authenticated_user),
    manager: VideoJobManager = Depends(get_video_job_manager),
):
    """Cancels active rendering (if running) and deletes the job, DB records, and stored files."""
    with db.get_db_context() as session:
        job = repository.get_video_job(session, job_id, user_id=user.id)
        if not job:
            raise HTTPException(status_code=404, detail="Video job not found.")

    manager.cancel_job(job_id, user_id=user.id)

    storage = VideoStorage()
    storage.delete_job_files(job_id)

    with db.get_db_context() as session:
        deleted = repository.delete_video_job(session, job_id, user_id=user.id)

    return {"deleted": deleted, "job_id": job_id}


@router.post("/{job_id}/ask-step", response_model=AskAboutStepResponse)
async def ask_about_video_step(
    job_id: str,
    req: AskAboutStepRequest,
    raw_req: Request,
    user=Depends(_resolve_authenticated_user),
    manager: VideoJobManager = Depends(get_video_job_manager),
):
    """
    Contextual "Ask About This Step" ("Why did we do this?") AI Teacher endpoint.
    Receives the verified solution, selected scene/step, and previous/next steps.
    """
    client_ip = get_client_ip(raw_req)
    is_limited, retry_after = limiter.check_rate_limit(f"video_ask:{user.id}", max_requests=25, window_seconds=60)
    if is_limited:
        raise HTTPException(status_code=429, detail=f"Too many questions. Please wait {retry_after}s.")

    clean_q = sanitize_input_text(req.question, max_len=1500, field_name="Question")
    is_inj, pat = detect_prompt_injection(clean_q)
    if is_inj:
        log_security_event("VIDEO_ASK_INJECTION_BLOCKED", "ALERT", client_ip, f"/api/video/{job_id}/ask-step", {"pattern": pat})
        raise HTTPException(status_code=400, detail="Adversarial prompt pattern detected.")

    with db.get_db_context() as session:
        job = repository.get_video_job(session, job_id, user_id=user.id)
        if not job:
            raise HTTPException(status_code=404, detail="Video job not found.")
        lesson = repository.get_video_lesson_by_job_id(session, job.id)
        if not lesson or not lesson.solution_json:
            raise HTTPException(status_code=409, detail="Solution context is not yet available for this lesson.")
        solution = NormalizedSolution.model_validate_json(lesson.solution_json)
        scene_script = SceneScript.from_json(lesson.scene_script_json) if lesson.scene_script_json else None

    resp = await asyncio.to_thread(
        manager.orchestrator.ask_about_step,
        job_id,
        clean_q,
        solution,
        scene_script,
        req.scene_id,
        req.step_id,
        req.language,
    )
    resp.answer = sanitize_ai_response(resp.answer)
    return resp
