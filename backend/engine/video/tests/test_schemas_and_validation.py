"""Unit tests for Phase 2 Pydantic schemas, Scene DSL, Knowledge Layer, and Validators."""

from __future__ import annotations

import os
import sys
import unittest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from pydantic import ValidationError

from engine.video.knowledge import SubjectArea, get_knowledge_registry
from engine.video.models import (
    AnimationConfig,
    AnimationType,
    ArrowPrimitive,
    CameraPrimitive,
    CodeBlockPrimitive,
    DiagramEdge,
    DiagramNode,
    DiagramPrimitive,
    EquationPrimitive,
    EquationTransformPrimitive,
    ExplanationLevel,
    GraphFunctionCurve,
    GraphPointMarker,
    GraphPrimitive,
    HighlightPrimitive,
    ImagePrimitive,
    LanguageCode,
    LessonBeat,
    LessonPlan,
    MathExpression,
    MatrixPrimitive,
    NarrationCue,
    NarrationPrimitive,
    NormalizedSolution,
    PedagogicalBeatType,
    Position2D,
    RendererBackend,
    SceneDefinition,
    SceneRendererConfig,
    SceneScript,
    ShapePrimitive,
    SolutionDomain,
    SubtitleEntry,
    SubtitlePrimitive,
    TextPrimitive,
    TimelineEntry,
    TimelinePrimitive,
    TransitionPrimitive,
    TransitionType,
    VerifiedStep,
    VideoFormat,
)
from engine.video.validation import validate_scene_script, validate_solution


def _sample_solution() -> NormalizedSolution:
    return NormalizedSolution(
        solution_id="sol_test_quad",
        problem_input="x^2 - 5x + 6 = 0",
        problem_latex="x^2 - 5x + 6 = 0",
        domain=SolutionDomain.ALGEBRA,
        topic="quadratic_factoring",
        final_answer="x = 2, x = 3",
        final_answer_latex=r"x = 2, \quad x = 3",
        steps=[
            VerifiedStep(
                step_id="step_1",
                step_index=1,
                title="Original Equation",
                description="Start with x^2 - 5x + 6 = 0.",
                expression=MathExpression(raw="x^2 - 5x + 6 = 0", latex="x^2 - 5x + 6 = 0"),
            ),
            VerifiedStep(
                step_id="step_2",
                step_index=2,
                title="Factorization",
                description="Factor into (x - 2)(x - 3) = 0.",
                expression=MathExpression(raw="(x - 2)(x - 3) = 0", latex="(x - 2)(x - 3) = 0"),
            ),
        ],
    )


class TestSceneDSLAndValidation(unittest.TestCase):
    def test_all_16_primitives_serialize_and_deserialize(self) -> None:
        elements = [
            TextPrimitive(id="el_text", content="Quadratic Factoring", font_size=36, weight="bold"),
            EquationPrimitive(id="el_eq", latex="x^2 - 5x + 6 = 0", framed=True, step_ref="step_1"),
            EquationTransformPrimitive(
                id="el_tr",
                from_latex="x^2 - 5x + 6 = 0",
                to_latex="(x - 2)(x - 3) = 0",
                rule_label="Factorization",
                step_ref="step_2",
            ),
            HighlightPrimitive(id="el_hi", target_element_id="el_eq", style="box"),
            ArrowPrimitive(id="el_arr", start=Position2D(x=-0.5, y=0.0), end=Position2D(x=0.5, y=0.0)),
            GraphPrimitive(
                id="el_graph",
                x_range=(-2.0, 6.0),
                y_range=(-2.0, 8.0),
                curves=[GraphFunctionCurve(expression="x**2 - 5*x + 6", label_latex="f(x)=x^2-5x+6")],
                points=[GraphPointMarker(x=2.0, y=0.0, label="(2,0)")],
            ),
            DiagramPrimitive(
                id="el_diag",
                diagram_type="flowchart",
                nodes=[
                    DiagramNode(id="n1", label="Standard Form"),
                    DiagramNode(id="n2", label="Factored Form"),
                ],
                edges=[DiagramEdge(source_id="n1", target_id="n2", label="Factor")],
            ),
            ShapePrimitive(id="el_shape", shape_type="circle", radius=0.25),
            MatrixPrimitive(id="el_mat", rows=[["1", "2"], ["3", "4"]]),
            CodeBlockPrimitive(id="el_code", language="python", code="def roots():\n    return [2, 3]"),
            TimelinePrimitive(
                id="el_tl",
                entries=[
                    TimelineEntry(label="Setup", completed=True),
                    TimelineEntry(label="Factor", active=True),
                ],
            ),
            CameraPrimitive(id="el_cam", zoom=1.2, target=Position2D(x=0.1, y=0.0)),
            NarrationPrimitive(id="el_narr", text="Let us factor this quadratic equation."),
            SubtitlePrimitive(
                id="el_sub",
                entries=[SubtitleEntry(start_sec=0.0, end_sec=2.5, text="Let us factor this quadratic.")],
            ),
            ImagePrimitive(id="el_img", asset_key="diagrams/parabola.png"),
            TransitionPrimitive(id="el_trans", transition_type=TransitionType.CROSSFADE, duration=0.5),
        ]

        scene = SceneDefinition(
            scene_id="scene_1",
            order=1,
            title="All Primitives Showcase",
            duration_sec=8.0,
            elements=elements,
            narration=NarrationCue(text="Let us factor this quadratic equation.", language="en"),
            step_refs=["step_1", "step_2"],
            renderer=SceneRendererConfig(backend=RendererBackend.MANIM),
        )
        script = SceneScript(
            script_id="scr_1",
            lesson_id="les_1",
            solution_id="sol_test_quad",
            title="Solving x^2 - 5x + 6 = 0",
            domain="algebra",
            language="en",
            video_format=VideoFormat.LANDSCAPE,
            width=1920,
            height=1080,
            fps=30,
            scenes=[scene],
        ).recalculate_timeline()

        raw_json = script.to_json()
        restored = SceneScript.from_json(raw_json)
        self.assertEqual(len(restored.scenes[0].elements), 16)
        self.assertEqual(restored.scenes[0].start_time_sec, 0.0)
        self.assertEqual(restored.total_duration_sec, 8.0)

        validation = validate_scene_script(restored, solution=_sample_solution())
        self.assertTrue(validation.is_valid, f"Unexpected errors: {validation.errors}")

    def test_rejects_unknown_step_reference_and_unsafe_latex(self) -> None:
        sol = _sample_solution()
        bad_script = SceneScript(
            script_id="scr_bad",
            lesson_id="les_bad",
            solution_id="sol_test_quad",
            title="Unsafe Script",
            scenes=[
                SceneDefinition(
                    scene_id="s1",
                    order=1,
                    title="Injected Scene",
                    duration_sec=5.0,
                    step_refs=["step_999"],
                    elements=[
                        EquationPrimitive(id="eq1", latex=r"\write18{calc.exe} x^2", step_ref="step_999"),
                        ImagePrimitive(id="img1", asset_key="../../etc/passwd"),
                        HighlightPrimitive(id="hi1", target_element_id="nonexistent"),
                    ],
                )
            ],
        )
        res = validate_scene_script(bad_script, solution=sol)
        self.assertFalse(res.is_valid)
        joined = " | ".join(res.errors)
        self.assertIn("unknown step_id", joined)
        self.assertIn("forbidden LaTeX", joined)
        self.assertIn("safe relative storage path", joined)
        self.assertIn("missing element", joined)

    def test_rejects_arbitrary_extra_fields_and_invalid_matrix(self) -> None:
        with self.assertRaises(ValidationError):
            TextPrimitive(id="t1", content="Hello", python_code="print('pwn')")  # type: ignore[call-arg]

        with self.assertRaises(ValidationError):
            MatrixPrimitive(id="m1", rows=[["1", "2"], ["3"]])

        with self.assertRaises(ValidationError):
            GraphPrimitive(id="g1", x_range=(5.0, -5.0))

    def test_vertical_format_orientation_validation(self) -> None:
        script = SceneScript(
            script_id="scr_v",
            lesson_id="les_v",
            solution_id="sol_test_quad",
            title="Vertical Check",
            video_format=VideoFormat.VERTICAL,
            width=1920,  # Wrong for vertical
            height=1080,
            scenes=[SceneDefinition(scene_id="s1", order=1, title="S1", duration_sec=4.0)],
        )
        res = validate_scene_script(script)
        self.assertFalse(res.is_valid)
        self.assertTrue(any("Vertical format" in e for e in res.errors))

    def test_solution_and_lesson_models(self) -> None:
        sol = _sample_solution()
        sres = validate_solution(sol)
        self.assertTrue(sres.is_valid)

        plan = LessonPlan(
            lesson_id="les_1",
            solution_id=sol.solution_id,
            title="Factoring Quadratics",
            domain="algebra",
            topic="quadratic_factoring",
            language=LanguageCode.HE,
            explanation_level=ExplanationLevel.BEGINNER,
            learning_objectives=["לפרק משוואה ריבועית לגורמים"],
            beats=[
                LessonBeat(
                    beat_id="b1",
                    order=1,
                    beat_type=PedagogicalBeatType.STEP_EXPLANATION,
                    title="פירוק לגורמים",
                    referenced_step_ids=["step_1", "step_2"],
                    teacher_narration="נחפש שני מספרים שמכפלתם 6 וסכומם מינוס 5.",
                )
            ],
        )
        self.assertEqual(plan.all_referenced_step_ids(), ["step_1", "step_2"])

    def test_knowledge_registry_covers_math_physics_cs(self) -> None:
        reg = get_knowledge_registry()
        self.assertGreaterEqual(len(reg.list_concepts(SubjectArea.MATHEMATICS)), 6)
        self.assertGreaterEqual(len(reg.list_concepts(SubjectArea.PHYSICS)), 1)
        self.assertGreaterEqual(len(reg.list_concepts(SubjectArea.COMPUTER_SCIENCE)), 1)

        quad = reg.resolve("algebra", "quadratic_factoring")
        self.assertEqual(quad.concept_id, "math.algebra.quadratic")
        self.assertTrue(len(quad.learning_objectives_he) > 0)

        unknown = reg.resolve("thermodynamics", "entropy_cycle")
        self.assertTrue(len(unknown.learning_objectives_en) > 0)


if __name__ == "__main__":
    unittest.main()
