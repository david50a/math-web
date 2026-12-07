"""Multi-domain Video Engine tests covering Physics, Coding (CS), and Formal Logic."""

from __future__ import annotations

import os
import sys
import unittest

_VIDEO_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(_VIDEO_TESTS_DIR)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters.axiom_adapter import AxiomAdapter
from engine.video.core.orchestrator import VideoEngineOrchestrator
from engine.video.knowledge import get_knowledge_registry
from engine.video.models.lesson_schema import ExplanationLevel, LanguageCode
from engine.video.models.scene_schema import (
    CodeBlockPrimitive,
    DiagramPrimitive,
    GraphPrimitive,
    TextPrimitive,
    VideoFormat,
)
from engine.video.models.solution_schema import SolutionDomain
from engine.video.planning.narration_planner import math_to_spoken
from engine.video.planning.scene_planner import ScenePlanner
from engine.video.planning.teaching_planner import TeachingPlanner
from engine.video.validation.scene_validator import validate_scene_script
from engine.video.validation.solution_validator import validate_solution


class TestMultiDomainVideos(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = AxiomAdapter()
        self.teaching = TeachingPlanner()
        self.scenes = ScenePlanner()
        self.orchestrator = VideoEngineOrchestrator()

    def test_physics_video_auto_detection_graph_and_scene_script(self):
        prob = "A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find final velocity."
        sol = self.adapter.solve(prob)

        self.assertEqual(sol.domain, SolutionDomain.PHYSICS)
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertIsNotNone(sol.graph_spec, "Kinematics problem should generate a plottable v(t) graph")
        self.assertIn("visual_diagram", sol.metadata)

        plan = self.teaching.plan(
            sol,
            explanation_level=ExplanationLevel.BEGINNER,
            language=LanguageCode.EN,
            use_llm=False,
        )
        self.assertEqual(plan.metadata.get("concept_id"), "physics.mechanics.kinematics")
        self.assertTrue(any(b.beat_type.value == "visual_intuition" for b in plan.beats))

        script = self.scenes.build_scene_script(
            plan,
            sol,
            video_format=VideoFormat.LANDSCAPE,
            style_name="executive",
        )
        val = validate_scene_script(script, solution=sol)
        self.assertTrue(val.is_valid, f"Scene validation failed: {val.errors}")
        # Ensure graph primitive is present and intro uses readable TextPrimitive card
        all_els = [el for sc in script.scenes for el in sc.elements]
        self.assertTrue(any(isinstance(el, GraphPrimitive) for el in all_els))
        self.assertTrue(any(isinstance(el, TextPrimitive) and "Physics" in el.content for el in script.scenes[0].elements))

        # Contextual Q&A grounded in physics
        qa = self.orchestrator.ask_about_step(
            job_id="job_phys_1",
            question="Why did we use this formula?",
            solution=sol,
            scene_script=script,
            scene_id=script.scenes[1].scene_id,
            language=LanguageCode.EN,
        )
        self.assertTrue(len(qa.answer) > 20)

    def test_coding_video_auto_detection_codeblock_diagram_and_complexity(self):
        prob = "Solve Two Sum on [2, 7, 11, 15] with target = 9."
        sol = self.adapter.solve(prob)

        self.assertEqual(sol.domain, SolutionDomain.COMPUTER_SCIENCE)
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertIn("visual_diagram", sol.metadata)
        self.assertIn("complexity", sol.metadata)

        plan = self.teaching.plan(
            sol,
            explanation_level=ExplanationLevel.INTERMEDIATE,
            language=LanguageCode.EN,
            use_llm=False,
        )
        self.assertTrue(plan.metadata.get("concept_id", "").startswith("cs.algorithms"))
        self.assertTrue(any(b.beat_type.value == "visual_intuition" for b in plan.beats))

        script = self.scenes.build_scene_script(
            plan,
            sol,
            video_format=VideoFormat.LANDSCAPE,
            style_name="executive",
        )
        val = validate_scene_script(script, solution=sol)
        self.assertTrue(val.is_valid, f"Scene validation failed: {val.errors}")
        all_els = [el for sc in script.scenes for el in sc.elements]
        self.assertTrue(any(isinstance(el, CodeBlockPrimitive) for el in all_els), "Coding video must include CodeBlockPrimitive")
        self.assertTrue(
            any(isinstance(el, DiagramPrimitive) and len(el.nodes) >= 2 and len(el.edges) >= 1 for el in all_els),
            "Coding video must include a multi-node dataflow DiagramPrimitive with edges",
        )

    def test_logic_video_auto_detection_deduction_dag_and_hebrew_rtl(self):
        prob = "P -> Q, ~Q |- ~P"
        sol = self.adapter.solve(prob)

        self.assertEqual(sol.domain, SolutionDomain.LOGIC)
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertIn("visual_diagram", sol.metadata)

        # Verify dedicated Logic concept resolution (not CS!)
        concept = get_knowledge_registry().resolve(sol.domain.value, sol.topic)
        self.assertEqual(concept.subject.value, "logic")

        plan_he = self.teaching.plan(
            sol,
            explanation_level=ExplanationLevel.BEGINNER,
            language=LanguageCode.HE,
            use_llm=False,
        )
        self.assertEqual(plan_he.language, LanguageCode.HE)

        script_he = self.scenes.build_scene_script(
            plan_he,
            sol,
            video_format=VideoFormat.VERTICAL,
            style_name="executive",
        )
        val = validate_scene_script(script_he, solution=sol)
        self.assertTrue(val.is_valid, f"Hebrew logic SceneScript failed: {val.errors}")
        self.assertTrue(all(sc.layout.rtl for sc in script_he.scenes))
        all_els = [el for sc in script_he.scenes for el in sc.elements]
        self.assertTrue(
            any(isinstance(el, DiagramPrimitive) and len(el.nodes) >= 2 and len(el.edges) >= 1 for el in all_els),
            "Logic video must include a directed premise->rule->conclusion DiagramPrimitive",
        )

    def test_multidomain_spoken_narration_translations(self):
        # Logic symbols
        en_logic = math_to_spoken("P -> Q, ¬Q |- ¬P", LanguageCode.EN)
        self.assertIn("implies", en_logic)
        self.assertIn("proves", en_logic)
        he_logic = math_to_spoken("P -> Q", LanguageCode.HE)
        self.assertIn("גורר", he_logic)

        # Physics units
        en_phys = math_to_spoken("a = 3 m/s^2, v = 15 m/s", LanguageCode.EN)
        self.assertIn("meters per second squared", en_phys)
        self.assertIn("meters per second", en_phys)

        # Coding Big-O
        en_cs = math_to_spoken("Time O(n log n), Space O(1)", LanguageCode.EN)
        self.assertIn("Big O of n log n", en_cs)
        self.assertIn("constant time Big O of 1", en_cs)

    def test_manim_builders_for_upgraded_diagram_and_codeblock(self):
        from engine.video.models.scene_schema import DiagramEdge, DiagramNode, StylePalette
        from engine.video.renderers.manim_components import (
            build_code_block_mobject,
            build_diagram_mobject,
        )

        style = StylePalette(theme_name="executive")
        diag = DiagramPrimitive(
            id="d1",
            diagram_type="tree",
            title="Modus Tollens Proof",
            nodes=[
                DiagramNode(id="p", label="P -> Q, not Q", shape="box"),
                DiagramNode(id="r", label="Modus Tollens", shape="pill"),
                DiagramNode(id="c", label="Conclusion: not P", shape="box"),
            ],
            edges=[
                DiagramEdge(source_id="p", target_id="r", label="Apply", directed=True),
                DiagramEdge(source_id="r", target_id="c", label="Yields", directed=True),
            ],
        )
        mob_d = build_diagram_mobject(diag, style, 14.22, 8.0)
        self.assertGreater(mob_d.width, 0.5)

        code_el = CodeBlockPrimitive(
            id="c1",
            language="python",
            code="def two_sum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i",
            highlight_lines=[3, 4],
            title="Two Sum — O(n)",
        )
        mob_c = build_code_block_mobject(code_el, style, 14.22, 8.0)
        self.assertGreater(mob_c.width, 0.5)


if __name__ == "__main__":
    unittest.main()

