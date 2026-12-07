"""
Common renderer interface enabling Manim CE, Remotion, and future renderers
to compose scenes along a shared timeline from the exact same Scene DSL.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from ..models.scene_schema import RendererBackend, SceneDefinition, SceneScript


class RenderResult(BaseModel):
    """Metadata describing a rendered scene clip or full video artifact."""

    scene_id: str
    backend: RendererBackend
    video_path: str
    duration_sec: float = Field(..., ge=0.0)
    width: int = Field(..., ge=1)
    height: int = Field(..., ge=1)
    fps: float = Field(..., gt=0.0)
    cached: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BaseSceneRenderer(ABC):
    """Abstract base class implemented by ManimRenderer and RemotionRenderer."""

    backend: RendererBackend

    @abstractmethod
    def is_available(self) -> bool:
        """Returns True if this renderer's runtime/binaries are available locally."""

    @abstractmethod
    def supports_scene(self, scene: SceneDefinition) -> bool:
        """Returns True if this renderer can render the given scene cleanly."""

    @abstractmethod
    def render_scene(
        self,
        scene: SceneDefinition,
        script: SceneScript,
        output_path: Path,
        work_dir: Optional[Path] = None,
    ) -> RenderResult:
        """Renders a single SceneDefinition to an MP4 file at `output_path`."""

    def render_scenes(
        self,
        script: SceneScript,
        output_dir: Path,
        scenes: Optional[List[SceneDefinition]] = None,
    ) -> List[RenderResult]:
        """Renders multiple scenes sequentially into `output_dir`."""
        output_dir.mkdir(parents=True, exist_ok=True)
        target_scenes = scenes if scenes is not None else script.scenes
        results: List[RenderResult] = []
        for sc in target_scenes:
            out_file = output_dir / f"{sc.order:02d}_{sc.scene_id}.mp4"
            results.append(self.render_scene(sc, script, out_file, work_dir=output_dir / "_tmp"))
        return results
