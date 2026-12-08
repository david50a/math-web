import os
import sys
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import unittest
from engine.axiom import solve_axiom

class TestAxiom5Layers(unittest.TestCase):
    def test_vehicle_rate_problem(self):
        # A vehicle travels 150 kilometers in 3 hours
        # Semantic: entity vehicle, distance 150 km, time 3 hr
        # Math: v = d / t = 150 / 3 = 50 km/h
        result = solve_axiom("A vehicle travels 150 kilometers in 3 hours. What is the speed?")
        self.assertTrue(result.success)
        self.assertEqual(result.explanation.final_numeric_value, 50.0)
        self.assertEqual(result.explanation.target_variable, "v")
        self.assertIn("50", result.explanation.final_answer)
        self.assertTrue(result.verification.is_verified)
        self.assertGreaterEqual(len(result.explanation.steps), 2)

    def test_ladder_trigonometry_problem(self):
        # ladder leans against vertical wall, forming 65 angle with ground, base 2.5m away
        # Math: h = 2.5 * tan(65 deg) = 5.3613 m
        result = solve_axiom(
            "ladder leans against a vertical wall, forming a 65 angle with the ground. "
            "If the base of the ladder is 2.5 meter away from the wall: How high up the wall does the ladder reach?"
        )
        self.assertTrue(result.success)
        val = result.explanation.final_numeric_value
        self.assertAlmostEqual(val, 5.3613, places=2)
        self.assertEqual(result.explanation.target_variable, "h")
        self.assertIn("5.36", result.explanation.final_answer)
        self.assertTrue(result.verification.is_verified)

    def test_pure_algebra_equality(self):
        # 3x + 5 = 20 -> 3x = 15 -> x = 5
        result = solve_axiom("Solve the equation 3*x + 5 = 20")
        self.assertTrue(result.success)
        self.assertEqual(result.explanation.final_numeric_value, 5.0)
        self.assertEqual(result.explanation.target_variable, "x")
        self.assertTrue(result.verification.is_verified)

    def test_semantic_separation_entities_independent(self):
        # Verify that entity vehicle or train or spaceship produces identical mathematical reasoning
        res_vehicle = solve_axiom("A vehicle travels 150 km in 3 hours. Find the speed.")
        res_train = solve_axiom("A train travels 150 km in 3 hours. Find the speed.")
        res_spaceship = solve_axiom("A spaceship travels 150 km in 3 hours. Find the speed.")

        self.assertEqual(res_vehicle.explanation.final_numeric_value, 50.0)
        self.assertEqual(res_train.explanation.final_numeric_value, 50.0)
        self.assertEqual(res_spaceship.explanation.final_numeric_value, 50.0)
        # All three use the exact same constraint system v = d/t without branching on 'vehicle', 'train', or 'spaceship'
        self.assertEqual(res_vehicle.math_model.system_type, "kinematic")
        self.assertEqual(res_train.math_model.system_type, "kinematic")
        self.assertEqual(res_spaceship.math_model.system_type, "kinematic")

    def test_right_triangle_pythagorean_leg_and_area(self):
        # Regression: "triangle" must not trigger "angle" trig mode, and "one leg" must not inject 1.0
        q = (
            "The hypotenuse of a right triangle is 13 cm and one leg is 5 cm. "
            "What is the length of the other leg and the triangle area?"
        )
        result = solve_axiom(q)
        self.assertTrue(result.success)
        self.assertEqual(result.math_model.system_type, "geometric")
        self.assertAlmostEqual(result.reasoning_state.solved_values.get("b"), 12.0, places=3)
        self.assertAlmostEqual(result.reasoning_state.solved_values.get("A"), 30.0, places=3)
        self.assertIn("12 cm", result.explanation.final_answer)
        self.assertIn("30", result.explanation.final_answer)
        self.assertTrue(result.verification.is_verified)

if __name__ == "__main__":
    unittest.main()
