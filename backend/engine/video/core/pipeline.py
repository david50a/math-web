"""
Resumable Stage-by-Stage Video Generation Pipeline
==================================================

Executes:
  solving -> planning -> generating_audio -> synchronizing
  -> rendering_math / rendering_motion (with per-scene caching & checkpointing)
  -> composing -> completed

Saves intermediate checkpoints so interrupted or failed jobs can resume without
restarting completed stages.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from ..adapters import AxiomAdapter, LLMAdapter
from ..audio import AudioMixer, AudioSynchronizer, TTSEngine
from ..composer import ComposedVideoResult, FFmpegComposer
from ..config import VideoEngineConfig, get_video_config
from ..models.api_schema import VideoGenerateRequest
from ..models.lesson_schema import LessonPlan
from ..models.scene_schema import RendererBackend, SceneScript
from ..models.solution_schema import NormalizedSolution
from ..planning import ScenePlanner, TeachingPlanner
from ..renderers import HybridRendererRouter, RenderResult, SubtitleRenderer
from ..storage import VideoStorage
from ..validation import validate_scene_script, validate_solution


class PipelineCancelledError(RuntimeError):
    """Raised when a job is cancelled mid-pipeline."""


class PipelineResult(BaseModel):
    solution: NormalizedSolution
    lesson_plan: LessonPlan
    scene_script: SceneScript
    composed: ComposedVideoResult
    scene_clips: List[RenderResult] = Field(default_factory=list)
    mixed_audio_path: str
    checkpoint: Dict[str, Any] = Field(default_factory=dict)


ProgressCallback = Callable[[str, float, str, Optional[Dict[str, Any]]], None]
CancelCheck = Callable[[], bool]


class VideoPipeline:
    """Modular, resumable, dependency-injected pipeline for ThetaWise Video Engine."""

    def __init__(
        self,
        config: Optional[VideoEngineConfig] = None,
        storage: Optional[VideoStorage] = None,
        axiom_adapter: Optional[AxiomAdapter] = None,
        llm_adapter: Optional[LLMAdapter] = None,
        teaching_planner: Optional[TeachingPlanner] = None,
        scene_planner: Optional[ScenePlanner] = None,
        tts_engine: Optional[TTSEngine] = None,
        audio_sync: Optional[AudioSynchronizer] = None,
        audio_mixer: Optional[AudioMixer] = None,
        subtitle_renderer: Optional[SubtitleRenderer] = None,
        renderer_router: Optional[HybridRendererRouter] = None,
        composer: Optional[FFmpegComposer] = None,
    ) -> None:
        self.config = config or get_video_config()
        self.storage = storage or VideoStorage(config=self.config)
        self.axiom = axiom_adapter or AxiomAdapter()
        self.llm = llm_adapter or LLMAdapter(config=self.config)
        self.teaching_planner = teaching_planner or TeachingPlanner(llm_adapter=self.llm)
        self.scene_planner = scene_planner or ScenePlanner(config=self.config)
        self.tts = tts_engine or TTSEngine(config=self.config)
        self.audio_sync = audio_sync or AudioSynchronizer(tts_engine=self.tts, config=self.config)
        self.audio_mixer = audio_mixer or AudioMixer(config=self.config)
        self.subtitle_renderer = subtitle_renderer or SubtitleRenderer()
        self.renderer_router = renderer_router or HybridRendererRouter(config=self.config)
        self.composer = composer or FFmpegComposer(config=self.config)

    def run(
        self,
        job_id: str,
        request: VideoGenerateRequest,
        existing_checkpoint: Optional[Dict[str, Any]] = None,
        on_progress: Optional[ProgressCallback] = None,
        is_cancelled: Optional[CancelCheck] = None,
    ) -> PipelineResult:
        """Executes the full pipeline (or resumes from `existing_checkpoint`)."""
        job_dir = self.storage.get_job_dir(job_id)
        checkpoint: Dict[str, Any] = dict(existing_checkpoint or {})

        def _emit(status: str, progress: float, message: str) -> None:
            if is_cancelled and is_cancelled():
                raise PipelineCancelledError("Video generation cancelled by user.")
            if on_progress:
                on_progress(status, progress, message, dict(checkpoint))

        # ── STAGE 1: SOLVING ─────────────────────────────────────────────────
        _emit("solving", 8.0, "Solving and verifying exercise with Axiom Engine...")
        sol_file = job_dir / "solution.json"
        if checkpoint.get("solution_ready") and sol_file.is_file():
            solution = NormalizedSolution.model_validate_json(sol_file.read_text(encoding="utf-8"))
        else:
            if request.solved_payload:
                if "domain" in request.solved_payload and "verification" in request.solved_payload:
                    solution = self.axiom.adapt_domain_result(request.solved_payload)
                else:
                    solution = self.axiom.adapt_equation_solution_payload(request.solved_payload)
            else:
                solution = self.axiom.solve(request.problem, domain_hint=request.domain_hint)
            s_val = validate_solution(solution)
            if not s_val.is_valid:
                raise ValueError(f"Axiom solution validation failed: {'; '.join(s_val.errors)}")
            sol_file.write_text(solution.model_dump_json(indent=2), encoding="utf-8")
            checkpoint["solution_ready"] = True

        # ── STAGE 2: PLANNING ────────────────────────────────────────────────
        _emit("planning", 20.0, "Planning pedagogical sequence and Scene DSL...")
        lesson_file = job_dir / "lesson_plan.json"
        script_file = job_dir / "scene_script.json"

        if checkpoint.get("planning_ready") and lesson_file.is_file() and script_file.is_file():
            lesson_plan = LessonPlan.model_validate_json(lesson_file.read_text(encoding="utf-8"))
            scene_script = SceneScript.from_json(script_file.read_text(encoding="utf-8"))
        else:
            lesson_plan = self.teaching_planner.plan(
                solution=solution,
                explanation_level=request.explanation_level,
                language=request.language,
                target_duration_sec=request.target_duration_sec,
                use_llm=request.use_llm,
            )
            scene_script = self.scene_planner.build_scene_script(
                lesson_plan=lesson_plan,
                solution=solution,
                video_format=request.video_format,
                quality=request.quality,
                style_name=request.style,
                enable_remotion=request.enable_remotion,
            )
            lesson_file.write_text(lesson_plan.model_dump_json(indent=2), encoding="utf-8")
            script_file.write_text(scene_script.to_json(), encoding="utf-8")
            checkpoint["planning_ready"] = True

        # ── STAGE 3 & 4: AUDIO GENERATION & SYNCHRONIZATION ──────────────────
        _emit("generating_audio", 32.0, "Generating teacher voice narration...")
        audio_dir = job_dir / "audio"
        subs_dir = job_dir / "subtitles"
        mixed_audio_file = audio_dir / "mixed_audio.m4a"

        if checkpoint.get("audio_synced") and mixed_audio_file.is_file() and script_file.is_file():
            scene_script = SceneScript.from_json(script_file.read_text(encoding="utf-8"))
            sub_paths = {
                "srt": str(subs_dir / "subtitles.srt"),
                "vtt": str(subs_dir / "subtitles.vtt"),
                "ass": str(subs_dir / "subtitles.ass"),
            }
        else:
            sync_report = self.audio_sync.synchronize(scene_script, output_dir=audio_dir)
            _emit("synchronizing", 42.0, "Aligning scene timeline and generating subtitles...")
            sub_paths = self.subtitle_renderer.render_all(scene_script, output_dir=subs_dir)
            mixed_out = self.audio_mixer.mix(
                narration_path=Path(sync_report.master_audio_path),
                output_path=mixed_audio_file,
                music_volume=scene_script.background_music_volume,
                target_duration_sec=sync_report.total_duration_sec,
            )
            mixed_audio_file = mixed_out
            # Persist audio-aligned SceneScript
            script_file.write_text(scene_script.to_json(), encoding="utf-8")
            checkpoint["audio_synced"] = True
            checkpoint["mixed_audio"] = str(mixed_audio_file)

        # Final pre-render DSL validation
        dsl_val = validate_scene_script(scene_script, solution=solution, config=self.config)
        if not dsl_val.is_valid:
            raise ValueError(f"Audio-aligned SceneScript failed validation: {'; '.join(dsl_val.errors)}")

        # ── STAGE 5: SCENE RENDERING (MANIM + REMOTION HYBRID + CACHING) ─────
        clips_dir = job_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        rendered_map: Dict[str, Dict[str, Any]] = dict(checkpoint.get("rendered_scenes") or {})
        rendered_clips: List[RenderResult] = []
        total_scenes = len(scene_script.scenes)

        for idx, scene in enumerate(scene_script.scenes, start=1):
            if is_cancelled and is_cancelled():
                raise PipelineCancelledError("Video generation cancelled during rendering.")

            selected = self.renderer_router.select_renderer(scene)
            stage_name = "rendering_motion" if selected.backend == RendererBackend.REMOTION else "rendering_math"
            pct = 46.0 + (38.0 * (idx - 1) / max(1, total_scenes))
            _emit(stage_name, round(pct, 1), f"Rendering scene {idx}/{total_scenes}: {scene.title}")

            clip_out = clips_dir / f"{idx:02d}_{scene.scene_id}.mp4"

            # 1) Resume from per-job checkpoint if already rendered
            if scene.scene_id in rendered_map and clip_out.is_file() and clip_out.stat().st_size > 1000:
                rendered_clips.append(RenderResult.model_validate(rendered_map[scene.scene_id]))
                continue

            # 2) Check global content-addressed scene cache
            cache_key = self.storage.scene_cache_key(
                scene_json=scene.model_dump_json(),
                width=scene_script.width,
                height=scene_script.height,
                fps=scene_script.fps,
                backend=selected.backend.value,
            )
            cached_clip = self.storage.get_cached_scene(cache_key) if self.config.cache_enabled else None
            if cached_clip is not None:
                shutil.copy2(cached_clip, clip_out)
                res = RenderResult(
                    scene_id=scene.scene_id,
                    backend=selected.backend,
                    video_path=str(clip_out),
                    duration_sec=scene.duration_sec,
                    width=scene_script.width,
                    height=scene_script.height,
                    fps=float(scene_script.fps),
                    cached=True,
                )
            else:
                res = self.renderer_router.render_scene(
                    scene=scene,
                    script=scene_script,
                    output_path=clip_out,
                    work_dir=job_dir / "_render_tmp" / scene.scene_id,
                )
                if self.config.cache_enabled:
                    try:
                        self.storage.put_cached_scene(cache_key, clip_out)
                    except Exception:
                        pass

            rendered_map[scene.scene_id] = res.model_dump()
            checkpoint["rendered_scenes"] = rendered_map
            rendered_clips.append(res)

        # Clean transient render scratch directory
        shutil.rmtree(job_dir / "_render_tmp", ignore_errors=True)

        # ── STAGE 6: FFMPEG COMPOSITION ──────────────────────────────────────
        _emit("composing", 88.0, "Composing final MP4 with audio and subtitles...")
        final_mp4 = job_dir / "final_lesson.mp4"
        composed = self.composer.compose(
            script=scene_script,
            rendered_clips=rendered_clips,
            audio_path=Path(checkpoint.get("mixed_audio", str(mixed_audio_file))),
            output_path=final_mp4,
            subtitle_ass_path=Path(sub_paths["ass"]) if Path(sub_paths["ass"]).is_file() else None,
            subtitle_srt_path=Path(sub_paths["srt"]) if Path(sub_paths["srt"]).is_file() else None,
            subtitle_vtt_path=Path(sub_paths["vtt"]) if Path(sub_paths["vtt"]).is_file() else None,
            burn_subtitles=request.burn_subtitles,
            quality=request.quality,
            work_dir=job_dir / "_compose_tmp",
        )
        shutil.rmtree(job_dir / "_compose_tmp", ignore_errors=True)

        checkpoint["composed_ready"] = True
        _emit("completed", 100.0, "Video lesson ready!")

        return PipelineResult(
            solution=solution,
            lesson_plan=lesson_plan,
            scene_script=scene_script,
            composed=composed,
            scene_clips=rendered_clips,
            mixed_audio_path=str(checkpoint.get("mixed_audio", str(mixed_audio_file))),
            checkpoint=checkpoint,
        )
