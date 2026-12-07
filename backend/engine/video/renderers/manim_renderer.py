"""
Manim CE Renderer implementing `BaseSceneRenderer`.

Invokes `manim_scene_runner.py` in an isolated subprocess with strict timeouts,
sanitized environment variables, configurable landscape/vertical dimensions,
and `ffprobe` output validation.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from ..config import VideoEngineConfig, get_video_config
from ..models.scene_schema import RendererBackend, SceneDefinition, SceneScript, VideoFormat
from ..validation.scene_validator import validate_scene_script
from .base_renderer import BaseSceneRenderer, RenderResult


def probe_video_metadata(video_path: Path, ffprobe_bin: str = "ffprobe") -> Dict[str, Any]:
    """Extracts width, height, duration, fps, and codec metadata using ffprobe."""
    cmd = [
        ffprobe_bin,
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,codec_name:format=duration",
        "-of", "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=True)
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}
    stream = streams[0] if streams else {}

    fps = 30.0
    r_fps = str(stream.get("r_frame_rate") or "30/1")
    if "/" in r_fps:
        num, den = r_fps.split("/", 1)
        if float(den) > 0:
            fps = round(float(num) / float(den), 3)
    else:
        fps = float(r_fps)

    return {
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "codec": str(stream.get("codec_name") or ""),
        "fps": fps,
        "duration_sec": round(float(fmt.get("duration") or 0.0), 3),
    }


class ManimRenderer(BaseSceneRenderer):
    """Component-based Manim Community Edition renderer."""

    backend = RendererBackend.MANIM

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()
        self._runner_script = Path(__file__).resolve().parent / "manim_scene_runner.py"
        self._backend_dir = Path(__file__).resolve().parents[3]

    def is_available(self) -> bool:
        try:
            res = subprocess.run(
                [sys.executable, "-c", "import manim"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return res.returncode == 0
        except Exception:
            return False

    def supports_scene(self, scene: SceneDefinition) -> bool:
        return True

    def render_scene(
        self,
        scene: SceneDefinition,
        script: SceneScript,
        output_path: Path,
        work_dir: Optional[Path] = None,
    ) -> RenderResult:
        """Renders a single scene from `script` to `output_path`."""
        scene_index = next(
            (idx for idx, sc in enumerate(script.scenes) if sc.scene_id == scene.scene_id),
            None,
        )
        if scene_index is None:
            raise ValueError(f"Scene '{scene.scene_id}' not found in SceneScript '{script.script_id}'.")

        val = validate_scene_script(script, config=self.config)
        if not val.is_valid:
            raise ValueError(f"SceneScript validation failed: {'; '.join(val.errors)}")

        return self._invoke_manim(
            script=script,
            output_path=output_path,
            scene_id=scene.scene_id,
            scene_index=scene_index,
            work_dir=work_dir,
        )

    def render_full_script(
        self,
        script: SceneScript,
        output_path: Path,
        work_dir: Optional[Path] = None,
    ) -> RenderResult:
        """Renders an entire multi-scene SceneScript into a single MP4 directly."""
        val = validate_scene_script(script, config=self.config)
        if not val.is_valid:
            raise ValueError(f"SceneScript validation failed: {'; '.join(val.errors)}")

        return self._invoke_manim(
            script=script,
            output_path=output_path,
            scene_id=script.script_id,
            scene_index=None,
            work_dir=work_dir,
        )

    def _invoke_manim(
        self,
        script: SceneScript,
        output_path: Path,
        scene_id: str,
        scene_index: Optional[int],
        work_dir: Optional[Path],
    ) -> RenderResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        owns_tmp = work_dir is None
        tmp_dir = Path(tempfile.mkdtemp(prefix="tw_manim_")) if owns_tmp else Path(work_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)

        dsl_file = tmp_dir / f"{scene_id}_dsl.json"
        dsl_file.write_text(script.to_json(), encoding="utf-8")

        media_dir = tmp_dir / "manim_media"
        media_dir.mkdir(parents=True, exist_ok=True)

        # Manim CLI resolution & aspect ratio flags (supports both 1920x1080 and 1080x1920)
        resolution_arg = f"{script.width},{script.height}"
        cmd = [
            sys.executable,
            "-m", "manim",
            "-r", resolution_arg,
            "--fps", str(script.fps),
            "--disable_caching",
            "-o", output_path.name,
            "--media_dir", str(media_dir),
            str(self._runner_script),
            "ThetaWiseDSLScene",
        ]

        env = os.environ.copy()
        env["THETAWISE_SCENE_JSON"] = str(dsl_file)
        env["THETAWISE_STORAGE_ROOT"] = str(self.config.storage_root)
        if scene_index is not None:
            env["THETAWISE_SCENE_INDEX"] = str(scene_index)
        else:
            env.pop("THETAWISE_SCENE_INDEX", None)

        existing_py = env.get("PYTHONPATH", "")
        backend_str = str(self._backend_dir)
        engine_str = str(self._backend_dir / "engine")
        env["PYTHONPATH"] = os.pathsep.join(p for p in [backend_str, engine_str, existing_py] if p)

        try:
            proc = subprocess.run(
                cmd,
                env=env,
                cwd=str(self._backend_dir),
                capture_output=True,
                text=True,
                timeout=self.config.scene_render_timeout_sec,
                shell=False,
            )
            if proc.returncode != 0:
                stderr_tail = (proc.stderr or proc.stdout or "")[-1200:]
                raise RuntimeError(f"Manim render failed (exit {proc.returncode}): {stderr_tail}")

            # Locate the rendered MP4 inside media_dir
            candidates = list(media_dir.rglob(output_path.name))
            if not candidates:
                candidates = [p for p in media_dir.rglob("*.mp4") if "partial_movie_files" not in p.parts]
            if not candidates:
                raise FileNotFoundError(f"Manim completed without producing MP4 inside {media_dir}")

            rendered_file = max(candidates, key=lambda p: p.stat().st_mtime)
            shutil.copy2(rendered_file, output_path)

            meta = probe_video_metadata(output_path, ffprobe_bin=self.config.ffprobe_bin)
            if meta["width"] <= 0 or meta["duration_sec"] <= 0:
                raise RuntimeError(f"Rendered video failed integrity probe: {meta}")

            return RenderResult(
                scene_id=scene_id,
                backend=RendererBackend.MANIM,
                video_path=str(output_path),
                duration_sec=meta["duration_sec"],
                width=meta["width"],
                height=meta["height"],
                fps=meta["fps"],
                cached=False,
                metadata={"codec": meta["codec"], "video_format": script.video_format.value},
            )
        finally:
            if owns_tmp:
                shutil.rmtree(tmp_dir, ignore_errors=True)
