"""Phase 4 tests: LLMAdapter, TeachingPlanner, NarrationPlanner, and ScenePlanner."""

from __future__ import annotations

import json
import os
import sys
import unittest
from typing import Optional

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters import AxiomAdapter, LLMAdapter, LLMProvider
from engine.video.models import (
    ExplanationLevel,
    LanguageCode,
    RendererBackend,
    VideoFormat,
)
from engine.video.planning import NarrationPlanner, ScenePlanner, TeachingPlanner, math_to_spoken
from engine.video.validation import validate_scene_script


class _FakeLLMProvider(LLMProvider):
    name = "fake_ollama"

    def __init__(self, response: Optional[str]) -> None:
        self._response = response

    def is_configured(self) -> bool:
        return True

    def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        timeout: float = 15.0,
        json_mode: bool = False,
    ) -> Optional[str]:
        return self._response


class TestTeachingAndScenePlanners(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = AxiomAdapter()
        self.quad_solution = self.adapter.solve("x^2 - 5x + 6 = 0")

    def test_math_to_spoken_en_and_he(self) -> None:
        en = math_to_spoken("x^2 - 5x + 6 = 0", LanguageCode.EN)
        self.assertIn("squared", en)
        self.assertIn("equals", en)

        he = math_to_spoken("x^2 - 5x + 6 = 0", LanguageCode.HE)
        self.assertIn("בריבוע", he)
        self.assertIn("שווה", he)

    def test_teaching_planner_fallback_when_llm_unavailable(self) -> None:
        offline_llm = LLMAdapter(providers=[_FakeLLMProvider(None)], disable_remote=False)
        planner = TeachingPlanner(llm_adapter=offline_llm)

        plan_en = planner.plan(
            self.quad_solution,
            explanation_level=ExplanationLevel.BEGINNER,
            language=LanguageCode.EN,
        )
        self.assertEqual(plan_en.planner_source, "template_fallback")
        self.assertGreaterEqual(len(plan_en.beats), 6)  # Intro, Prior, 4 steps, Graph, Conclusion
        self.assertTrue(len(plan_en.learning_objectives) >= 1)
        self.assertTrue(len(plan_en.prior_knowledge) >= 1)

        # Every referenced step_id must exist in verified solution
        valid_ids = set(self.quad_solution.get_step_ids())
        for ref in plan_en.all_referenced_step_ids():
            self.assertIn(ref, valid_ids)

        # Hebrew RTL plan
        plan_he = planner.plan(
            self.quad_solution,
            explanation_level=ExplanationLevel.INTERMEDIATE,
            language=LanguageCode.HE,
        )
        self.assertEqual(plan_he.language, LanguageCode.HE)
        self.assertTrue(any("פירוק" in b.title or "פירוק" in b.teacher_narration for b in plan_he.beats))

    def test_teaching_planner_llm_enrichment_preserves_verified_steps(self) -> None:
        fake_payload = {
            "title": "Mastering Quadratic Factoring",
            "learning_objectives": ["Factor monic quadratics confidently", "Apply Zero Product Property"],
            "prior_knowledge": ["Multiplying binomials"],
            "beats": [
                {
                    "beat_id": "beat_step_2",
                    "title": "Factoring Into Two Binomials",
                    "teacher_narration": "We look for two numbers that multiply to 6 and add to negative 5: minus 2 and minus 3.",
                    "on_screen_summary": "(-2) * (-3) = 6 and (-2) + (-3) = -5",
                    "pause_after_sec": 1.2,
                },
                {
                    # Hallucinated beat ID must be ignored safely
                    "beat_id": "beat_hallucinated_999",
                    "title": "Invented Step",
                    "teacher_narration": "x = 999",
                },
            ],
        }
        llm = LLMAdapter(providers=[_FakeLLMProvider(json.dumps(fake_payload))], disable_remote=False)
        planner = TeachingPlanner(llm_adapter=llm)
        plan = planner.plan(self.quad_solution, ExplanationLevel.INTERMEDIATE, LanguageCode.EN)

        self.assertEqual(plan.planner_source, "llm:fake_ollama")
        self.assertEqual(plan.title, "Mastering Quadratic Factoring")
        beat_ids = [b.beat_id for b in plan.beats]
        self.assertNotIn("beat_hallucinated_999", beat_ids)

        factor_beat = next(b for b in plan.beats if b.beat_id == "beat_step_2")
        self.assertIn("minus 2 and minus 3", factor_beat.teacher_narration)
        # Original verified formula must remain untouched
        self.assertIn("(x - 2)(x - 3)", factor_beat.key_formula_latex or "")

    def test_teaching_planner_handles_malformed_llm_json(self) -> None:
        llm = LLMAdapter(providers=[_FakeLLMProvider("NOT VALID JSON {{{")], disable_remote=False)
        planner = TeachingPlanner(llm_adapter=llm)
        plan = planner.plan(self.quad_solution, ExplanationLevel.ADVANCED, LanguageCode.EN)
        self.assertEqual(plan.planner_source, "template_fallback")

    def test_scene_planner_landscape_vertical_and_hybrid(self) -> None:
        planner = TeachingPlanner(llm_adapter=LLMAdapter(disable_remote=True))
        scene_planner = ScenePlanner()

        plan = planner.plan(self.quad_solution, ExplanationLevel.INTERMEDIATE, LanguageCode.EN, use_llm=False)

        script_land = scene_planner.build_scene_script(
            plan,
            self.quad_solution,
            video_format=VideoFormat.LANDSCAPE,
            quality="high",
            enable_remotion=True,
        )
        self.assertEqual((script_land.width, script_land.height), (1920, 1080))
        self.assertEqual(script_land.scenes[0].renderer.backend, RendererBackend.REMOTION)
        self.assertTrue(any(sc.renderer.backend == RendererBackend.MANIM for sc in script_land.scenes))
        val = validate_scene_script(script_land, solution=self.quad_solution)
        self.assertTrue(val.is_valid, f"Validation errors: {val.errors}")

        # Verify expected scenes for x^2 - 5x + 6 = 0
        all_titles = " | ".join(sc.title for sc in script_land.scenes)
        self.assertIn("Factorization", all_titles)
        self.assertIn("Zero Product Property", all_titles)
        self.assertIn("Final", all_titles)

        # Vertical Hebrew
        plan_he = planner.plan(self.quad_solution, ExplanationLevel.BEGINNER, LanguageCode.HE, use_llm=False)
        script_vert = scene_planner.build_scene_script(
            plan_he,
            self.quad_solution,
            video_format=VideoFormat.VERTICAL,
            quality="high",
            style_name="chalkboard",
        )
        self.assertEqual((script_vert.width, script_vert.height), (1080, 1920))
        self.assertTrue(all(sc.layout.rtl for sc in script_vert.scenes))
        self.assertTrue(validate_scene_script(script_vert, solution=self.quad_solution).is_valid)


if __name__ == "__main__":
    unittest.main()
