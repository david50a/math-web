"""
Remotion Renderer & Hybrid Multi-Renderer Router
================================================

`RemotionRenderer` implements `BaseSceneRenderer` using the exact same Scene DSL
JSON as `ManimRenderer`, invoking the React/TypeScript Remotion project under
`frontend/remotion/`.

`HybridRendererRouter` combines Manim CE and Remotion seamlessly along a shared
timeline, automatically falling back to Manim if Remotion dependencies are not
installed on the host.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from ..config import VideoEngineConfig, get_video_config
from ..models.scene_schema import RendererBackend, SceneDefinition, SceneScript
from ..validation.scene_validator import validate_scene_script
from .base_renderer import BaseSceneRenderer, RenderResult
from .manim_renderer import ManimRenderer, probe_video_metadata


class RemotionRenderer(BaseSceneRenderer):
    """Motion-graphics renderer backed by Remotion (`frontend/remotion`)."""

    backend = RendererBackend.REMOTION

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()
        self.project_dir = self.config.remotion_project_dir

    def is_available(self) -> bool:
        """True only if Node/npx and installed Remotion CLI exist in `frontend/remotion`."""
        entry = self.project_dir / "src" / "index.ts"
        cli_bin = self.project_dir / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
        return bool(entry.is_file() and cli_bin.is_file() and shutil.which("node"))

    def supports_scene(self, scene: SceneDefinition) -> bool:
        # Remotion handles title cards, typography, concept recalls, branding, and overlays;
        # complex symbolic graphs/transforms/matrices belong to Manim.
        manim_only_kinds = {"EquationTransform", "Graph", "Matrix", "Diagram"}
        has_manim_only = any(el.kind in manim_only_kinds for el in scene.elements)
        return not has_manim_only

    def build_props_payload(self, scene: SceneDefinition, script: SceneScript) -> Dict[str, object]:
        """Builds the exact JSON props contract expected by `ThetaWiseSceneComposition.tsx`."""
        return {
            "scene": scene.model_dump(mode="json"),
            "totalScenes": len(script.scenes),
            "width": script.width,
            "height": script.height,
            "fps": script.fps,
            "language": script.language,
            "style": script.style.model_dump(mode="json"),
            "brandTitle": "QED Solve",
        }

    def render_scene(
        self,
        scene: SceneDefinition,
        script: SceneScript,
        output_path: Path,
        work_dir: Optional[Path] = None,
    ) -> RenderResult:
        val = validate_scene_script(script, config=self.config)
        if not val.is_valid:
            raise ValueError(f"SceneScript validation failed: {'; '.join(val.errors)}")

        if not self.is_available():
            raise RuntimeError(
                f"Remotion CLI is not installed under '{self.project_dir}'. "
                "Install via: cd frontend/remotion && npm install"
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        owns_tmp = work_dir is None
        tmp_dir = Path(tempfile.mkdtemp(prefix="tw_remotion_")) if owns_tmp else Path(work_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)

        props_file = tmp_dir / f"{scene.scene_id}_props.json"
        props_file.write_text(json.dumps(self.build_props_payload(scene, script), indent=2), encoding="utf-8")

        cli_bin = self.project_dir / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
        cmd = [
            str(cli_bin),
            "render",
            "src/index.ts",
            "ThetaWiseScene",
            str(output_path.resolve()),
            f"--props={props_file.resolve()}",
            "--codec=h264",
            "--concurrency=1",
        ]

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.project_dir),
                capture_output=True,
                text=True,
                timeout=self.config.scene_render_timeout_sec,
                shell=False,
            )
            if proc.returncode != 0 or not output_path.is_file():
                raise RuntimeError(f"Remotion render failed: {(proc.stderr or proc.stdout)[-1000:]}")

            meta = probe_video_metadata(output_path, ffprobe_bin=self.config.ffprobe_bin)
            return RenderResult(
                scene_id=scene.scene_id,
                backend=RendererBackend.REMOTION,
                video_path=str(output_path),
                duration_sec=meta["duration_sec"],
                width=meta["width"],
                height=meta["height"],
                fps=meta["fps"],
                cached=False,
                metadata={"codec": meta["codec"]},
            )
        finally:
            if owns_tmp:
                shutil.rmtree(tmp_dir, ignore_errors=True)


class HybridRendererRouter:
    """
    Dispatches each scene in a SceneScript to its configured renderer backend
    (Manim CE or Remotion), transparently falling back to Manim if Remotion is
    unavailable or fails.
    """

    def __init__(
        self,
        manim_renderer: Optional[BaseSceneRenderer] = None,
        remotion_renderer: Optional[BaseSceneRenderer] = None,
        config: Optional[VideoEngineConfig] = None,
    ) -> None:
        self.config = config or get_video_config()
        self.manim: BaseSceneRenderer = manim_renderer or ManimRenderer(self.config)
        self.remotion: BaseSceneRenderer = remotion_renderer or RemotionRenderer(self.config)

    def select_renderer(self, scene: SceneDefinition) -> BaseSceneRenderer:
        preferred = scene.renderer.backend
        if preferred in (RendererBackend.REMOTION, RendererBackend.HYBRID):
            if self.remotion.is_available() and self.remotion.supports_scene(scene):
                return self.remotion
        return self.manim

    def render_scene(
        self,
        scene: SceneDefinition,
        script: SceneScript,
        output_path: Path,
        work_dir: Optional[Path] = None,
    ) -> RenderResult:
        primary = self.select_renderer(scene)
        try:
            return primary.render_scene(scene, script, output_path, work_dir=work_dir)
        except Exception:
            if primary.backend != RendererBackend.MANIM and self.manim.is_available():
                return self.manim.render_scene(scene, script, output_path, work_dir=work_dir)
            raise
