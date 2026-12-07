"""Unit & integration tests for AxiomAdapter across existing Axiom solvers."""

from __future__ import annotations

import os
import sys
import unittest

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from engine.video.adapters import AxiomAdapter
from engine.video.models import SolutionDomain
from engine.video.validation import validate_solution


class TestAxiomAdapter(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = AxiomAdapter()

    def test_quadratic_factoring_x2_minus_5x_plus_6(self) -> None:
        sol = self.adapter.solve("x^2 - 5x + 6 = 0")
        val = validate_solution(sol)
        self.assertTrue(val.is_valid, f"Validation errors: {val.errors}")
        self.assertEqual(sol.domain, SolutionDomain.ALGEBRA)
        self.assertEqual(sol.topic, "quadratic_factoring")
        self.assertTrue(sol.verification.is_verified)
        self.assertEqual(sol.verification.residuals, [0.0, 0.0])

        titles = [s.title for s in sol.steps]
        self.assertIn("Original Equation", titles)
        self.assertIn("Factorization", titles)
        self.assertIn("Zero Product Property", titles)
        self.assertIn("Final Solutions", titles)
        self.assertIn("2", sol.final_answer)
        self.assertIn("3", sol.final_answer)
        self.assertIsNotNone(sol.graph_spec)
        self.assertEqual(sol.graph_spec.roots, [2.0, 3.0])

    def test_derivative_solver(self) -> None:
        sol = self.adapter.solve("derive(x^3 + 2*x)")
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertEqual(sol.domain, SolutionDomain.CALCULUS)
        self.assertEqual(sol.topic, "calculus_derivative")
        self.assertIsNotNone(sol.graph_spec)
        self.assertIsNotNone(sol.graph_spec.secondary_expression)

    def test_integral_solver(self) -> None:
        sol = self.adapter.solve("integrate(x^2 + 3*x)")
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertEqual(sol.domain, SolutionDomain.CALCULUS)
        self.assertEqual(sol.topic, "calculus_integral")
        self.assertIn("+ C", sol.final_answer)

    def test_linear_algebra_determinant_and_eigenvalues(self) -> None:
        det_sol = self.adapter.solve("det([[1, 2], [3, 4]])")
        self.assertTrue(validate_solution(det_sol).is_valid)
        self.assertEqual(det_sol.domain, SolutionDomain.LINEAR_ALGEBRA)
        self.assertIn("-2", det_sol.final_answer)

        eig_sol = self.adapter.solve("eigen([[1, 2], [2, 1]])")
        self.assertTrue(validate_solution(eig_sol).is_valid)
        self.assertEqual(eig_sol.domain, SolutionDomain.LINEAR_ALGEBRA)
        self.assertEqual(eig_sol.topic, "eigenvalues")

    def test_statistics_solver(self) -> None:
        sol = self.adapter.solve("mean([10, 20, 30, 40, 50])")
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertEqual(sol.domain, SolutionDomain.STATISTICS)
        self.assertIn("30", sol.final_answer)

    def test_physics_via_orchestrator(self) -> None:
        sol = self.adapter.solve(
            "A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find the final velocity.",
            domain_hint="physics",
        )
        self.assertTrue(validate_solution(sol).is_valid)
        self.assertEqual(sol.domain, SolutionDomain.PHYSICS)
        self.assertIn("15", sol.final_answer)

    def test_adapt_api_solve_payload(self) -> None:
        payload = {
            "equation": "x^2 - 5x + 6 = 0",
            "equationType": "Algebra",
            "summary": "Quadratic equation",
            "finalAnswer": "x = 2, x = 3",
            "scenes": [
                {"sceneNumber": 1, "title": "Step 1", "explanation": "Write equation", "primaryMath": "x^2 - 5x + 6 = 0"},
            ],
        }
        sol = self.adapter.adapt_equation_solution_payload(payload)
        self.assertEqual(sol.topic, "quadratic_factoring")
        self.assertTrue(any(s.title == "Zero Product Property" for s in sol.steps))


if __name__ == "__main__":
    unittest.main()
