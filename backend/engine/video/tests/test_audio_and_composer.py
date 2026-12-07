"""Phase 5 tests: TTS, AudioSynchronizer, AudioMixer, RTL SubtitleRenderer, and FFmpegComposer."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters import AxiomAdapter, LLMAdapter
from engine.video.audio import (
    AudioMixer,
    AudioSynchronizer,
    SyntheticFallbackTTSProvider,
    TTSEngine,
    probe_audio_duration,
    write_silence_wav,
)
from engine.video.composer import FFmpegComposer
from engine.video.models import ExplanationLevel, LanguageCode, RendererBackend, VideoFormat
from engine.video.planning import ScenePlanner, TeachingPlanner
from engine.video.renderers.base_renderer import RenderResult
from engine.video.renderers.subtitle_renderer import SubtitleRenderer


def _make_dummy_clip(output_path: Path, width: int, height: int, fps: int, duration: float, color: str) -> RenderResult:
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"color=c={color}:s={width}x{height}:r={fps}:d={duration:.2f}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
        str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True, timeout=20)
    return RenderResult(
        scene_id=output_path.stem,
        backend=RendererBackend.MANIM,
        video_path=str(output_path),
        duration_sec=duration,
        width=width,
        height=height,
        fps=float(fps),
    )


class TestAudioSubtitlesAndComposer(unittest.TestCase):
    def test_audio_sync_rtl_subtitles_mixer_and_compose(self) -> None:
        adapter = AxiomAdapter()
        sol = adapter.solve("x^2 - 5x + 6 = 0")
        planner = TeachingPlanner(llm_adapter=LLMAdapter(disable_remote=True))
        scene_planner = ScenePlanner()

        # Test Hebrew RTL subtitles + audio sync + FFmpeg composition
        plan_he = planner.plan(sol, ExplanationLevel.INTERMEDIATE, LanguageCode.HE, use_llm=False)
        script = scene_planner.build_scene_script(
            plan_he,
            sol,
            video_format=VideoFormat.LANDSCAPE,
            quality="low",
        )
        # Keep 2 scenes for fast composition test
        script.scenes = script.scenes[:2]
        script.recalculate_timeline()

        with tempfile.TemporaryDirectory(prefix="tw_p5_") as tmp:
            tmp_dir = Path(tmp)
            tts = TTSEngine(providers=[SyntheticFallbackTTSProvider()], cache_dir=tmp_dir / "cache")
            sync = AudioSynchronizer(tts_engine=tts)
            report = sync.synchronize(script, output_dir=tmp_dir / "audio")

            self.assertTrue(Path(report.master_audio_path).is_file())
            self.assertEqual(len(report.tracks), 2)
            self.assertGreater(report.total_duration_sec, 3.0)
            self.assertAlmostEqual(report.total_duration_sec, script.total_duration_sec, delta=0.2)

            # Verify scene start times match sequential actual audio durations
            self.assertEqual(script.scenes[0].start_time_sec, 0.0)
            self.assertAlmostEqual(
                script.scenes[1].start_time_sec,
                script.scenes[0].duration_sec,
                delta=0.05,
            )

            # Verify Hebrew RTL subtitles (SRT, VTT, ASS)
            sub_renderer = SubtitleRenderer()
            sub_paths = sub_renderer.render_all(script, tmp_dir / "subs")
            srt_txt = Path(sub_paths["srt"]).read_text(encoding="utf-8")
            vtt_txt = Path(sub_paths["vtt"]).read_text(encoding="utf-8")
            ass_txt = Path(sub_paths["ass"]).read_text(encoding="utf-8")
            self.assertIn("\u202b", srt_txt)  # RLE marker for Hebrew RTL
            self.assertTrue(vtt_txt.startswith("WEBVTT"))
            self.assertIn(",177\n", ass_txt)  # Hebrew ASS codepage hint

            # Mix narration with a synthetic background music WAV
            bgm_wav = tmp_dir / "bgm.wav"
            write_silence_wav(bgm_wav, 2.0)
            mixer = AudioMixer()
            mixed_path = mixer.mix(
                narration_path=Path(report.master_audio_path),
                output_path=tmp_dir / "mixed.m4a",
                background_music_path=bgm_wav,
                music_volume=0.1,
                target_duration_sec=report.total_duration_sec,
            )
            self.assertTrue(mixed_path.is_file())
            self.assertGreater(probe_audio_duration(mixed_path), 2.5)

            # Generate two fast dummy scene clips and compose with audio + burned subtitles
            clips = []
            for idx, sc in enumerate(script.scenes):
                clip_file = tmp_dir / f"{sc.scene_id}.mp4"
                clip = _make_dummy_clip(
                    clip_file,
                    width=script.width,
                    height=script.height,
                    fps=script.fps,
                    duration=sc.duration_sec,
                    color="0x0B0F17" if idx == 0 else "0x131A26",
                )
                clip.scene_id = sc.scene_id
                clips.append(clip)

            composer = FFmpegComposer()
            final_mp4 = tmp_dir / "composed_lesson.mp4"
            composed = composer.compose(
                script=script,
                rendered_clips=clips,
                audio_path=mixed_path,
                output_path=final_mp4,
                subtitle_ass_path=Path(sub_paths["ass"]),
                subtitle_srt_path=Path(sub_paths["srt"]),
                subtitle_vtt_path=Path(sub_paths["vtt"]),
                burn_subtitles=True,
                quality="low",
            )
            self.assertTrue(final_mp4.is_file())
            self.assertEqual(composed.width, script.width)
            self.assertEqual(composed.height, script.height)
            self.assertTrue(composed.has_audio)
            self.assertAlmostEqual(composed.duration_sec, script.total_duration_sec, delta=0.5)


if __name__ == "__main__":
    unittest.main()
