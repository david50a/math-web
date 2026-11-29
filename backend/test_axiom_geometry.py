import os
import sys
import asyncio
import unittest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from engine.geometry_pipeline.pipeline import run_geometry_pipeline
from engine.axiom.layer3_math_model.geometry_model import GeometricKnowledgeBase
from engine.axiom.layer4_reasoning.geometry_rules import GeometricInferenceEngine

class TestAxiomGeometryEngine(unittest.TestCase):
    def test_ladder_wall_relational_geometry(self):
        question = (
            "ladder leans against a vertical wall, forming a 65 angle with the ground. "
            "If the base of the ladder is 2.5 meter away from the wall: How high up the wall does the ladder reach?"
        )
        res = asyncio.run(run_geometry_pipeline(question))
        self.assertIsNotNone(res)
        self.assertGreaterEqual(len(res.all_steps), 1)
        # Check that right triangle trigonometric ratio theorem was applied
        theorems = [st.theorem for st in res.all_steps]
        self.assertTrue(any("Trigonometric" in t or "Tangent" in t for t in theorems))
        # Check that answer contains ~5.36
        ans_text = res.parts[0].answer_latex
        self.assertIn("5.36", ans_text)
        # Check diagram data
        self.assertGreaterEqual(len(res.diagram.points), 3)
        self.assertGreaterEqual(len(res.diagram.segments), 3)

    def test_pythagorean_relational_deduction(self):
        kb = GeometricKnowledgeBase()
        kb.get_or_create_point("A")
        kb.get_or_create_point("B")
        kb.get_or_create_point("C")
        kb.polygons["ABC"] = kb.get_or_create_point("A") and None or kb.polygons.get("ABC")
        from engine.axiom.layer3_math_model.geometry_model import Polygon
        kb.polygons["ABC"] = Polygon(name="ABC", vertices=["A", "B", "C"], polygon_type="triangle")
        kb.get_or_create_angle("A", "B", "C", degrees=90.0, is_right=True)
        kb.get_or_create_segment("A", "B", length=6.0)
        kb.get_or_create_segment("B", "C", length=8.0)

        engine = GeometricInferenceEngine(kb)
        steps = engine.run_inference()

        self.assertGreaterEqual(len(steps), 1)
        self.assertEqual(steps[0].theorem, "Pythagorean Theorem")
        ac = kb.get_or_create_segment("A", "C")
        self.assertEqual(ac.length, 10.0)

    def test_triangle_angle_sum_relational(self):
        kb = GeometricKnowledgeBase()
        from engine.axiom.layer3_math_model.geometry_model import Polygon
        kb.polygons["ABC"] = Polygon(name="ABC", vertices=["A", "B", "C"], polygon_type="triangle")
        kb.get_or_create_angle("B", "A", "C", degrees=40.0)
        kb.get_or_create_angle("A", "B", "C", degrees=60.0)

        engine = GeometricInferenceEngine(kb)
        steps = engine.run_inference()

        self.assertGreaterEqual(len(steps), 1)
        angC = kb.get_or_create_angle("A", "C", "B")
        self.assertEqual(angC.degrees, 80.0)
        self.assertEqual(steps[0].theorem, "Triangle Angle Sum Theorem")

if __name__ == "__main__":
    unittest.main()
