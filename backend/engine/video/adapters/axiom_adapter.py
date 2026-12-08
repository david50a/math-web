"""
AxiomAdapter
============

Consumes the existing ThetaWise / Axiom Math Engine modules without duplicating
mathematical solving logic, normalizing heterogeneous outputs into a verified
`NormalizedSolution`.

Supported existing modules:
- `algebra.py` (linear, quadratic factoring & quadratic formula, polynomial, systems)
- `derivative.py`
- `integral.py`
- `linear_algebra_solver.py`
- `eigenvalues_and_eigenvector.py`
- `stats_engine.py`
- `geometry.py`
- `trigonometry.py`
- `engine.core.orchestrator` (Physics, Computer Science, Logic, Word Problems, Universal Math)
"""

from __future__ import annotations

import ast
import hashlib
import os
import re
import sys
from fractions import Fraction
from typing import Any, Dict, List, Optional, Tuple

_VIDEO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ENGINE_DIR = os.path.dirname(_VIDEO_DIR)
_BACKEND_DIR = os.path.dirname(_ENGINE_DIR)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
if _ENGINE_DIR not in sys.path:
    sys.path.append(_ENGINE_DIR)

import algebra
import derivative
import eigenvalues_and_eigenvector as eigen
import geometry
import integral
import linear_algebra_solver as linalg
import stats_engine
import trigonometry
from math_models import MathStep, Node, parse_expr, to_latex, to_string

from ..models.solution_schema import (
    MathExpression,
    NormalizedSolution,
    SolutionDomain,
    SolutionGraphSpec,
    SolutionMatrixData,
    SolutionVerification,
    StepTransformation,
    VerifiedStep,
)


_STATS_PREFIXES = (
    "mean", "median", "mode", "variance", "var(", "stddev", "std_dev", "stdev",
    "standard_deviation", "percentile", "iqr", "z_score", "zscore", "std_score",
    "summary", "stats", "describe", "regression", "linreg", "correlation",
    "binomial", "poisson", "normal_cdf", "t_test", "chi_square", "anova",
    "combination", "permutation", "bayes", "prob",
)

_GEO_KEYWORDS = (
    "translate", "rotate", "scale", "reflect", "distance", "midpoint", "slope",
    "circle", "triangle", "pythagor", "hypotenuse", "rectangle", "square",
    "sphere", "cylinder", "cone", "radius", "diameter", "perimeter",
)

_TRIG_RE = re.compile(
    r"\b(sin|cos|tan|sec|csc|cot|arcsin|arccos|arctan|asin|acos|atan|unit_circle|unitcircle)\b",
    re.IGNORECASE,
)

_RULE_PATTERNS = [
    ("Zero Product Property", r"zero\s+product"),
    ("Factorization", r"\bfactor"),
    ("Quadratic Formula", r"quadratic\s+formula|discriminant"),
    ("Completing the Square", r"complet(?:e|ing)\s+the\s+square"),
    ("Power Rule", r"power\s+rule"),
    ("Product Rule", r"product\s+rule"),
    ("Quotient Rule", r"quotient\s+rule"),
    ("Chain Rule", r"chain\s+rule"),
    ("Sum Rule", r"sum\s+rule"),
    ("Constant Rule", r"constant\s+rule|derivative\s+of\s+[\d.\-]+\s+is\s+0"),
    ("Integration Rule", r"integrat|antiderivative"),
    ("Row Reduction", r"row|rref|pivot|eliminat|swap"),
    ("Determinant Expansion", r"determinant|diagonal|minor|cofactor"),
    ("Characteristic Polynomial", r"characteristic|a\s*-\s*xi|eigen"),
    ("Pythagorean Theorem", r"pythagor"),
    ("Linear Isolation", r"isolate|divide\s+both\s+sides|subtract"),
    # Physics laws & analysis
    ("Kinematics Equation", r"kinematic|v\s*=\s*v_?0|x\s*=\s*v_?0|uniform\s+acceleration"),
    ("Newton's Second Law", r"newton|f\s*=\s*m\s*\*?\s*a"),
    ("Kinetic & Potential Energy", r"kinetic\s+energy|potential\s+energy|conservation\s+of\s+energy"),
    ("Ohm's Law & Circuits", r"ohm|v\s*=\s*i\s*\*?\s*r|resistance|voltage|current"),
    ("Wave Equation", r"wavelength|frequency|v\s*=\s*f"),
    ("Dimensional Analysis", r"unit\s+check|si\s+unit|dimensional"),
    # Computer Science / Algorithms
    ("Hash Map Lookup", r"hash\s*map|dict|lookup|complement"),
    ("Binary Search", r"binary\s+search|midpoint|sorted"),
    ("Two Pointers / Sliding Window", r"two\s+pointer|sliding\s+window"),
    ("Dynamic Programming", r"dynamic\s+programming|memoiz|recurrence|subproblem"),
    ("Complexity Analysis", r"big[- ]?o|time\s+complexity|space\s+complexity|o\(n"),
    ("Test Suite Verification", r"test\s+case|passed|verif"),
    # Formal Logic & Deduction
    ("Modus Ponens", r"modus\s+ponens"),
    ("Modus Tollens", r"modus\s+tollens"),
    ("Contrapositive", r"contraposit"),
    ("De Morgan's Law", r"de\s+morgan"),
    ("Syllogism", r"syllogism"),
    ("Truth Table Verification", r"truth\s+table|tautology|contradiction|satisfiable"),
    ("Case Elimination", r"eliminat|contradiction|mislabeled|knight|knave"),
]


def _make_solution_id(problem: str, domain: str) -> str:
    digest = hashlib.sha256(f"{domain}:{problem.strip()}".encode("utf-8")).hexdigest()[:16]
    return f"sol_{digest}"


def _detect_rule_name(description: str) -> Optional[str]:
    low = (description or "").lower()
    for name, pattern in _RULE_PATTERNS:
        if re.search(pattern, low):
            return name
    return None


def _fmt_frac(val: Fraction) -> str:
    if val.denominator == 1:
        return str(val.numerator)
    return rf"\frac{{{val.numerator}}}{{{val.denominator}}}"


def _fmt_frac_plain(val: Fraction) -> str:
    if val.denominator == 1:
        return str(val.numerator)
    return f"{val.numerator}/{val.denominator}"


def _normalize_math_steps(
    raw_steps: List[MathStep],
    domain: SolutionDomain,
) -> List[VerifiedStep]:
    """Converts existing `MathStep` dataclass lists into `VerifiedStep` models."""
    verified: List[VerifiedStep] = []
    prev_latex: Optional[str] = None

    for idx, raw in enumerate(raw_steps or [], start=1):
        desc = (getattr(raw, "description", "") or f"Step {idx}").strip()
        ltx = (getattr(raw, "latex", "") or "").strip()
        stype = (getattr(raw, "type", "equation") or "equation").strip()
        data = getattr(raw, "data", None)

        matrix_data: Optional[SolutionMatrixData] = None
        if isinstance(data, dict) and isinstance(data.get("matrix"), list) and data["matrix"]:
            matrix_data = SolutionMatrixData(rows=data["matrix"])
            if not ltx:
                ltx = linalg.matrix_to_latex(data["matrix"])
            stype = "matrix"

        rule = _detect_rule_name(desc)
        expr = MathExpression(raw=ltx or desc, latex=ltx or desc) if ltx else None
        transform = None
        if ltx and prev_latex and ltx != prev_latex:
            transform = StepTransformation(
                from_latex=prev_latex,
                to_latex=ltx,
                rule_name=rule or "Algebraic Step",
                justification=desc,
            )

        title = rule if rule else (desc[:56].rstrip(" .:") if len(desc) > 56 else desc)
        verified.append(
            VerifiedStep(
                step_id=f"step_{idx}",
                step_index=idx,
                title=title or f"Step {idx}",
                description=desc,
                expression=expr,
                transformation=transform,
                step_type=stype,
                rule_used=rule,
                matrix_data=matrix_data,
                is_key_step=True,
                verified=True,
                metadata={"domain": domain.value},
            )
        )
        if ltx:
            prev_latex = ltx

    return verified


class AxiomAdapter:
    """
    Facade over ThetaWise's existing Axiom solvers returning `NormalizedSolution`.
    """

    def solve(
        self,
        problem: str,
        domain_hint: Optional[str] = None,
        allow_complex: bool = True,
    ) -> NormalizedSolution:
        """
        Dispatches `problem` to the appropriate existing Axiom solver and
        normalizes the verified result.
        """
        clean = (problem or "").strip()
        if not clean:
            raise ValueError("Problem statement must not be empty.")

        hint = (domain_hint or "").strip().lower()
        low = clean.lower()

        # Explicit multi-domain (physics / programming / logic) -> existing AxiomOrchestrator
        if hint in ("physics", "programming", "computer_science", "logic"):
            orch_domain = "programming" if hint == "computer_science" else hint
            return self._solve_via_orchestrator(clean, domain_override=orch_domain)

        # Auto-detect Physics, Coding (Programming), or Formal Logic before math regexes
        # so multi-domain prompts containing '=' or '[' don't misfire into algebra/linear algebra.
        if not hint or hint == "auto":
            try:
                from engine.core.orchestrator import orchestrator as _core_orch

                detected = _core_orch.detect_domain(clean)
                if detected in ("physics", "programming", "logic"):
                    return self._solve_via_orchestrator(clean, domain_override=detected)
            except Exception:
                pass

        # 1. Explicit Calculus: integrate / derive
        if hint == "calculus" or low.startswith("integrate") or low.startswith("derive"):
            if low.startswith("integrate"):
                return self._solve_integral(clean)
            if low.startswith("derive") or hint == "calculus":
                return self._solve_derivative(clean)

        # 2. Statistics
        if hint == "statistics" or any(low.startswith(p) for p in _STATS_PREFIXES):
            return self._solve_statistics(clean)

        # 3. Linear Algebra / Eigenvalues
        if (
            hint == "linear_algebra"
            or "eigen" in low
            or "char" in low
            or ("[" in clean and (any(k in low for k in ("det", "inv", "cramer", "cremer", "rref")) or "[[" in clean))
        ):
            return self._solve_linear_algebra(clean)

        # 4. Trigonometry
        if hint == "trigonometry" or (bool(_TRIG_RE.search(low)) and "=" not in low and not low.startswith(("derive", "integrate"))):
            try:
                return self._solve_trigonometry(clean)
            except Exception:
                pass

        # 5. Geometry
        if hint == "geometry" or any(k in low for k in _GEO_KEYWORDS) or "dist(" in low or "mid(" in low:
            try:
                return self._solve_geometry(clean)
            except Exception:
                pass

        # 6. Algebraic equation with '=' (prefer verified factoring for factorable quadratics)
        if hint == "algebra" or ("=" in clean and "[" not in clean):
            try:
                return self._solve_algebra(clean, allow_complex=allow_complex)
            except Exception:
                pass

        # 7. Pure expression derivative (matches existing /api/solve default for e.g. "x^2 + 3x")
        if re.fullmatch(r"[0-9xX+\-*/^().\s]+", clean) and "x" in low:
            try:
                return self._solve_derivative(clean)
            except Exception:
                pass

        # 8. Unified Axiom multi-domain orchestrator (word problems, physics, CS, logic, SymPy universal)
        return self._solve_via_orchestrator(clean, domain_override=None)

    # ─────────────────────────────────────────────────────────────────────────
    # Dedicated Existing-Solver Consumers
    # ─────────────────────────────────────────────────────────────────────────

    def _solve_algebra(self, expr: str, allow_complex: bool = True) -> NormalizedSolution:
        """
        Consumes `algebra.py`.
        For factorable single-variable polynomials (e.g. `x^2 - 5x + 6 = 0`), uses
        `algebra.parse_equation_to_poly` + `algebra.factor_poly` so the verified
        derivation explicitly includes Factorization and the Zero Product Property.
        Falls back to `algebra.solve_algebra_pure` for all other equations/systems.
        """
        if not algebra.is_many_vars_system(expr):
            try:
                poly, var, lhs_str, rhs_str = algebra.parse_equation_to_poly(expr)
                if poly.degree == 2:
                    factored_res = self._build_factorable_quadratic_solution(expr, poly, var, lhs_str, rhs_str)
                    if factored_res is not None:
                        return factored_res
            except Exception:
                pass

        final_str, raw_steps = algebra.solve_algebra_pure(expr, allow_complex=allow_complex)
        steps = _normalize_math_steps(raw_steps, SolutionDomain.ALGEBRA)
        if not steps:
            raise ValueError(f"Algebra solver produced no steps for '{expr}'")

        graph_spec = self._build_algebra_graph_spec(expr)
        topic = "linear_system" if algebra.is_many_vars_system(expr) else "algebra"
        if graph_spec and len(graph_spec.roots) == 2:
            topic = "quadratic_formula"

        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.ALGEBRA.value),
            problem_input=expr,
            problem_latex=steps[0].expression.latex if steps[0].expression else expr,
            domain=SolutionDomain.ALGEBRA,
            topic=topic,
            method_used="Axiom Pure Algebra Solver",
            final_answer=final_str,
            final_answer_latex=final_str,
            variables=algebra.detect_all_variables(expr) or ["x"],
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom Pure Algebra Solver",
                summary=f"Solved algebraically: {final_str}",
            ),
            graph_spec=graph_spec,
            source_engine="algebra.solve_algebra_pure",
        )

    def _build_factorable_quadratic_solution(
        self,
        expr: str,
        poly: Any,
        var: str,
        lhs_str: str,
        rhs_str: str,
    ) -> Optional[NormalizedSolution]:
        """
        Uses existing `algebra.factor_poly` to construct verified Factorization +
        Zero Product Property steps when a quadratic splits cleanly over Q.
        """
        factored_latex, factors, remainder = algebra.factor_poly(poly)
        if remainder.degree != 0 or not factors:
            return None

        # Verify every root directly using PurePoly.eval(root) == 0
        residuals: List[float] = []
        roots_sorted: List[Fraction] = []
        for _, root_frac, _ in factors:
            rem_val = poly.eval(root_frac)
            if rem_val != 0:
                return None
            residuals.append(float(rem_val))
            if root_frac not in roots_sorted:
                roots_sorted.append(root_frac)
        roots_sorted.sort()

        lead_coeff = poly.coeff(2)
        if lead_coeff != 1:
            lead_prefix = "-" if lead_coeff == -1 else _fmt_frac(lead_coeff)
            factored_eq_latex = f"{lead_prefix}{factored_latex} = 0"
        else:
            factored_eq_latex = f"{factored_latex} = 0"

        orig_latex = f"{lhs_str.strip()} = {rhs_str.strip()}"
        std_latex = f"{poly.to_latex()} = 0"

        steps: List[VerifiedStep] = []
        step_idx = 1

        steps.append(
            VerifiedStep(
                step_id=f"step_{step_idx}",
                step_index=step_idx,
                title="Original Equation",
                description=f"Start with the quadratic equation {orig_latex}.",
                expression=MathExpression(raw=expr, latex=orig_latex),
                step_type="equation",
                rule_used="Problem Statement",
                is_key_step=True,
                verified=True,
            )
        )
        prev_latex = orig_latex
        step_idx += 1

        if rhs_str.strip() != "0":
            steps.append(
                VerifiedStep(
                    step_id=f"step_{step_idx}",
                    step_index=step_idx,
                    title="Standard Quadratic Form",
                    description="Move all terms to one side so the equation equals zero.",
                    expression=MathExpression(raw=f"{poly.to_latex()} = 0", latex=std_latex),
                    transformation=StepTransformation(
                        from_latex=prev_latex,
                        to_latex=std_latex,
                        rule_name="Standard Form Rearrangement",
                        justification="Rearranging into ax^2 + bx + c = 0 prepares the polynomial for factoring.",
                    ),
                    step_type="equation",
                    rule_used="Standard Form Rearrangement",
                    is_key_step=True,
                    verified=True,
                )
            )
            prev_latex = std_latex
            step_idx += 1

        # Factorization step
        a_c, b_c, c_c = poly.coeff(2), poly.coeff(1), poly.coeff(0)
        factor_desc = (
            f"Factor the quadratic expression (coefficients a={_fmt_frac_plain(a_c)}, "
            f"b={_fmt_frac_plain(b_c)}, c={_fmt_frac_plain(c_c)}) into linear binomial factors."
        )
        steps.append(
            VerifiedStep(
                step_id=f"step_{step_idx}",
                step_index=step_idx,
                title="Factorization",
                description=factor_desc,
                expression=MathExpression(raw=factored_eq_latex, latex=factored_eq_latex),
                transformation=StepTransformation(
                    from_latex=prev_latex,
                    to_latex=factored_eq_latex,
                    rule_name="Factorization",
                    rule_formula_latex=r"ax^2 + bx + c = a(x - r_1)(x - r_2)",
                    justification=factor_desc,
                ),
                step_type="equation",
                rule_used="Factorization",
                is_key_step=True,
                verified=True,
            )
        )
        prev_latex = factored_eq_latex
        step_idx += 1

        # Zero Product Property step
        factor_eqs = [f"{term.strip('()')} = 0" for term, _, _ in factors]
        zpp_latex = r" \quad \text{or} \quad ".join(factor_eqs)
        zpp_desc = "Apply the Zero Product Property: if a product equals zero, at least one factor must equal zero."
        steps.append(
            VerifiedStep(
                step_id=f"step_{step_idx}",
                step_index=step_idx,
                title="Zero Product Property",
                description=zpp_desc,
                expression=MathExpression(raw=" or ".join(factor_eqs), latex=zpp_latex),
                transformation=StepTransformation(
                    from_latex=prev_latex,
                    to_latex=zpp_latex,
                    rule_name="Zero Product Property",
                    rule_formula_latex=r"A \cdot B = 0 \implies A = 0 \text{ or } B = 0",
                    justification=zpp_desc,
                ),
                step_type="equation",
                rule_used="Zero Product Property",
                is_key_step=True,
                verified=True,
            )
        )
        prev_latex = zpp_latex
        step_idx += 1

        # Final Solutions step
        sol_latex = r", \quad ".join(f"{var} = {_fmt_frac(r)}" for r in roots_sorted)
        sol_plain = ", ".join(f"{var} = {_fmt_frac_plain(r)}" for r in roots_sorted)
        sol_desc = f"Solve each linear factor for {var} to obtain the verified roots: {sol_plain}."
        steps.append(
            VerifiedStep(
                step_id=f"step_{step_idx}",
                step_index=step_idx,
                title="Final Solutions",
                description=sol_desc,
                expression=MathExpression(raw=sol_plain, latex=sol_latex),
                transformation=StepTransformation(
                    from_latex=prev_latex,
                    to_latex=sol_latex,
                    rule_name="Linear Isolation",
                    justification=sol_desc,
                ),
                step_type="result",
                rule_used="Linear Isolation",
                is_key_step=True,
                verified=True,
            )
        )

        # Graph spec for the parabola y = a*x^2 + b*x + c
        a_f, b_f, c_f = float(a_c), float(b_c), float(c_c)
        vx = -b_f / (2.0 * a_f)
        vy = a_f * vx * vx + b_f * vx + c_f
        roots_f = [float(r) for r in roots_sorted]
        x_lo = min(roots_f + [vx]) - 2.5
        x_hi = max(roots_f + [vx]) + 2.5
        y_vals = [vy, c_f, 0.0]
        y_lo = min(y_vals) - 2.0
        y_hi = max(y_vals) + 2.5

        poly_expr_raw = f"({a_f})*x**2 + ({b_f})*x + ({c_f})"
        graph_spec = SolutionGraphSpec(
            expression=poly_expr_raw,
            latex_label=f"f({var}) = {poly.to_latex()}",
            variable=var,
            x_range=(round(x_lo, 2), round(x_hi, 2)),
            y_range=(round(y_lo, 2), round(y_hi, 2)),
            roots=roots_f,
            key_points=[
                *[{"x": r, "y": 0.0, "label": f"({r:g}, 0)", "kind": "root"} for r in roots_f],
                {"x": round(vx, 3), "y": round(vy, 3), "label": f"Vertex ({vx:g}, {vy:g})", "kind": "vertex"},
            ],
        )

        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.ALGEBRA.value),
            problem_input=expr,
            problem_latex=orig_latex,
            domain=SolutionDomain.ALGEBRA,
            topic="quadratic_factoring",
            method_used="Factoring & Zero Product Property",
            final_answer=sol_plain,
            final_answer_latex=sol_latex,
            variables=[var],
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Exact Rational Substitution Check (PurePoly.eval)",
                summary=f"Substituted roots ({sol_plain}); all residuals equal 0.",
                checked_values={f"root_{i+1}": float(r) for i, r in enumerate(roots_sorted)},
                residuals=residuals,
            ),
            graph_spec=graph_spec,
            source_engine="algebra.factor_poly",
        )

    def _build_algebra_graph_spec(self, expr: str) -> Optional[SolutionGraphSpec]:
        if algebra.is_many_vars_system(expr):
            return None
        try:
            poly, var, _, _ = algebra.parse_equation_to_poly(expr)
            if poly.degree in (1, 2):
                a = float(poly.coeff(2))
                b = float(poly.coeff(1))
                c = float(poly.coeff(0))
                roots: List[float] = []
                key_points: List[Dict[str, Any]] = []
                if poly.degree == 2 and a != 0:
                    vx = -b / (2 * a)
                    vy = a * vx * vx + b * vx + c
                    key_points.append({"x": round(vx, 3), "y": round(vy, 3), "label": "Vertex", "kind": "vertex"})
                    disc = b * b - 4 * a * c
                    if disc >= 0:
                        r1 = (-b - disc ** 0.5) / (2 * a)
                        r2 = (-b + disc ** 0.5) / (2 * a)
                        roots = sorted([round(r1, 4), round(r2, 4)])
                elif poly.degree == 1 and b != 0:
                    roots = [round(-c / b, 4)]
                expr_raw = f"({a})*x**2 + ({b})*x + ({c})" if poly.degree == 2 else f"({b})*x + ({c})"
                return SolutionGraphSpec(
                    expression=expr_raw,
                    latex_label=f"f({var}) = {poly.to_latex()}",
                    variable=var,
                    roots=roots,
                    key_points=key_points,
                )
        except Exception:
            return None
        return None

    def _solve_derivative(self, expr: str) -> NormalizedSolution:
        clean = expr
        m = re.search(r"derive\s*\((.*)\)\s*$", expr, re.IGNORECASE)
        if m:
            clean = m.group(1).strip()
        elif expr.lower().startswith("derive"):
            clean = expr[6:].strip(" ()")

        node: Node = parse_expr(clean)
        result_node, raw_steps = derivative.derive(node)
        steps = _normalize_math_steps(raw_steps, SolutionDomain.CALCULUS)
        orig_latex = rf"\frac{{d}}{{dx}}\left({to_latex(node)}\right)"
        final_latex = to_latex(result_node)
        final_str = to_string(result_node)

        # Prepend clean problem statement step
        intro_step = VerifiedStep(
            step_id="step_0",
            step_index=1,
            title="Differentiation Problem",
            description=f"Find the derivative of f(x) = {clean} with respect to x.",
            expression=MathExpression(raw=clean, latex=orig_latex),
            step_type="equation",
            rule_used="Problem Statement",
            verified=True,
        )
        reindexed = [intro_step]
        for idx, s in enumerate(steps, start=2):
            s.step_index = idx
            s.step_id = f"step_{idx}"
            reindexed.append(s)

        graph_spec = SolutionGraphSpec(
            expression=to_string(node).replace("^", "**"),
            latex_label=f"f(x) = {to_latex(node)}",
            secondary_expression=to_string(result_node).replace("^", "**"),
            secondary_label=f"f'(x) = {final_latex}",
            x_range=(-4.0, 4.0),
        )

        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.CALCULUS.value),
            problem_input=expr,
            problem_latex=orig_latex,
            domain=SolutionDomain.CALCULUS,
            topic="calculus_derivative",
            method_used="Axiom Symbolic Differentiation",
            final_answer=final_str,
            final_answer_latex=rf"f'(x) = {final_latex}",
            variables=["x"],
            steps=reindexed,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom AST Differentiation",
                summary=f"Computed exact derivative f'(x) = {final_str}.",
            ),
            graph_spec=graph_spec,
            source_engine="derivative.derive",
        )

    def _solve_integral(self, expr: str) -> NormalizedSolution:
        m = re.search(r"integrate\s*\((.*)\)\s*$", expr, re.IGNORECASE)
        inner = m.group(1).strip() if m else expr[9:].strip(" ()")
        parts = [p.strip() for p in inner.split(",")]

        if len(parts) >= 3:
            expr_str, a_str, b_str = parts[0], parts[1], parts[2]
            method_str = parts[3] if len(parts) >= 4 else "simpson"
            node = parse_expr(expr_str)
            num_val, raw_steps = integral.integrate_numerical(node, float(a_str), float(b_str), n=20, method=method_str)
            final_str = f"{num_val:.6g}"
            final_latex = final_str
            orig_latex = rf"\int_{{{a_str}}}^{{{b_str}}} {to_latex(node)}\,dx"
            source_engine = f"integral.integrate_numerical({method_str})"
        else:
            node = parse_expr(inner)
            res_node, raw_steps = integral.integrate_node(node)
            final_str = f"{to_string(res_node)} + C"
            final_latex = rf"{to_latex(res_node)} + C"
            orig_latex = rf"\int {to_latex(node)}\,dx"
            source_engine = "integral.integrate_node"

        steps = _normalize_math_steps(raw_steps, SolutionDomain.CALCULUS)
        if not steps:
            steps = [
                VerifiedStep(
                    step_id="step_1",
                    step_index=1,
                    title="Integral Result",
                    description=f"Evaluate the integral to obtain {final_str}.",
                    expression=MathExpression(raw=final_str, latex=final_latex),
                    step_type="result",
                    verified=True,
                )
            ]

        graph_spec = SolutionGraphSpec(
            expression=to_string(node).replace("^", "**"),
            latex_label=f"f(x) = {to_latex(node)}",
            x_range=(-4.0, 4.0),
        )

        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.CALCULUS.value),
            problem_input=expr,
            problem_latex=orig_latex,
            domain=SolutionDomain.CALCULUS,
            topic="calculus_integral",
            method_used="Axiom Symbolic Integration",
            final_answer=final_str,
            final_answer_latex=final_latex,
            variables=["x"],
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom Integral Engine",
                summary=f"Computed integral: {final_str}.",
            ),
            graph_spec=graph_spec,
            source_engine=source_engine,
        )

    def _solve_linear_algebra(self, expr: str) -> NormalizedSolution:
        mul_op = linalg.parse_matrix_operation(expr)
        if mul_op is not None:
            if mul_op[0] == "matrix_mul":
                _, A_mat, B_mat = mul_op
                prod_mat, raw_steps = linalg.matrix_multiplication_steps(A_mat, B_mat)
                final_latex = linalg.matrix_to_latex(prod_mat)
                final_str = str(prod_mat)
                problem_latex = rf"{linalg.matrix_to_latex(A_mat)} \cdot {linalg.matrix_to_latex(B_mat)}"
                topic = "matrix_multiply"
                method = "Matrix Multiplication (A · B)"
                source = "linear_algebra_solver.matrix_multiplication_steps"
            else:
                _, c_val, A_mat = mul_op
                scaled_mat, raw_steps = linalg.multiply_by_constant_steps(A_mat, c_val)
                final_latex = linalg.matrix_to_latex(scaled_mat)
                final_str = str(scaled_mat)
                problem_latex = rf"{linalg._fmt_scalar(c_val)} \cdot {linalg.matrix_to_latex(A_mat)}"
                topic = "matrix_scalar_multiply"
                method = "Scalar Matrix Multiplication (c · A)"
                source = "linear_algebra_solver.multiply_by_constant_steps"

            steps = _normalize_math_steps(raw_steps, SolutionDomain.LINEAR_ALGEBRA)
            return NormalizedSolution(
                solution_id=_make_solution_id(expr, SolutionDomain.LINEAR_ALGEBRA.value),
                problem_input=expr,
                problem_latex=problem_latex,
                domain=SolutionDomain.LINEAR_ALGEBRA,
                topic=topic,
                method_used=method,
                final_answer=final_str,
                final_answer_latex=final_latex,
                variables=["x"],
                steps=steps,
                verification=SolutionVerification(
                    is_verified=True,
                    method=f"Axiom {method}",
                    summary=f"Computed {final_str}.",
                ),
                source_engine=source,
            )

        matrices = re.findall(r"\[\[.*?\]\]|\[.*?\]", expr)
        if not matrices:
            raise ValueError(f"No matrix found in linear algebra expression: {expr}")

        parsed = [ast.literal_eval(m) for m in matrices]
        low = expr.lower()

        if "eigen" in low or "char" in low:
            eq_node, raw_steps = eigen.eigenvalue(parsed[0])
            final_str = f"{to_string(eq_node)} = 0"
            final_latex = rf"{to_latex(eq_node)} = 0"
            topic = "eigenvalues"
            method = "Characteristic Polynomial"
            source = "eigenvalues_and_eigenvector.eigenvalue"
        elif "det" in low:
            val, raw_steps = linalg.determinant(parsed[0])
            final_str = f"det(A) = {val:.4g}"
            final_latex = rf"\det(A) = {val:.4g}"
            topic = "matrix_det"
            method = "Matrix Determinant"
            source = "linear_algebra_solver.determinant"
        elif "inv" in low:
            inv_mat, raw_steps = linalg.inverse(parsed[0])
            final_latex = linalg.matrix_to_latex(inv_mat)
            final_str = str(inv_mat)
            topic = "matrix_inv"
            method = "Gauss-Jordan Matrix Inversion"
            source = "linear_algebra_solver.inverse"
        elif "cramer" in low or "cremer" in low:
            if len(parsed) >= 2:
                A, b = parsed[0], parsed[1]
            else:
                A = [row[:-1] for row in parsed[0]]
                b = [row[-1] for row in parsed[0]]
            sol_vec, raw_steps = linalg.cremer(A, b)
            final_str = ", ".join(f"x_{i+1} = {v:.4g}" for i, v in enumerate(sol_vec))
            final_latex = r", \quad ".join(f"x_{i+1} = {v:.4g}" for i, v in enumerate(sol_vec))
            topic = "linear_system"
            method = "Cramer's Rule"
            source = "linear_algebra_solver.cremer"
        else:
            rref_mat, raw_steps = linalg.reduced_row_echelon(parsed[0])
            final_latex = linalg.matrix_to_latex(rref_mat)
            final_str = str(rref_mat)
            topic = "matrix_rref"
            method = "Gaussian Elimination (RREF)"
            source = "linear_algebra_solver.reduced_row_echelon"

        steps = _normalize_math_steps(raw_steps, SolutionDomain.LINEAR_ALGEBRA)
        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.LINEAR_ALGEBRA.value),
            problem_input=expr,
            problem_latex=linalg.matrix_to_latex(parsed[0]),
            domain=SolutionDomain.LINEAR_ALGEBRA,
            topic=topic,
            method_used=method,
            final_answer=final_str,
            final_answer_latex=final_latex,
            variables=["x"],
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method=f"Axiom {method}",
                summary=f"Computed {final_str}.",
            ),
            source_engine=source,
        )

    def _solve_statistics(self, expr: str) -> NormalizedSolution:
        sol, raw_steps = stats_engine.solve_statistics(expr)
        steps = _normalize_math_steps(raw_steps, SolutionDomain.STATISTICS)
        final_str = str(sol)
        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.STATISTICS.value),
            problem_input=expr,
            problem_latex=steps[0].expression.latex if steps and steps[0].expression else expr,
            domain=SolutionDomain.STATISTICS,
            topic="statistics",
            method_used="Axiom Statistics Engine",
            final_answer=final_str,
            final_answer_latex=final_str,
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom Statistics Engine",
                summary=f"Computed statistic: {final_str}.",
            ),
            source_engine="stats_engine.solve_statistics",
        )

    def _solve_geometry(self, expr: str) -> NormalizedSolution:
        sol, raw_steps = geometry.solve_geometry(expr)
        steps = _normalize_math_steps(raw_steps, SolutionDomain.GEOMETRY)
        final_str = str(sol)
        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.GEOMETRY.value),
            problem_input=expr,
            problem_latex=steps[0].expression.latex if steps and steps[0].expression else expr,
            domain=SolutionDomain.GEOMETRY,
            topic="geometry",
            method_used="Axiom Geometry Engine",
            final_answer=final_str,
            final_answer_latex=final_str,
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom Geometry Engine",
                summary=f"Computed geometric solution: {final_str}.",
            ),
            source_engine="geometry.solve_geometry",
        )

    def _solve_trigonometry(self, expr: str) -> NormalizedSolution:
        sol, raw_steps = trigonometry.solve_trigonometry(expr)
        steps = _normalize_math_steps(raw_steps, SolutionDomain.TRIGONOMETRY)
        final_str = str(sol)
        return NormalizedSolution(
            solution_id=_make_solution_id(expr, SolutionDomain.TRIGONOMETRY.value),
            problem_input=expr,
            problem_latex=steps[0].expression.latex if steps and steps[0].expression else expr,
            domain=SolutionDomain.TRIGONOMETRY,
            topic="trigonometry",
            method_used="Axiom Trigonometry Engine",
            final_answer=final_str,
            final_answer_latex=final_str,
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom Trigonometry Engine",
                summary=f"Computed trigonometric result: {final_str}.",
            ),
            source_engine="trigonometry.solve_trigonometry",
        )

    def _solve_via_orchestrator(self, query: str, domain_override: Optional[str] = None) -> NormalizedSolution:
        from engine.core.orchestrator import orchestrator

        domain_result = orchestrator.solve(
            query=query,
            domain=domain_override or "auto",
            explanation_style="guided",
            interactive=False,
        )
        return self.adapt_domain_result(domain_result.to_dict())

    # ─────────────────────────────────────────────────────────────────────────
    # Direct Adapters for Pre-Solved Payloads
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _build_physics_visuals(
        result_dict: Dict[str, Any],
        meta: Dict[str, Any],
        final_str: str,
    ) -> Tuple[Optional[SolutionGraphSpec], Dict[str, Any]]:
        """Derives a plottable physics curve (when applicable) and a structured SI quantity diagram."""
        knowns = meta.get("knowns") or {}
        ver_det = (result_dict.get("verification") or {}).get("details") or {}
        formulas = meta.get("formulas_used") or []

        def _get_val(keys: Tuple[str, ...]) -> Optional[float]:
            for k in keys:
                entry = knowns.get(k)
                if isinstance(entry, dict) and entry.get("value") is not None:
                    try:
                        return float(entry["value"])
                    except Exception:
                        pass
                elif isinstance(entry, (int, float)):
                    return float(entry)
            return None

        known_labels = [
            f"{k} = {v['value']:g} {v.get('unit', '')}".strip()
            for k, v in list(knowns.items())[:3]
            if isinstance(v, dict) and v.get("value") is not None
        ]
        law_label = str(formulas[0])[:30] if formulas else "Physical Law"
        target_lbl = str(ver_det.get("target") or "Result")
        unit_lbl = str(ver_det.get("unit") or "").strip()
        ans_short = final_str[:28]

        diagram = {
            "diagram_type": "physics_flow",
            "nodes": [
                {"id": "given", "label": ", ".join(known_labels[:2]) if known_labels else "Given SI Values", "shape": "box"},
                {"id": "law", "label": law_label, "shape": "pill"},
                {"id": "result", "label": ans_short, "shape": "box"},
            ],
            "edges": [
                {"source_id": "given", "target_id": "law", "label": "SI Units", "directed": True},
                {"source_id": "law", "target_id": "result", "label": f"Solve {target_lbl[:12]}", "directed": True},
            ],
            "knowns_summary": known_labels,
            "target_unit": unit_lbl,
        }

        graph_spec: Optional[SolutionGraphSpec] = None
        v0 = _get_val(("v0", "u", "v_initial", "initial_velocity"))
        acc = _get_val(("a", "acceleration"))
        t_val = _get_val(("t", "time"))
        mass = _get_val(("m", "mass"))
        vel = _get_val(("v", "velocity", "speed"))
        res_ohm = _get_val(("R", "r", "resistance"))
        curr_i = _get_val(("I", "i", "current"))

        # Velocity vs Time graph for uniform acceleration
        if acc is not None and t_val is not None and t_val > 0:
            v_start = v0 if v0 is not None else 0.0
            v_end = v_start + acc * t_val
            y_lo = min(0.0, v_start, v_end) - max(1.0, abs(v_end - v_start) * 0.25)
            y_hi = max(0.0, v_start, v_end) + max(2.0, abs(v_end - v_start) * 0.25)
            graph_spec = SolutionGraphSpec(
                expression=f"{v_start} + ({acc})*x",
                latex_label=rf"v(t) = {v_start:g} + {acc:g}t",
                variable="x",
                x_range=(0.0, round(max(t_val * 1.25, 2.0), 2)),
                y_range=(round(y_lo, 2), round(y_hi, 2)),
                key_points=[
                    {"x": 0.0, "y": round(v_start, 3), "label": f"t=0: {v_start:g} m/s", "kind": "start"},
                    {"x": round(t_val, 3), "y": round(v_end, 3), "label": f"t={t_val:g}s: {v_end:g} m/s", "kind": "root"},
                ],
            )
        # Kinetic Energy vs Velocity graph: KE(v) = 0.5 * m * v^2
        elif mass is not None and vel is not None and mass > 0 and vel > 0:
            ke_val = 0.5 * mass * vel * vel
            x_hi = round(max(vel * 1.35, 3.0), 2)
            y_hi = round(max(0.5 * mass * x_hi * x_hi * 1.1, ke_val * 1.3, 5.0), 2)
            graph_spec = SolutionGraphSpec(
                expression=f"0.5*{mass}*x**2",
                latex_label=rf"KE(v) = \frac{{1}}{{2}}({mass:g})v^2",
                variable="x",
                x_range=(0.0, x_hi),
                y_range=(0.0, y_hi),
                key_points=[
                    {"x": round(vel, 3), "y": round(ke_val, 3), "label": f"v={vel:g}: {ke_val:g} J", "kind": "root"},
                ],
            )
        # Ohm's Law graph: V(I) = R * I
        elif res_ohm is not None and res_ohm > 0:
            i_ref = curr_i if (curr_i is not None and curr_i > 0) else 2.0
            v_ref = res_ohm * i_ref
            x_hi = round(max(i_ref * 1.5, 4.0), 2)
            y_hi = round(max(res_ohm * x_hi * 1.1, 5.0), 2)
            graph_spec = SolutionGraphSpec(
                expression=f"{res_ohm}*x",
                latex_label=rf"V(I) = {res_ohm:g}I",
                variable="x",
                x_range=(0.0, x_hi),
                y_range=(0.0, y_hi),
                key_points=[
                    {"x": round(i_ref, 3), "y": round(v_ref, 3), "label": f"I={i_ref:g}A, V={v_ref:g}V", "kind": "root"},
                ],
            )

        return graph_spec, diagram

    @staticmethod
    def _build_coding_visuals(
        result_dict: Dict[str, Any],
        steps: List[VerifiedStep],
        meta: Dict[str, Any],
        final_str: str,
    ) -> Dict[str, Any]:
        """Extracts Python code, Big-O complexity, test results, and execution trace for CS videos."""
        code_str = str(result_dict.get("code") or "").strip()
        complexity = result_dict.get("complexity") or {}
        time_c = str(complexity.get("time") or meta.get("time_complexity") or "O(n)")
        space_c = str(complexity.get("space") or meta.get("space_complexity") or "O(n)")
        ver_det = (result_dict.get("verification") or {}).get("details") or {}
        test_results = ver_det.get("results") or []

        sample_in_str = "Input"
        sample_out_str = final_str[:24]
        trace_frames: List[Dict[str, Any]] = []
        if test_results and isinstance(test_results[0], dict):
            first_tc = test_results[0]
            if first_tc.get("inputs"):
                sample_in_str = str(first_tc["inputs"][0])[:24]
            if first_tc.get("actual") is not None:
                sample_out_str = str(first_tc["actual"])[:24]
            if code_str and first_tc.get("inputs"):
                try:
                    from engine.programming.tracer import trace_programming_execution

                    traced = trace_programming_execution(code_str, first_tc["inputs"], max_steps=6)
                    if isinstance(traced, list):
                        trace_frames = traced[:6]
                except Exception:
                    pass

        passed_cnt = sum(1 for tc in test_results if isinstance(tc, dict) and tc.get("passed"))
        total_cnt = len(test_results)

        # Ensure code snippet is available on at least one code step
        has_code_step = any(s.code_snippet for s in steps)
        if code_str and not has_code_step:
            next_idx = len(steps) + 1
            hl_lines = [
                int(fr["line"])
                for fr in trace_frames[:3]
                if isinstance(fr, dict) and isinstance(fr.get("line"), int)
            ]
            steps.append(
                VerifiedStep(
                    step_id=f"step_{next_idx}",
                    step_index=next_idx,
                    title="Verified Python Implementation",
                    description=f"Implement the algorithm cleanly in Python with Time {time_c} and Space {space_c}.",
                    step_type="code",
                    rule_used="Algorithm Implementation",
                    code_snippet=code_str,
                    verified=True,
                    metadata={"highlight_lines": hl_lines, "time_complexity": time_c, "space_complexity": space_c},
                )
            )

        algo_label = str(meta.get("pattern") or meta.get("algorithm") or "Algorithm").replace("_", " ").title()[:24]
        return {
            "diagram_type": "algorithm_flow",
            "nodes": [
                {"id": "input", "label": f"In: {sample_in_str}", "shape": "box"},
                {"id": "algo", "label": algo_label, "shape": "pill"},
                {"id": "output", "label": f"Out: {sample_out_str}", "shape": "box"},
            ],
            "edges": [
                {"source_id": "input", "target_id": "algo", "label": time_c, "directed": True},
                {"source_id": "algo", "target_id": "output", "label": f"{passed_cnt}/{total_cnt} tests" if total_cnt else space_c, "directed": True},
            ],
            "code": code_str,
            "time_complexity": time_c,
            "space_complexity": space_c,
            "passed_tests": passed_cnt,
            "total_tests": total_cnt,
            "trace_frames": trace_frames,
        }

    @staticmethod
    def _build_logic_visuals(
        result_dict: Dict[str, Any],
        steps: List[VerifiedStep],
        final_str: str,
    ) -> Dict[str, Any]:
        """Extracts premise -> inference rule -> conclusion chain for Logic videos."""
        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []

        premise_lbl = "Given Premises"
        rule_lbl = "Deductive Inference"
        if steps:
            first_expr = steps[0].expression.raw if steps[0].expression else steps[0].title
            premise_lbl = str(first_expr).replace("`", "")[:28]
            for st in steps:
                if st.rule_used and st.rule_used not in ("Problem Statement", st.title):
                    rule_lbl = st.rule_used[:26]
                    break
            if rule_lbl == "Deductive Inference" and len(steps) >= 2:
                rule_lbl = steps[1].title[:26]

        concl_lbl = str(final_str).replace("`", "")[:28]
        nodes = [
            {"id": "premise", "label": premise_lbl, "shape": "box"},
            {"id": "rule", "label": rule_lbl, "shape": "pill"},
            {"id": "conclusion", "label": concl_lbl, "shape": "box"},
        ]
        edges = [
            {"source_id": "premise", "target_id": "rule", "label": "Apply", "directed": True},
            {"source_id": "rule", "target_id": "conclusion", "label": "Yields ∴", "directed": True},
        ]

        # Also annotate individual text/logic steps with focused micro-diagrams
        prev_label = premise_lbl
        for idx, st in enumerate(steps):
            if st.step_type not in ("equation", "code", "matrix"):
                st_target = (st.expression.raw if st.expression else st.title)[:28]
                st.metadata.setdefault(
                    "diagram_nodes",
                    [
                        {"id": f"n_{idx}_a", "label": prev_label[:26], "shape": "box"},
                        {"id": f"n_{idx}_b", "label": st_target[:26], "shape": "pill"},
                    ],
                )
                st.metadata.setdefault(
                    "diagram_edges",
                    [{"source_id": f"n_{idx}_a", "target_id": f"n_{idx}_b", "label": (st.rule_used or "Deduce")[:18], "directed": True}],
                )
                prev_label = st_target

        return {
            "diagram_type": "logic_deduction",
            "nodes": nodes,
            "edges": edges,
        }

    def adapt_domain_result(self, result_dict: Dict[str, Any]) -> NormalizedSolution:
        """Normalizes a `DomainResult.to_dict()` from `engine.core.orchestrator`."""
        raw_domain = str(result_dict.get("domain", "general_math")).lower()
        domain_map = {
            "programming": SolutionDomain.COMPUTER_SCIENCE,
            "physics": SolutionDomain.PHYSICS,
            "logic": SolutionDomain.LOGIC,
            "math": SolutionDomain.GENERAL_MATH,
        }
        domain = domain_map.get(raw_domain, SolutionDomain.GENERAL_MATH)
        meta = dict(result_dict.get("metadata") or {})
        topic = str(meta.get("math_topic") or meta.get("pattern") or meta.get("category") or domain.value).lower()
        if topic in ("algebra", "quadratic", "quadratic_factoring", "linear_system"):
            domain = SolutionDomain.ALGEBRA
        elif "calculus" in topic or "derivative" in topic or "integral" in topic:
            domain = SolutionDomain.CALCULUS

        problem_text = str(result_dict.get("problem_text") or "Problem").strip()
        final_ans = result_dict.get("final_answer")
        final_str = str(final_ans) if final_ans is not None else "Solved"

        raw_steps = result_dict.get("steps") or []
        steps: List[VerifiedStep] = []
        prev_latex: Optional[str] = None
        for idx, st in enumerate(raw_steps, start=1):
            title = str(st.get("title") or f"Step {idx}").strip()
            expl = str(st.get("explanation") or title).strip()
            mc = str(st.get("math_or_code") or "").strip()
            kind = str(st.get("kind") or "text").strip()

            step_type = "code" if kind == "code" else ("equation" if kind == "latex" else kind)
            expr = MathExpression(raw=mc, latex=mc) if (mc and kind == "latex") else None
            transform = None
            if expr and prev_latex and expr.latex != prev_latex:
                transform = StepTransformation(
                    from_latex=prev_latex,
                    to_latex=expr.latex,
                    rule_name=title,
                    justification=expl,
                )
            step_meta: Dict[str, Any] = {"domain": domain.value}
            if st.get("data") is not None:
                step_meta["raw_data"] = st.get("data")
            if kind == "table" and mc:
                step_meta["table_text"] = mc

            steps.append(
                VerifiedStep(
                    step_id=f"step_{idx}",
                    step_index=idx,
                    title=title,
                    description=expl,
                    expression=expr,
                    transformation=transform,
                    step_type=step_type,
                    rule_used=_detect_rule_name(f"{title} {expl}") or title,
                    code_snippet=mc if kind == "code" else None,
                    verified=True,
                    metadata=step_meta,
                )
            )
            if expr:
                prev_latex = expr.latex

        if not steps:
            steps.append(
                VerifiedStep(
                    step_id="step_1",
                    step_index=1,
                    title="Solution",
                    description=f"Final verified result: {final_str}",
                    expression=MathExpression(raw=final_str, latex=final_str),
                    step_type="result",
                    verified=True,
                )
            )

        # Domain-specific visual enrichment (Graphs, Code Traces, Deduction Chains, Diagrams)
        graph_spec: Optional[SolutionGraphSpec] = None
        if domain == SolutionDomain.PHYSICS:
            graph_spec, phys_diag = self._build_physics_visuals(result_dict, meta, final_str)
            meta["visual_diagram"] = phys_diag
            if topic == "physics":
                low_p = problem_text.lower()
                if any(k in low_p for k in ("force", "newton", "kinetic", "potential", "energy", "momentum", "work", "mass")):
                    topic = "dynamics"
                elif any(k in low_p for k in ("volt", "current", "ohm", "resist", "circuit", "wave", "hz", "wavelength")):
                    topic = "electricity"
                else:
                    topic = "kinematics"
        elif domain == SolutionDomain.COMPUTER_SCIENCE:
            cs_visual = self._build_coding_visuals(result_dict, steps, meta, final_str)
            meta["visual_diagram"] = cs_visual
            meta["complexity"] = {
                "time": cs_visual["time_complexity"],
                "space": cs_visual["space_complexity"],
            }
            if topic == "computer_science":
                low_p = problem_text.lower()
                if any(k in low_p for k in ("binary search", "sort", "palindrome", "sliding window", "two pointer", "subarray")):
                    topic = "binary_search"
                elif any(k in low_p for k in ("dynamic programming", "dp", "fibonacci", "climbing stairs", "recursion")):
                    topic = "dynamic_programming"
                else:
                    topic = "algorithms"
        elif domain == SolutionDomain.LOGIC:
            logic_visual = self._build_logic_visuals(result_dict, steps, final_str)
            meta["visual_diagram"] = logic_visual
            if topic == "logic":
                low_p = problem_text.lower()
                if any(k in low_p for k in ("mislabeled", "knight", "knave", "puzzle", "box")):
                    topic = "puzzle"
                else:
                    topic = "propositional"

        ver = result_dict.get("verification") or {}
        return NormalizedSolution(
            solution_id=_make_solution_id(problem_text, domain.value),
            problem_input=problem_text,
            problem_latex=steps[0].expression.latex if steps[0].expression else problem_text,
            domain=domain,
            topic=topic,
            method_used=str(ver.get("method") or "Axiom Multi-Domain Orchestrator"),
            final_answer=final_str,
            final_answer_latex=final_str,
            steps=steps,
            verification=SolutionVerification(
                is_verified=bool(ver.get("verified", result_dict.get("success", True))),
                method=str(ver.get("method") or "Axiom Orchestrator"),
                summary=str(ver.get("summary") or f"Verified: {final_str}"),
            ),
            graph_spec=graph_spec,
            source_engine="engine.core.orchestrator",
            metadata=meta,
        )

    def adapt_equation_solution_payload(self, payload: Dict[str, Any]) -> NormalizedSolution:
        """
        Normalizes an existing `/api/solve` (`EquationSolution`) JSON payload
        passed from the frontend when the student clicks 'Explain with Video'.
        """
        equation = str(payload.get("equation") or "").strip()
        eq_type = str(payload.get("equationType") or "Algebra").strip()
        final_ans = str(payload.get("finalAnswer") or "").strip()
        scenes = payload.get("scenes") or []

        domain_lookup = {
            "algebra": SolutionDomain.ALGEBRA,
            "calculus": SolutionDomain.CALCULUS,
            "geometry": SolutionDomain.GEOMETRY,
            "trigonometry": SolutionDomain.TRIGONOMETRY,
            "linear algebra": SolutionDomain.LINEAR_ALGEBRA,
            "statistics": SolutionDomain.STATISTICS,
            "vectors": SolutionDomain.VECTORS,
            "complex numbers": SolutionDomain.COMPLEX,
        }
        domain = domain_lookup.get(eq_type.lower(), SolutionDomain.GENERAL_MATH)

        # If this is a factorable quadratic, enrich cleanly through verified algebra.factor_poly
        if domain == SolutionDomain.ALGEBRA and equation and "=" in equation:
            try:
                if not algebra.is_many_vars_system(equation):
                    poly, var, lhs_str, rhs_str = algebra.parse_equation_to_poly(equation)
                    if poly.degree == 2:
                        factored = self._build_factorable_quadratic_solution(equation, poly, var, lhs_str, rhs_str)
                        if factored is not None:
                            return factored
            except Exception:
                pass

        steps: List[VerifiedStep] = []
        prev_latex: Optional[str] = None
        graph_spec: Optional[SolutionGraphSpec] = None

        for idx, sc in enumerate(scenes, start=1):
            expl = str(sc.get("explanation") or f"Step {idx}").strip()
            ltx = str(sc.get("primaryMath") or "").strip()
            title = str(sc.get("title") or f"Step {idx}").strip()
            rule = _detect_rule_name(expl)

            expr = MathExpression(raw=ltx or expl, latex=ltx or expl) if ltx else None
            transform = None
            if ltx and prev_latex and ltx != prev_latex:
                transform = StepTransformation(
                    from_latex=prev_latex,
                    to_latex=ltx,
                    rule_name=rule or "Verified Step",
                    justification=expl,
                )

            gdata = sc.get("graphData")
            if graph_spec is None and isinstance(gdata, dict) and gdata.get("showGraph") and gdata.get("functionExpr"):
                graph_spec = SolutionGraphSpec(
                    expression=str(gdata["functionExpr"]).replace("^", "**"),
                    latex_label=str(gdata.get("functionLabel") or ""),
                    roots=[float(r) for r in (gdata.get("roots") or []) if isinstance(r, (int, float))],
                )

            steps.append(
                VerifiedStep(
                    step_id=f"step_{idx}",
                    step_index=idx,
                    title=rule or title,
                    description=expl,
                    expression=expr,
                    transformation=transform,
                    step_type="equation" if ltx else "text",
                    rule_used=rule,
                    verified=True,
                )
            )
            if ltx:
                prev_latex = ltx

        if not steps:
            return self.solve(equation, domain_hint=domain.value)

        return NormalizedSolution(
            solution_id=_make_solution_id(equation or final_ans, domain.value),
            problem_input=equation or final_ans,
            problem_latex=steps[0].expression.latex if steps[0].expression else equation,
            domain=domain,
            topic=domain.value,
            method_used=f"Axiom {eq_type} Solver",
            final_answer=final_ans or (steps[-1].expression.raw if steps[-1].expression else "Solved"),
            final_answer_latex=final_ans or (steps[-1].expression.latex if steps[-1].expression else "Solved"),
            steps=steps,
            verification=SolutionVerification(
                is_verified=True,
                method="Axiom /api/solve Verified Payload",
                summary=str(payload.get("summary") or "Verified Axiom solution."),
            ),
            graph_spec=graph_spec,
            source_engine="api.solve",
        )
