"""Phase 3 tests: component-based Manim CE renderer generating real validated MP4s."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.models import (
    AnimationConfig,
    AnimationType,
    EquationPrimitive,
    EquationTransformPrimitive,
    GraphFunctionCurve,
    GraphPointMarker,
    GraphPrimitive,
    HighlightPrimitive,
    LayoutConfig,
    LayoutZone,
    Position2D,
    RendererBackend,
    SceneDefinition,
    SceneRendererConfig,
    SceneScript,
    TextPrimitive,
    VideoFormat,
)
from engine.video.renderers.manim_components import compile_safe_math_function
from engine.video.renderers.manim_renderer import ManimRenderer, probe_video_metadata


class TestManimRenderer(unittest.TestCase):
    def test_safe_math_function_compiler(self) -> None:
        fn = compile_safe_math_function("x^2 - 5*x + 6")
        self.assertAlmostEqual(fn(2.0), 0.0, places=5)
        self.assertAlmostEqual(fn(3.0), 0.0, places=5)
        self.assertAlmostEqual(fn(0.0), 6.0, places=5)

        with self.assertRaises(ValueError):
            compile_safe_math_function("__import__('os').system('echo bad')")

    def test_render_landscape_quadratic_mp4(self) -> None:
        renderer = ManimRenderer()
        self.assertTrue(renderer.is_available(), "Manim CE must be installed for Phase 3 test")

        script = SceneScript(
            script_id="scr_phase3_land",
            lesson_id="les_phase3",
            solution_id="sol_phase3",
            title="Factoring x^2 - 5x + 6 = 0",
            domain="algebra",
            video_format=VideoFormat.LANDSCAPE,
            width=640,
            height=360,
            fps=15,
            scenes=[
                SceneDefinition(
                    scene_id="scene_factor",
                    order=1,
                    title="Factorization",
                    phase_label="Step 1 / 2",
                    duration_sec=3.2,
                    elements=[
                        EquationTransformPrimitive(
                            id="eq_factor",
                            from_latex="x^2 - 5x + 6 = 0",
                            to_latex="(x - 2)(x - 3) = 0",
                            rule_label="Factorization",
                            position=Position2D(x=0.0, y=0.1),
                        ),
                        HighlightPrimitive(
                            id="hl_factor",
                            target_element_id="eq_factor",
                            style="box",
                        ),
                        TextPrimitive(
                            id="caption_1",
                            content="Find two numbers that multiply to 6 and add to -5.",
                            zone=LayoutZone.BOTTOM,
                            position=Position2D(x=0.0, y=-0.72),
                            font_size=22,
                            badge_style=True,
                        ),
                    ],
                    renderer=SceneRendererConfig(backend=RendererBackend.MANIM),
                ),
                SceneDefinition(
                    scene_id="scene_graph",
                    order=2,
                    title="Parabola & Roots",
                    phase_label="Step 2 / 2",
                    duration_sec=3.0,
                    elements=[
                        GraphPrimitive(
                            id="parabola",
                            x_range=(-1.0, 6.0),
                            y_range=(-2.0, 8.0),
                            curves=[
                                GraphFunctionCurve(
                                    expression="x**2 - 5*x + 6",
                                    label_latex="f(x) = x^2 - 5x + 6",
                                )
                            ],
                            points=[
                                GraphPointMarker(x=2.0, y=0.0, label="(2, 0)"),
                                GraphPointMarker(x=3.0, y=0.0, label="(3, 0)"),
                            ],
                            position=Position2D(x=-0.32, y=-0.05),
                        ),
                        EquationPrimitive(
                            id="roots_eq",
                            latex=r"x = 2, \quad x = 3",
                            framed=True,
                            position=Position2D(x=0.52, y=0.0),
                            animations=[AnimationConfig(type=AnimationType.WRITE, duration=0.6)],
                        ),
                    ],
                    renderer=SceneRendererConfig(backend=RendererBackend.MANIM),
                ),
            ],
        ).recalculate_timeline()

        with tempfile.TemporaryDirectory(prefix="tw_test_p3_") as tmp:
            out_mp4 = Path(tmp) / "quadratic_landscape.mp4"
            result = renderer.render_full_script(script, out_mp4)
            self.assertTrue(out_mp4.is_file())
            self.assertGreater(out_mp4.stat().st_size, 5000)
            self.assertEqual(result.width, 640)
            self.assertEqual(result.height, 360)
            self.assertGreaterEqual(result.duration_sec, 4.5)

            probe = probe_video_metadata(out_mp4)
            self.assertEqual(probe["width"], 640)
            self.assertEqual(probe["height"], 360)

    def test_render_vertical_scene_mp4(self) -> None:
        renderer = ManimRenderer()
        script = SceneScript(
            script_id="scr_phase3_vert",
            lesson_id="les_phase3_v",
            solution_id="sol_phase3",
            title="Vertical Lesson",
            domain="algebra",
            video_format=VideoFormat.VERTICAL,
            width=360,
            height=640,
            fps=15,
            scenes=[
                SceneDefinition(
                    scene_id="scene_v1",
                    order=1,
                    title="Zero Product Property",
                    duration_sec=2.5,
                    layout=LayoutConfig(template="centered"),
                    elements=[
                        EquationPrimitive(
                            id="eq_v",
                            latex=r"x - 2 = 0 \quad \text{or} \quad x - 3 = 0",
                            framed=True,
                        )
                    ],
                )
            ],
        ).recalculate_timeline()

        with tempfile.TemporaryDirectory(prefix="tw_test_p3v_") as tmp:
            out_mp4 = Path(tmp) / "vertical_scene.mp4"
            result = renderer.render_scene(script.scenes[0], script, out_mp4)
            self.assertTrue(out_mp4.is_file())
            self.assertEqual(result.width, 360)
            self.assertEqual(result.height, 640)
            self.assertGreater(result.duration_sec, 1.5)


if __name__ == "__main__":
    unittest.main()
