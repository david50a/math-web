"""Phase 6 tests: RemotionRenderer contract and HybridRendererRouter fallback."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters import AxiomAdapter, LLMAdapter
from engine.video.models import ExplanationLevel, LanguageCode, RendererBackend, SceneDefinition, SceneScript, VideoFormat
from engine.video.planning import ScenePlanner, TeachingPlanner
from engine.video.renderers import BaseSceneRenderer, HybridRendererRouter, RemotionRenderer, RenderResult


class _MockRenderer(BaseSceneRenderer):
    def __init__(self, backend: RendererBackend, available: bool = True, should_fail: bool = False) -> None:
        self.backend = backend
        self._available = available
        self._should_fail = should_fail
        self.calls: list[str] = []

    def is_available(self) -> bool:
        return self._available

    def supports_scene(self, scene: SceneDefinition) -> bool:
        return True

    def render_scene(
        self,
        scene: SceneDefinition,
        script: SceneScript,
        output_path: Path,
        work_dir: Optional[Path] = None,
    ) -> RenderResult:
        self.calls.append(scene.scene_id)
        if self._should_fail:
            raise RuntimeError("Simulated renderer failure")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"mock-mp4")
        return RenderResult(
            scene_id=scene.scene_id,
            backend=self.backend,
            video_path=str(output_path),
            duration_sec=scene.duration_sec,
            width=script.width,
            height=script.height,
            fps=float(script.fps),
        )


class TestRemotionAndHybridRenderer(unittest.TestCase):
    def setUp(self) -> None:
        sol = AxiomAdapter().solve("x^2 - 5x + 6 = 0")
        plan = TeachingPlanner(llm_adapter=LLMAdapter(disable_remote=True)).plan(
            sol, ExplanationLevel.INTERMEDIATE, LanguageCode.EN, use_llm=False
        )
        self.script = ScenePlanner().build_scene_script(
            plan,
            sol,
            video_format=VideoFormat.LANDSCAPE,
            quality="high",
            enable_remotion=True,
        )

    def test_remotion_workspace_files_and_props_contract(self) -> None:
        rem = RemotionRenderer()
        self.assertTrue((rem.project_dir / "package.json").is_file())
        self.assertTrue((rem.project_dir / "src" / "Root.tsx").is_file())
        self.assertTrue((rem.project_dir / "src" / "ThetaWiseSceneComposition.tsx").is_file())
        self.assertTrue((rem.project_dir / "src" / "dslTypes.ts").is_file())

        intro_scene = self.script.scenes[0]
        self.assertTrue(rem.supports_scene(intro_scene))

        # Graph/Transform scenes must NOT be claimed by Remotion
        transform_scenes = [
            sc for sc in self.script.scenes
            if any(el.kind in ("EquationTransform", "Graph") for el in sc.elements)
        ]
        self.assertTrue(len(transform_scenes) > 0)
        for ts in transform_scenes:
            self.assertFalse(rem.supports_scene(ts))

        props = rem.build_props_payload(intro_scene, self.script)
        encoded = json.dumps(props)
        decoded = json.loads(encoded)
        self.assertEqual(decoded["width"], 1920)
        self.assertEqual(decoded["height"], 1080)
        self.assertEqual(decoded["scene"]["scene_id"], intro_scene.scene_id)

    def test_hybrid_router_combines_remotion_and_manim(self) -> None:
        mock_manim = _MockRenderer(RendererBackend.MANIM, available=True)
        mock_rem = _MockRenderer(RendererBackend.REMOTION, available=True)
        router = HybridRendererRouter(manim_renderer=mock_manim, remotion_renderer=mock_rem)

        with tempfile.TemporaryDirectory() as tmp:
            for sc in self.script.scenes:
                router.render_scene(sc, self.script, Path(tmp) / f"{sc.scene_id}.mp4")

        self.assertGreaterEqual(len(mock_rem.calls), 1)
        self.assertGreaterEqual(len(mock_manim.calls), 3)

    def test_hybrid_router_falls_back_to_manim_on_remotion_failure(self) -> None:
        mock_manim = _MockRenderer(RendererBackend.MANIM, available=True)
        failing_rem = _MockRenderer(RendererBackend.REMOTION, available=True, should_fail=True)
        router = HybridRendererRouter(manim_renderer=mock_manim, remotion_renderer=failing_rem)

        with tempfile.TemporaryDirectory() as tmp:
            res = router.render_scene(self.script.scenes[0], self.script, Path(tmp) / "intro.mp4")
            self.assertEqual(res.backend, RendererBackend.MANIM)
            self.assertIn(self.script.scenes[0].scene_id, mock_manim.calls)


if __name__ == "__main__":
    unittest.main()
