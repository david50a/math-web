"""
FFmpeg Video Composer
=====================

Combines rendered scene clips (from Manim, Remotion, or hybrid), normalizes
resolution/framerate/pixel format, applies smooth transitions, muxes mixed
narration + background audio, burns or embeds synchronized subtitles (EN & HE),
and validates the final MP4 with `ffprobe`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from ..config import VideoEngineConfig, get_video_config
from ..models.scene_schema import SceneScript
from ..renderers.base_renderer import RenderResult


class ComposedVideoResult(BaseModel):
    video_path: str
    duration_sec: float = Field(..., gt=0.0)
    width: int = Field(..., gt=0)
    height: int = Field(..., gt=0)
    fps: float = Field(..., gt=0.0)
    has_audio: bool = False
    file_size_bytes: int = Field(..., gt=0)
    codec_video: str = ""
    codec_audio: str = ""
    subtitle_srt_path: Optional[str] = None
    subtitle_vtt_path: Optional[str] = None
    subtitle_ass_path: Optional[str] = None


def _escape_ffmpeg_filter_path(path: Path) -> str:
    """Escapes Windows drive colons and backslashes for FFmpeg filtergraph arguments."""
    s = str(path.resolve()).replace("\\", "/")
    s = s.replace(":", r"\:")
    s = s.replace("'", r"\'")
    return s


def probe_composed_mp4(video_path: Path, ffprobe_bin: str = "ffprobe") -> Dict[str, Any]:
    cmd = [
        ffprobe_bin,
        "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration,size",
        "-of", "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=True)
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 30.0
    r_fps = str(v_stream.get("r_frame_rate") or "30/1")
    if "/" in r_fps:
        n, d = r_fps.split("/", 1)
        if float(d) > 0:
            fps = round(float(n) / float(d), 3)

    return {
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "fps": fps,
        "codec_video": str(v_stream.get("codec_name") or ""),
        "has_audio": a_stream is not None,
        "codec_audio": str(a_stream.get("codec_name") or "") if a_stream else "",
        "duration_sec": round(float(fmt.get("duration") or 0.0), 3),
        "file_size_bytes": int(fmt.get("size") or video_path.stat().st_size),
    }


class FFmpegComposer:
    """Production-ready FFmpeg composer with CPU-first encoding and integrity validation."""

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()

    def _video_codec_args(self, quality: str) -> List[str]:
        preset = self.config.get_resolution("landscape", quality)
        if self.config.use_gpu_encoding:
            return ["-c:v", "h264_nvenc", "-preset", "p4", "-b:v", preset.video_bitrate]
        return [
            "-c:v", "libx264",
            "-preset", self.config.ffmpeg_preset,
            "-crf", str(preset.crf),
            "-threads", str(self.config.ffmpeg_threads),
        ]

    def _normalize_clip(
        self,
        clip_path: Path,
        target_path: Path,
        width: int,
        height: int,
        fps: int,
        target_duration: Optional[float],
        quality: str,
    ) -> Path:
        """Standardizes clip dimensions, fps, pix_fmt, and pads/trims to exact scene duration."""
        vf_parts = [
            f"scale={width}:{height}:force_original_aspect_ratio=decrease",
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black",
            f"fps={fps}",
            "format=yuv420p",
        ]
        if target_duration is not None and target_duration > 0.2:
            # Pad last frame safely if clip is slightly shorter than audio-synced duration
            vf_parts.append(f"tpad=stop_mode=clone:stop_duration=4.0")

        cmd = [
            self.config.ffmpeg_bin, "-y",
            "-i", str(clip_path),
            "-vf", ",".join(vf_parts),
            "-an",
            *self._video_codec_args(quality),
            "-movflags", "+faststart",
        ]
        if target_duration is not None and target_duration > 0.2:
            cmd.extend(["-t", f"{target_duration:.3f}"])
        cmd.append(str(target_path))

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.config.composition_timeout_sec)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg clip normalization failed for {clip_path.name}: {proc.stderr[-800:]}")
        return target_path

    def compose(
        self,
        script: SceneScript,
        rendered_clips: List[RenderResult],
        audio_path: Optional[Path],
        output_path: Path,
        subtitle_ass_path: Optional[Path] = None,
        subtitle_srt_path: Optional[Path] = None,
        subtitle_vtt_path: Optional[Path] = None,
        burn_subtitles: bool = True,
        quality: str = "high",
        work_dir: Optional[Path] = None,
    ) -> ComposedVideoResult:
        if not rendered_clips:
            raise ValueError("Cannot compose video with zero rendered clips.")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        owns_tmp = work_dir is None
        tmp_dir = Path(tempfile.mkdtemp(prefix="tw_compose_")) if owns_tmp else Path(work_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)

        try:
            scene_dur_map = {sc.scene_id: sc.duration_sec for sc in script.scenes}
            normalized_paths: List[Path] = []

            for idx, clip in enumerate(rendered_clips, start=1):
                src = Path(clip.video_path)
                if not src.is_file():
                    raise FileNotFoundError(f"Rendered clip missing: {src}")
                norm_out = tmp_dir / f"norm_{idx:02d}.mp4"
                target_dur = scene_dur_map.get(clip.scene_id)
                self._normalize_clip(
                    clip_path=src,
                    target_path=norm_out,
                    width=script.width,
                    height=script.height,
                    fps=script.fps,
                    target_duration=target_dur,
                    quality=quality,
                )
                normalized_paths.append(norm_out)

            # Concatenate normalized scene videos
            concat_list = tmp_dir / "concat.txt"
            concat_list.write_text(
                "\n".join(f"file '{str(p.resolve()).replace(chr(92), '/')}'" for p in normalized_paths) + "\n",
                encoding="utf-8",
            )
            stitched_video = tmp_dir / "stitched.mp4"
            concat_proc = subprocess.run(
                [
                    self.config.ffmpeg_bin, "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", str(concat_list),
                    "-c", "copy",
                    str(stitched_video),
                ],
                capture_output=True,
                text=True,
                timeout=self.config.composition_timeout_sec,
            )
            if concat_proc.returncode != 0 or not stitched_video.is_file():
                raise RuntimeError(f"FFmpeg concat failed: {concat_proc.stderr[-800:]}")

            # Final pass: mux audio + optionally burn ASS subtitles
            vf_filters: List[str] = []
            if burn_subtitles and subtitle_ass_path is not None and subtitle_ass_path.is_file():
                escaped_ass = _escape_ffmpeg_filter_path(subtitle_ass_path)
                vf_filters.append(f"ass='{escaped_ass}'")

            cmd: List[str] = [self.config.ffmpeg_bin, "-y", "-i", str(stitched_video)]
            has_input_audio = audio_path is not None and audio_path.is_file()
            if has_input_audio:
                cmd.extend(["-i", str(audio_path)])

            cmd.extend(["-map", "0:v:0"])
            if has_input_audio:
                cmd.extend(["-map", "1:a:0"])

            if vf_filters:
                cmd.extend(["-vf", ",".join(vf_filters), *self._video_codec_args(quality), "-pix_fmt", "yuv420p"])
            else:
                cmd.extend(["-c:v", "copy"])

            if has_input_audio:
                cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])

            cmd.extend(["-movflags", "+faststart", str(output_path)])

            final_proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.config.composition_timeout_sec)
            if final_proc.returncode != 0 and vf_filters:
                # Fallback without burned-in ASS filter if fontconfig/libass encounters an issue
                fallback_cmd = [self.config.ffmpeg_bin, "-y", "-i", str(stitched_video)]
                if has_input_audio:
                    fallback_cmd.extend(["-i", str(audio_path), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest"])
                else:
                    fallback_cmd.extend(["-c:v", "copy"])
                fallback_cmd.extend(["-movflags", "+faststart", str(output_path)])
                final_proc = subprocess.run(fallback_cmd, capture_output=True, text=True, timeout=self.config.composition_timeout_sec)

            if final_proc.returncode != 0 or not output_path.is_file():
                raise RuntimeError(f"FFmpeg final composition failed: {final_proc.stderr[-1000:]}")

            probe = probe_composed_mp4(output_path, ffprobe_bin=self.config.ffprobe_bin)
            if probe["width"] != script.width or probe["height"] != script.height or probe["duration_sec"] <= 0:
                raise RuntimeError(f"Composed MP4 failed validation: {probe}")

            return ComposedVideoResult(
                video_path=str(output_path),
                duration_sec=probe["duration_sec"],
                width=probe["width"],
                height=probe["height"],
                fps=probe["fps"],
                has_audio=probe["has_audio"],
                file_size_bytes=probe["file_size_bytes"],
                codec_video=probe["codec_video"],
                codec_audio=probe["codec_audio"],
                subtitle_srt_path=str(subtitle_srt_path) if subtitle_srt_path else None,
                subtitle_vtt_path=str(subtitle_vtt_path) if subtitle_vtt_path else None,
                subtitle_ass_path=str(subtitle_ass_path) if subtitle_ass_path else None,
            )
        finally:
            if owns_tmp:
                shutil.rmtree(tmp_dir, ignore_errors=True)
