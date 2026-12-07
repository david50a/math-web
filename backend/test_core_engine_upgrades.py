import math
import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(BASE_DIR, "engine")
for p in (BASE_DIR, ENGINE_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from math_models import (
    Add,
    Const,
    Exp,
    Ln,
    Mul,
    Pow,
    Var,
    eval_ast,
    parse_expr,
    simplify,
    to_latex,
    to_string,
)
from engine.derivative import (
    chain_rule,
    derive,
    nth_derivative,
    power_rule,
    product_rule,
    quotient_rule,
)
from engine.core.models import TutorCheckpoint
from engine.core.orchestrator import orchestrator
from engine.core.tutor import InteractiveTutorManager


def _numeric_derivative(node, x0: float, h: float = 1e-6) -> float:
    return (eval_ast(node, x0 + h) - eval_ast(node, x0 - h)) / (2.0 * h)


class TestMathModelsUpgrades(unittest.TestCase):
    def test_parse_negative_fractional_and_variable_exponents(self):
        n1 = parse_expr("x^(-2)")
        self.assertAlmostEqual(eval_ast(n1, 2.0), 0.25, places=6)

        n2 = parse_expr("x^(1/2)")
        self.assertAlmostEqual(eval_ast(n2, 9.0), 3.0, places=6)
        self.assertIn(r"\sqrt{x}", to_latex(n2))

        n3 = parse_expr("2^x")
        self.assertAlmostEqual(eval_ast(n3, 3.0), 8.0, places=6)

        n4 = parse_expr("x^x")
        self.assertAlmostEqual(eval_ast(n4, 2.0), 4.0, places=6)

    def test_parse_implicit_mul_unicode_unary_plus_and_scientific(self):
        n1 = parse_expr("+2sin(x) + x(x + 1)")
        self.assertAlmostEqual(eval_ast(n1, 1.0), 2 * math.sin(1.0) + 2.0, places=6)

        n2 = parse_expr("x² − 3x + 2")
        self.assertAlmostEqual(eval_ast(n2, 4.0), 6.0, places=6)

        n3 = parse_expr("1e-3 * x")
        self.assertAlmostEqual(eval_ast(n3, 1000.0), 1.0, places=6)

        n4 = parse_expr("sin(pi/2) + t")
        self.assertAlmostEqual(eval_ast(n4, {"t": 4.0}), 5.0, places=6)

    def test_algebraic_simplification(self):
        # Like terms: 2x + 3x -> 5x
        s1 = simplify(parse_expr("2*x + 3*x"))
        self.assertEqual(to_string(s1), "(5 * x)")

        # Cancellation: x - x -> 0
        s2 = simplify(parse_expr("x - x"))
        self.assertEqual(to_string(s2), "0")

        # Same-base product & nested power
        s3 = simplify(Mul(Pow(Var("x"), 2), Pow(Var("x"), 3)))
        self.assertEqual(to_string(s3), "(x^5)")

        s4 = simplify(Pow(Pow(Var("x"), 2), 3))
        self.assertEqual(to_string(s4), "(x^6)")

        # Exp/Ln inverse cancellations
        self.assertEqual(to_string(simplify(Ln(Exp(Var("x"))))), "x")
        self.assertEqual(to_string(simplify(Exp(Ln(Var("x"))))), "x")


class TestDerivativeEngineUpgrades(unittest.TestCase):
    def test_previously_missing_elementary_derivatives(self):
        cases = [
            ("tan(x)", 0.4),
            ("sec(x)", 0.4),
            ("csc(x)", 0.6),
            ("cot(x)", 0.6),
            ("arcsin(x)", 0.3),
            ("arccos(x)", 0.3),
            ("arctan(2*x)", 0.5),
            ("sinh(x)", 0.7),
            ("cosh(x)", 0.7),
            ("tanh(x)", 0.7),
            ("2^x", 1.2),
        ]
        for expr_s, x0 in cases:
            with self.subTest(expr=expr_s):
                node = parse_expr(expr_s)
                d_node, steps = derive(node)
                self.assertTrue(len(steps) >= 1)
                expected = _numeric_derivative(node, x0)
                actual = eval_ast(d_node, x0)
                self.assertAlmostEqual(actual, expected, places=4)

    def test_fixed_rule_helpers_no_infinite_loop_or_nameerror(self):
        p_res, p_steps = power_rule(parse_expr("(2*x + 1)^3"))
        self.assertAlmostEqual(eval_ast(p_res, 1.0), 54.0, places=5)
        self.assertTrue(len(p_steps) > 0)

        pr_res, pr_steps = product_rule(parse_expr("x * sin(x)"))
        self.assertAlmostEqual(eval_ast(pr_res, 0.5), math.sin(0.5) + 0.5 * math.cos(0.5), places=5)
        self.assertTrue(len(pr_steps) > 0)

        q_res, q_steps = quotient_rule(parse_expr("(x^2 + 1) / (x + 1)"))
        x0 = 2.0
        # d/dx [(x^2+1)/(x+1)] = (2x(x+1) - (x^2+1)) / (x+1)^2 = (12 - 5)/9 = 7/9
        self.assertAlmostEqual(eval_ast(q_res, x0), 7.0 / 9.0, places=5)
        self.assertTrue(any("Quotient Rule" in s.description for s in q_steps))

        c_res, c_steps = chain_rule(parse_expr("tan(3*x)"))
        self.assertAlmostEqual(eval_ast(c_res, 0.2), 3.0 / (math.cos(0.6) ** 2), places=5)
        self.assertTrue(len(c_steps) > 0)

    def test_constant_multiple_partial_and_higher_order(self):
        # Constant multiple should not emit noisy "(3)' is 0" product-rule step
        d_cm, steps_cm = derive(parse_expr("3*x^2"))
        self.assertAlmostEqual(eval_ast(d_cm, 2.0), 12.0, places=6)
        self.assertFalse(any("Product Rule" in s.description for s in steps_cm))

        # Partial derivative wrt y
        d_part, _ = derive(parse_expr("x^2*y + y^3"), wrt="y")
        self.assertAlmostEqual(eval_ast(d_part, {"x": 2.0, "y": 3.0}), 4.0 + 27.0, places=6)

        # Higher-order derivative: d^3/dx^3 (x^4) = 24x
        d3, steps_3 = nth_derivative(parse_expr("x^4"), order=3)
        self.assertAlmostEqual(eval_ast(d3, 2.0), 48.0, places=6)
        self.assertTrue(any("3rd derivative" in s.description for s in steps_3))


class TestUniversalCoreEngineUpgrades(unittest.TestCase):
    def test_ode_solver_and_verification(self):
        r1 = orchestrator.solve("Solve differential equation y' + 2*y = 0", domain="auto", interactive=False)
        self.assertEqual(r1.domain, "math")
        self.assertTrue(r1.success)
        self.assertTrue(r1.verification.verified)
        self.assertEqual(r1.difficulty, "advanced")
        self.assertIn("exp(-2*x)", str(r1.final_answer))

        r2 = orchestrator.solve("Solve ODE y'' + y = 0", domain="auto", interactive=False)
        self.assertTrue(r2.success)
        self.assertTrue(r2.verification.verified)
        self.assertIn("sin(x)", str(r2.final_answer))
        self.assertIn("cos(x)", str(r2.final_answer))

    def test_taylor_and_maclaurin_series(self):
        r = orchestrator.solve("Maclaurin series of sin(x) order 5", domain="auto", interactive=False)
        self.assertEqual(r.domain, "math")
        self.assertTrue(r.success)
        self.assertTrue(r.verification.verified)
        self.assertEqual(r.difficulty, "advanced")
        self.assertIn("x**3/6", str(r.final_answer))
        self.assertIn("x**5/120", str(r.final_answer))

    def test_symbolic_summation(self):
        r1 = orchestrator.solve("sum of k^2 from k=1 to n", domain="auto", interactive=False)
        self.assertTrue(r1.success)
        self.assertTrue(r1.verification.verified)
        self.assertIn("n", str(r1.final_answer))

        r2 = orchestrator.solve("sum(1/2^k, k, 0, oo)", domain="auto", interactive=False)
        self.assertTrue(r2.success)
        self.assertEqual(str(r2.final_answer), "2")

    def test_lhopital_limit_and_one_sided_limit(self):
        r1 = orchestrator.solve("limit of sin(x)/x as x -> 0", domain="auto", interactive=False)
        self.assertTrue(r1.success)
        self.assertEqual(str(r1.final_answer), "1")
        self.assertTrue(any("L'Hôpital" in s.title for s in r1.steps))

        r2 = orchestrator.solve("limit of 1/x as x -> 0+", domain="auto", interactive=False)
        self.assertTrue(r2.success)
        self.assertEqual(str(r2.final_answer), "oo")

    def test_higher_order_and_partial_derivatives_via_orchestrator(self):
        r1 = orchestrator.solve("Find the second derivative of x^4 + sin(x)", domain="auto", interactive=False)
        self.assertTrue(r1.success)
        self.assertTrue(r1.verification.verified)
        self.assertEqual(r1.difficulty, "advanced")
        self.assertIn("12", str(r1.final_answer))

        r2 = orchestrator.solve("partial derivative of x^2*y + y^3 with respect to y", domain="auto", interactive=False)
        self.assertTrue(r2.success)
        self.assertTrue(r2.verification.verified)
        self.assertEqual(r2.metadata.get("math_topic"), "calculus_partial_derivative")

    def test_integral_and_matrix_cross_verification(self):
        r_int = orchestrator.solve("integrate 3*x^2 + cos(x)", domain="auto", interactive=False)
        self.assertTrue(r_int.success)
        self.assertTrue(r_int.verification.verified)
        self.assertIn("Differentiation Check", r_int.verification.method)

        r_inv = orchestrator.solve("inv([[4, 7], [2, 6]])", domain="auto", interactive=False)
        self.assertTrue(r_inv.success)
        self.assertTrue(r_inv.verification.verified)
        self.assertIn("A·A⁻¹ = I", r_inv.verification.method)

        r_eig = orchestrator.solve("eigenvectors of [[2, 1], [1, 2]]", domain="auto", interactive=False)
        self.assertTrue(r_eig.success)
        self.assertTrue(r_eig.verification.verified)
        self.assertIn("3", str(r_eig.final_answer))

    def test_difficulty_classification_and_timing_metadata(self):
        r_beg = orchestrator.solve("Solve 3x + 5 = 20", domain="auto", interactive=False)
        self.assertEqual(r_beg.difficulty, "beginner")
        self.assertIn("execution_time_ms", r_beg.metadata)

        r_adv = orchestrator.solve("Solve ODE y' + 2y = 0", domain="auto", interactive=False)
        self.assertEqual(r_adv.difficulty, "advanced")
        self.assertIn("execution_time_ms", r_adv.metadata)

    def test_tutor_math_and_numeric_equivalence(self):
        cp = TutorCheckpoint(
            checkpoint_id="t1",
            step_index=1,
            prompt="What is the slope?",
            expected_concepts=["1/2", "2*x"],
        )
        ok1, _ = InteractiveTutorManager._check_answer("0.5", cp)
        ok2, _ = InteractiveTutorManager._check_answer("2x", cp)
        bad, _ = InteractiveTutorManager._check_answer("0.75", cp)
        self.assertTrue(ok1)
        self.assertTrue(ok2)
        self.assertFalse(bad)


if __name__ == "__main__":
    unittest.main()
