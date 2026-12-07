"""Pydantic request & response schemas for the ThetaWise Video Engine REST & SSE API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .lesson_schema import ExplanationLevel, LanguageCode
from .scene_schema import VideoFormat


class VideoGenerateRequest(BaseModel):
    problem: str = Field(..., min_length=1, max_length=2000, description="Exercise or equation to explain.")
    domain_hint: Optional[str] = Field(default=None, description="Optional domain hint (algebra, calculus, physics, etc.).")
    explanation_level: ExplanationLevel = Field(default=ExplanationLevel.INTERMEDIATE)
    language: LanguageCode = Field(default=LanguageCode.EN)
    video_format: VideoFormat = Field(default=VideoFormat.LANDSCAPE)
    quality: str = Field(default="medium", pattern="^(low|medium|high)$")
    style: str = Field(default="thetawise_dark", max_length=64)
    target_duration_sec: Optional[float] = Field(default=None, ge=15.0, le=300.0)
    enable_remotion: bool = Field(default=False)
    burn_subtitles: bool = Field(default=True)
    use_llm: bool = Field(default=True)
    solved_payload: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional pre-solved `/api/solve` or `/api/axiom/solve` payload to reuse without re-solving.",
    )


class VideoRegenerateRequest(BaseModel):
    explanation_level: Optional[ExplanationLevel] = None
    language: Optional[LanguageCode] = None
    video_format: Optional[VideoFormat] = None
    quality: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    style: Optional[str] = Field(default=None, max_length=64)
    target_duration_sec: Optional[float] = Field(default=None, ge=15.0, le=300.0)
    enable_remotion: Optional[bool] = None
    burn_subtitles: Optional[bool] = None
    use_llm: Optional[bool] = None


class SceneSummaryItem(BaseModel):
    scene_id: str
    order: int
    title: str
    phase_label: str
    start_time_sec: float
    duration_sec: float
    narration: str
    step_refs: List[str] = Field(default_factory=list)
    formula_latex: Optional[str] = None
    backend: str = "manim"


class VideoJobResponse(BaseModel):
    job_id: str
    status: str
    progress: float
    stage_message: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    problem: Optional[str] = None
    language: str = "en"
    format: str = "landscape"
    explanation_level: str = "intermediate"
    duration_sec: float = 0.0
    result_url: Optional[str] = None
    subtitles_vtt_url: Optional[str] = None
    subtitles_srt_url: Optional[str] = None
    lesson_title: Optional[str] = None
    learning_objectives: List[str] = Field(default_factory=list)
    prior_knowledge: List[str] = Field(default_factory=list)
    final_answer: Optional[str] = None
    final_answer_latex: Optional[str] = None
    scenes: List[SceneSummaryItem] = Field(default_factory=list)
    steps: List[Dict[str, Any]] = Field(default_factory=list)


class AskAboutStepRequest(BaseModel):
    question: str = Field(default="Why did we do this?", min_length=1, max_length=1500)
    scene_id: Optional[str] = None
    step_id: Optional[str] = None
    language: Optional[LanguageCode] = None


class AskAboutStepResponse(BaseModel):
    job_id: str
    scene_id: Optional[str] = None
    step_id: Optional[str] = None
    question: str
    answer: str
    step_title: Optional[str] = None
    step_latex: Optional[str] = None
    provider: str = "fallback"
