"""Tests for VisualProp DSL, procedural Manim props, Universal Visual Storyboard, and live Manim render."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_VIDEO_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(_VIDEO_TESTS_DIR)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters.axiom_adapter import AxiomAdapter
from engine.video.models.lesson_schema import ExplanationLevel, LanguageCode
from engine.video.models.scene_schema import (
    AnimationType,
    StylePalette,
    VideoFormat,
    VisualPropPrimitive,
)
from engine.video.planning.scene_planner import ScenePlanner
from engine.video.planning.teaching_planner import TeachingPlanner
from engine.video.renderers.manim_props import build_visual_prop_mobject
from engine.video.renderers.manim_renderer import ManimRenderer
from engine.video.validation.scene_validator import validate_scene_script


APPLES_ORANGES_PUZZLE = (
    'Three boxes sit on a table. One contains only apples, one contains only oranges, '
    'and one contains a mix of both apples and oranges. Each box has a label: '
    '"Apples", "Oranges", and "Apples & Oranges". '
    'Every single label is wrong—none of the boxes are labeled accurately. '
    'You are allowed to reach into only one box, without looking inside, and pull out one single piece of fruit.'
)


class TestVisualStoryboardAndProps(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = AxiomAdapter()
        self.teaching = TeachingPlanner()
        self.scenes = ScenePlanner()

    def test_apples_and_oranges_puzzle_uses_visual_props_and_concise_narration(self):
        sol = self.adapter.solve(APPLES_ORANGES_PUZZLE)
        plan = self.teaching.plan(sol, explanation_level=ExplanationLevel.BEGINNER, language=LanguageCode.EN, use_llm=False)
        script = self.scenes.build_scene_script(plan, sol, video_format=VideoFormat.LANDSCAPE, style_name="executive")

        val = validate_scene_script(script, solution=sol)
        self.assertTrue(val.is_valid, f"Validation failed: {val.errors}")

        all_props = [el for sc in script.scenes for el in sc.elements if isinstance(el, VisualPropPrimitive)]
        prop_types = {p.prop_type for p in all_props}
        self.assertIn("apple", prop_types)
        self.assertIn("orange", prop_types)
        self.assertIn("box_mislabeled", prop_types)
        self.assertIn("box", prop_types)

        # Verify at least one fruit prop has a MOVE pull-out animation
        has_pull_move = any(
            p.prop_type in ("apple", "orange")
            and any(a.type == AnimationType.MOVE for a in p.animations)
            for p in all_props
        )
        self.assertTrue(has_pull_move, "Expected animated MOVE pull-out on a fruit prop")

        # Verify concise narration — never drones "apples and oranges" repeatedly
        full_narration = " ".join(sc.narration.text.lower() for sc in script.scenes)
        self.assertLessEqual(full_narration.count("apples and oranges"), 1)

        # Also validate Hebrew RTL Vertical format
        plan_he = self.teaching.plan(sol, explanation_level=ExplanationLevel.INTERMEDIATE, language=LanguageCode.HE, use_llm=False)
        script_he = self.scenes.build_scene_script(plan_he, sol, video_format=VideoFormat.VERTICAL, style_name="executive")
        self.assertTrue(validate_scene_script(script_he, solution=sol).is_valid)

    def test_physics_motion_freefall_force_and_circuit_storyboards(self):
        # 1. Vehicle motion -> track + car with MOVE animation
        sol_car = self.adapter.solve("A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find final velocity.")
        plan_car = self.teaching.plan(sol_car, use_llm=False)
        scr_car = self.scenes.build_scene_script(plan_car, sol_car, style_name="executive")
        self.assertTrue(validate_scene_script(scr_car, solution=sol_car).is_valid)
        car_props = [el for sc in scr_car.scenes for el in sc.elements if isinstance(el, VisualPropPrimitive)]
        self.assertTrue(any(p.prop_type == "car" and any(a.type == AnimationType.MOVE for a in p.animations) for p in car_props))
        self.assertTrue(any(p.prop_type == "track" for p in car_props))

        # 2. Force / Kinetic energy -> block_force with vector arrows
        sol_ke = self.adapter.solve("A 4 kg block moves at 5 m/s. Find its kinetic energy.")
        plan_ke = self.teaching.plan(sol_ke, use_llm=False)
        scr_ke = self.scenes.build_scene_script(plan_ke, sol_ke, style_name="executive")
        self.assertTrue(validate_scene_script(scr_ke, solution=sol_ke).is_valid)
        ke_props = [el for sc in scr_ke.scenes for el in sc.elements if isinstance(el, VisualPropPrimitive)]
        self.assertTrue(any(p.prop_type == "block_force" and len(p.vector_arrows) >= 1 for p in ke_props))

        # 3. Circuit -> battery + resistor
        sol_cir = self.adapter.solve("A circuit has voltage 12 V and resistance 4 ohms. Find the current.")
        plan_cir = self.teaching.plan(sol_cir, use_llm=False)
        scr_cir = self.scenes.build_scene_script(plan_cir, sol_cir, style_name="executive")
        self.assertTrue(validate_scene_script(scr_cir, solution=sol_cir).is_valid)
        cir_types = {el.prop_type for sc in scr_cir.scenes for el in sc.elements if isinstance(el, VisualPropPrimitive)}
        self.assertIn("battery", cir_types)
        self.assertIn("resistor", cir_types)

    def test_coding_and_word_problem_storyboards(self):
        # Coding Two Sum -> array_cells with pointers + hash_map
        sol_cs = self.adapter.solve("Solve Two Sum on [2, 7, 11, 15] with target = 9.")
        plan_cs = self.teaching.plan(sol_cs, use_llm=False)
        scr_cs = self.scenes.build_scene_script(plan_cs, sol_cs, style_name="executive")
        self.assertTrue(validate_scene_script(scr_cs, solution=sol_cs).is_valid)
        cs_props = [el for sc in scr_cs.scenes for el in sc.elements if isinstance(el, VisualPropPrimitive)]
        self.assertTrue(any(p.prop_type == "array_cells" and len(p.pointer_labels) >= 1 for p in cs_props))
        self.assertTrue(any(p.prop_type == "hash_map" for p in cs_props))

        # Word problem discount -> price_tag + coin
        sol_disc = self.adapter.solve("A jacket costs $120 with a 25% discount. What is the sale price?")
        plan_disc = self.teaching.plan(sol_disc, use_llm=False)
        scr_disc = self.scenes.build_scene_script(plan_disc, sol_disc, style_name="executive")
        self.assertTrue(validate_scene_script(scr_disc, solution=sol_disc).is_valid)
        disc_types = {el.prop_type for sc in scr_disc.scenes for el in sc.elements if isinstance(el, VisualPropPrimitive)}
        self.assertIn("price_tag", disc_types)
        self.assertIn("coin", disc_types)

    def test_all_27_manim_visual_props_instantiate_cleanly(self):
        style = StylePalette(theme_name="executive")
        all_types = [
            "apple", "orange", "fruit_mix", "box", "box_mislabeled",
            "coin", "price_tag", "knight", "clock", "tank",
            "car", "track", "ball", "rocket", "block_force",
            "spring", "pendulum", "battery", "resistor", "wave",
            "array_cells", "hash_map", "pointer", "stack", "tree_node",
            "balance_scale", "ladder_wall",
        ]
        for idx, ptype in enumerate(all_types):
            with self.subTest(prop_type=ptype):
                el = VisualPropPrimitive(
                    id=f"vp_{idx}",
                    prop_type=ptype,  # type: ignore[arg-type]
                    label="Test",
                    crossed_out=(ptype == "box_mislabeled"),
                    badge="OK",
                    items=["2", "7", "11"] if ptype in ("array_cells", "hash_map", "stack", "balance_scale") else ["apple", "orange"],
                    highlight_indices=[0],
                    pointer_labels={"i": 0} if ptype == "array_cells" else {},
                    vector_arrows=[{"dir": "right", "label": "F"}] if ptype in ("car", "ball", "rocket", "block_force") else [],
                )
                mob = build_visual_prop_mobject(el, style, 14.22, 8.0)
                self.assertGreater(mob.width, 0.1)
                self.assertGreater(mob.height, 0.1)

    def test_real_manim_render_apples_and_oranges_pullout_scene(self):
        sol = self.adapter.solve(APPLES_ORANGES_PUZZLE)
        plan = self.teaching.plan(sol, explanation_level=ExplanationLevel.INTERMEDIATE, language=LanguageCode.EN, use_llm=False)
        script = self.scenes.build_scene_script(plan, sol, video_format=VideoFormat.LANDSCAPE, quality="low", style_name="executive")
        # Render Scene 1 (the animated Apple pull-out from the mislabeled "Both" box!) at low preview quality
        with tempfile.TemporaryDirectory(prefix="qed_storyboard_test_") as tmp:
            renderer = ManimRenderer()
            out_mp4 = Path(tmp) / "apples_oranges_pullout.mp4"
            res = renderer.render_scene(
                scene=script.scenes[1],
                script=script,
                output_path=out_mp4,
                work_dir=Path(tmp),
            )
            self.assertTrue(Path(res.video_path).is_file())
            self.assertGreater(Path(res.video_path).stat().st_size, 5_000)
            self.assertGreater(res.duration_sec, 1.0)
            self.assertGreaterEqual(res.width, 640)


if __name__ == "__main__":
    unittest.main()
