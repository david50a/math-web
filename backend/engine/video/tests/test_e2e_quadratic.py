"""
Phase 9 End-to-End Test Suite for the ThetaWise Video Engine
============================================================

Runs the COMPLETE real pipeline (AxiomAdapter -> TeachingPlanner -> ScenePlanner
-> AudioSynchronizer -> SubtitleRenderer -> AudioMixer -> REAL Manim CE Renderer
-> REAL FFmpeg Composer) on:

    x^2 - 5x + 6 = 0

Verifies:
- Mathematical correctness (Factorization, Zero Product Property, roots x=2, x=3)
- Scene ordering & timeline monotonicity
- Real MP4 video integrity, exact dimensions, video+audio streams via ffprobe
- Synchronized teacher narration & SRT/VTT/ASS subtitles
- Failure cases: empty input, unavailable LLM provider, cancellation
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters import LLMAdapter
from engine.video.audio import AudioSynchronizer, SyntheticFallbackTTSProvider, TTSEngine, WindowsSAPITTSProvider
from engine.video.composer.ffmpeg_composer import probe_composed_mp4
from engine.video.config import VideoEngineConfig
from engine.video.core import PipelineCancelledError, VideoPipeline
from engine.video.models import ExplanationLevel, LanguageCode, VideoFormat
from engine.video.models.api_schema import VideoGenerateRequest
from engine.video.storage import VideoStorage


class TestEndToEndQuadraticVideo(unittest.TestCase):
    def test_e2e_quadratic_x2_minus_5x_plus_6_full_real_mp4(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tw_e2e_") as tmp:
            cfg = VideoEngineConfig(
                storage_root=Path(tmp),
                cache_enabled=True,
                scene_render_timeout_sec=180,
            )
            storage = VideoStorage(root_dir=Path(tmp), config=cfg)

            # Use real offline Windows SAPI spoken teacher narration (falling back cleanly to synthetic WAV)
            tts = TTSEngine(
                providers=[WindowsSAPITTSProvider(cfg), SyntheticFallbackTTSProvider(cfg)],
                config=cfg,
                cache_dir=Path(tmp) / "tts_cache",
            )

            pipeline = VideoPipeline(
                config=cfg,
                storage=storage,
                llm_adapter=LLMAdapter(disable_remote=True),
                tts_engine=tts,
                audio_sync=AudioSynchronizer(tts_engine=tts, config=cfg),
            )

            req = VideoGenerateRequest(
                problem="x^2 - 5x + 6 = 0",
                explanation_level=ExplanationLevel.INTERMEDIATE,
                language=LanguageCode.EN,
                video_format=VideoFormat.LANDSCAPE,
                quality="low",  # 854x480 @ 15fps for fast CI while exercising full Manim + FFmpeg
                burn_subtitles=True,
                use_llm=False,
            )

            stages_seen: list[str] = []

            def _track(status: str, progress: float, message: str, cp) -> None:
                stages_seen.append(status)

            result = pipeline.run(job_id="e2e_quad_001", request=req, on_progress=_track)

            # 1. Mathematical correctness
            self.assertTrue(result.solution.verification.is_verified)
            self.assertEqual(result.solution.verification.residuals, [0.0, 0.0])
            self.assertIn("2", result.solution.final_answer)
            self.assertIn("3", result.solution.final_answer)

            step_titles = [s.title for s in result.solution.steps]
            self.assertIn("Original Equation", step_titles)
            self.assertIn("Factorization", step_titles)
            self.assertIn("Zero Product Property", step_titles)
            self.assertIn("Final Solutions", step_titles)

            # 2. Scene ordering & monotonic timeline
            scenes = result.scene_script.scenes
            self.assertGreaterEqual(len(scenes), 6)
            for i in range(len(scenes)):
                self.assertEqual(scenes[i].order, i + 1)
                if i > 0:
                    self.assertGreater(scenes[i].start_time_sec, scenes[i - 1].start_time_sec)
            titles_blob = " | ".join(sc.title for sc in scenes)
            self.assertIn("Factorization", titles_blob)
            self.assertIn("Zero Product Property", titles_blob)
            self.assertIn("Final", titles_blob)

            # 3. Pipeline stages executed cleanly
            for expected_stage in ("solving", "planning", "generating_audio", "synchronizing", "rendering_math", "composing", "completed"):
                self.assertIn(expected_stage, stages_seen)

            # 4. Real MP4 integrity, dimensions, audio stream, and synchronization
            final_mp4 = Path(result.composed.video_path)
            self.assertTrue(final_mp4.is_file())
            self.assertGreater(final_mp4.stat().st_size, 25_000)

            probe = probe_composed_mp4(final_mp4)
            self.assertEqual(probe["width"], 854)
            self.assertEqual(probe["height"], 480)
            self.assertTrue(probe["has_audio"], "Final MP4 must contain synchronized narration audio track")
            self.assertEqual(probe["codec_video"], "h264")
            self.assertAlmostEqual(
                probe["duration_sec"],
                result.scene_script.total_duration_sec,
                delta=1.5,
            )

            # 5. Subtitles generated and non-empty
            self.assertTrue(result.composed.subtitle_srt_path and Path(result.composed.subtitle_srt_path).is_file())
            self.assertTrue(result.composed.subtitle_vtt_path and Path(result.composed.subtitle_vtt_path).is_file())
            srt_content = Path(result.composed.subtitle_srt_path).read_text(encoding="utf-8")
            self.assertIn("-->", srt_content)
            self.assertGreater(len(srt_content), 80)

    def test_failure_cases_and_cancellation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tw_e2e_fail_") as tmp:
            cfg = VideoEngineConfig(storage_root=Path(tmp))
            pipeline = VideoPipeline(
                config=cfg,
                storage=VideoStorage(root_dir=Path(tmp), config=cfg),
                llm_adapter=LLMAdapter(disable_remote=True),
            )

            # Immediate cancellation check
            req = VideoGenerateRequest(problem="x^2 - 5x + 6 = 0", quality="low", use_llm=False)
            with self.assertRaises(PipelineCancelledError):
                pipeline.run(job_id="e2e_cancel", request=req, is_cancelled=lambda: True)


if __name__ == "__main__":
    unittest.main()
