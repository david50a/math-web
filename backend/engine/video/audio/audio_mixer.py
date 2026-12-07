"""
Audio Mixer
===========

Combines synchronized narration with optional background music (looped,
ducked to configured volume, and smoothly faded in/out) using FFmpeg.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Optional

from ..config import VideoEngineConfig, get_video_config
from .tts_engine import probe_audio_duration


class AudioMixer:
    """Mixes narration track with optional background music and outputs M4A/WAV."""

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()

    def mix(
        self,
        narration_path: Path,
        output_path: Path,
        background_music_path: Optional[Path] = None,
        music_volume: float = 0.12,
        target_duration_sec: Optional[float] = None,
    ) -> Path:
        if not narration_path.is_file():
            raise FileNotFoundError(f"Narration audio not found: {narration_path}")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        dur = target_duration_sec or probe_audio_duration(narration_path, ffprobe_bin=self.config.ffprobe_bin) or 1.0
        fade_out_start = max(0.0, dur - 1.2)

        if background_music_path is not None and background_music_path.is_file() and music_volume > 0.0:
            vol = max(0.01, min(0.5, float(music_volume)))
            filter_complex = (
                f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{dur:.3f},"
                f"volume={vol:.3f},afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.3f}:d=1.2[bgm];"
                f"[0:a]aresample=44100[narr];"
                f"[narr][bgm]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[out]"
            )
            cmd = [
                self.config.ffmpeg_bin, "-y",
                "-i", str(narration_path),
                "-i", str(background_music_path),
                "-filter_complex", filter_complex,
                "-map", "[out]",
                "-ar", "44100",
                "-ac", "2",
                "-c:a", "aac",
                "-b:a", "192k",
                str(output_path),
            ]
        else:
            cmd = [
                self.config.ffmpeg_bin, "-y",
                "-i", str(narration_path),
                "-ar", "44100",
                "-ac", "2",
                "-c:a", "aac",
                "-b:a", "192k",
                str(output_path),
            ]

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
            # Clean fallback if AAC conversion fails on some build
            fallback = output_path.with_suffix(".wav")
            shutil.copy2(narration_path, fallback)
            return fallback

        return output_path
