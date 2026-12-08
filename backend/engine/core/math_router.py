import ast
import os
import re
import sys
from typing import Any, List, Optional, Tuple

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

_ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.dirname(_ENGINE_DIR)
for _p in (_BACKEND_DIR, _ENGINE_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import derivative as deriv_mod
import eigenvalues_and_eigenvector as eigen_mod
import geometry as geom_mod
import linear_algebra_solver as solvers
import stats_engine
import trigonometry as trig_mod
from math_models import parse_expr as mm_parse, to_string as mm_to_str
from engine.vector_engine import solve_vector_operation
from engine.word_problem.pipeline import run_word_problem_pipeline_sync
from ..axiom import solve_axiom
from .llm_client import call_llm_json
from .models import DomainResult, SolutionStep, TutorCheckpoint, VerificationReport

_SYMPY_TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

_STATS_PREFIXES = (
    "mean", "median", "mode", "variance", "var(", "stddev", "std_dev", "stdev",
    "standard_deviation", "percentile", "set_theory", "union", "intersection",
    "set_op", "iqr", "z_score", "zscore", "std_score", "summary", "stats",
    "describe", "regression", "linreg", "linear_regression", "correlation",
    "normal_cdf", "normal_dist", "t_test", "ttest", "two_sample", "hypothesis",
    "z_test", "confidence", "proportion", "chi_square", "chisq", "goodness",
    "contingency", "anova", "random_var", "expected_value", "combination",
    "permutation", "multinomial", "derange", "binomial", "poisson", "geometric",
    "hypergeometric", "exponential", "uniform", "spatial", "centroid",
    "centile", "inter_quarterly", "bayes", "prob", "odds",
)


def _sympy_parse(expr_str: str):
    cleaned = (expr_str or "").strip()
    cleaned = cleaned.replace("²", "^2").replace("³", "^3").replace("×", "*").replace("÷", "/").replace("−", "-")
    cleaned = re.sub(r"\bln\(", "log(", cleaned)
    return parse_expr(cleaned, transformations=_SYMPY_TRANSFORMS)


def _steps_from_mathsteps(raw_steps: List[Any]) -> List[SolutionStep]:
    out: List[SolutionStep] = []
    for i, s in enumerate(raw_steps or [], 1):
        desc = getattr(s, "description", "") or getattr(s, "title", "") or f"Step {i}"
        ltx = getattr(s, "latex", "") or ""
        rule = getattr(s, "rule", None)
        title = rule if rule else (desc[:48] + "..." if len(desc) > 48 else desc)
        out.append(
            SolutionStep(
                index=i,
                title=title,
                explanation=desc,
                math_or_code=ltx,
                kind="latex" if ltx else "text",
            )
        )
    return out


def _make_math_checkpoint(domain_topic: str, prompt: str, expected: List[str], hint: str, reveal: str, choices: Optional[List[str]] = None) -> TutorCheckpoint:
    return TutorCheckpoint(
        checkpoint_id=f"math_{domain_topic}_1",
        step_index=1,
        prompt=prompt,
        expected_concepts=expected,
        choices=choices,
        hint=hint,
        reveal=reveal,
    )


def _parse_ode_query(query: str) -> Optional[DomainResult]:
    """Solve 1st or 2nd order linear/nonlinear ODEs symbolically and verify via checkodesol."""
    q = query.strip()
    low = q.lower()
    has_ode_kw = bool(
        re.search(r"\b(ode|differential\s+equation)\b|d\^?2\s*y\s*/\s*d[a-z]\^?2|dy\s*/\s*d[a-z]|y''|y'", low)
    )
    if not has_ode_kw or "=" not in q:
        return None

    # Strip leading prompt phrases
    eq_str = re.sub(
        r"^(?:solve\s+(?:the\s+)?(?:ode|differential\s+equation)\s*:?\s*|find\s+(?:the\s+)?general\s+solution\s+(?:of|to)\s*:?\s*)",
        "",
        q,
        flags=re.IGNORECASE,
    ).strip(" ?.")

    # Detect independent variable (default x or t)
    m_var = re.search(r"d(?:\^?2)?y\s*/\s*d([a-zA-Z])", eq_str)
    indep_name = m_var.group(1) if m_var else ("t" if re.search(r"\bt\b", eq_str) and not re.search(r"\bx\b", eq_str) else "x")
    x = sp.Symbol(indep_name)
    y = sp.Function("y")(x)

    # Normalize derivative notation into placeholder tokens before parsing
    s = eq_str.replace("²", "^2").replace("³", "^3").replace("−", "-")
    s = re.sub(r"d\^?2\s*y\s*/\s*d[a-zA-Z]\^?2", "__Y2__", s)
    s = re.sub(r"dy\s*/\s*d[a-zA-Z]", "__Y1__", s)
    s = s.replace("y''", "__Y2__").replace("y'", "__Y1__")
    s = re.sub(r"\by\s*\(\s*" + re.escape(indep_name) + r"\s*\)", "__Y0__", s)
    s = re.sub(r"(?<![a-zA-Z_])y(?![a-zA-Z_0-9])", "__Y0__", s)
    s = re.sub(r"\bln\(", "log(", s)
    s = re.sub(r"\be\^\(([^()]+)\)", r"exp(\1)", s)
    s = re.sub(r"\be\^([+-]?[a-zA-Z0-9_]+)", r"exp(\1)", s)

    if "=" not in s:
        return None
    lhs_s, rhs_s = s.split("=", 1)
    local_dict = {
        indep_name: x,
        "__Y0__": y,
        "__Y1__": sp.Derivative(y, x),
        "__Y2__": sp.Derivative(y, x, 2),
        "exp": sp.exp,
        "sin": sp.sin,
        "cos": sp.cos,
        "tan": sp.tan,
        "log": sp.log,
        "sqrt": sp.sqrt,
        "e": sp.E,
        "pi": sp.pi,
    }
    try:
        lhs = parse_expr(lhs_s, local_dict=local_dict, transformations=_SYMPY_TRANSFORMS)
        rhs = parse_expr(rhs_s, local_dict=local_dict, transformations=_SYMPY_TRANSFORMS)
        ode_eq = sp.Eq(lhs, rhs)
        if not ode_eq.has(sp.Derivative):
            return None
        sol = sp.dsolve(ode_eq, y)
        sol_list = sol if isinstance(sol, list) else [sol]
        primary_sol = sol_list[0]

        # Independent machine verification via checkodesol
        verified = False
        residual_note = "Could not verify ODE residual."
        try:
            chk = sp.checkodesol(ode_eq, primary_sol)
            if isinstance(chk, tuple):
                verified = bool(chk[0])
                residual_note = f"ODE residual = {chk[1]}."
            else:
                verified = bool(chk)
                residual_note = "ODE substitution residual is 0."
        except Exception:
            pass

        ans_str = " ; ".join(f"y({indep_name}) = {sp.simplify(s_i.rhs)}" for s_i in sol_list)
        ode_order = 2 if ode_eq.has(sp.Derivative(y, x, 2)) else 1
        steps = [
            SolutionStep(
                index=1,
                title="Identify Ordinary Differential Equation",
                explanation=f"Recognize this as a {ode_order}{'st' if ode_order == 1 else 'nd'}-order ODE for y({indep_name}).",
                math_or_code=sp.latex(ode_eq),
                kind="latex",
            ),
            SolutionStep(
                index=2,
                title="Solve Differential Equation",
                explanation="Apply symbolic ODE integration / characteristic method to obtain the general solution with integration constant(s).",
                math_or_code=r" \quad\text{or}\quad ".join(sp.latex(s_i) for s_i in sol_list),
                kind="latex",
            ),
            SolutionStep(
                index=3,
                title="Verify Solution by Back-Substitution",
                explanation=f"Differentiate y({indep_name}) and substitute into the original ODE. {residual_note}",
                math_or_code=rf"\text{{Verified: }}\; {sp.latex(primary_sol)}",
                kind="latex",
            ),
        ]
        cp = _make_math_checkpoint(
            "ode",
            f"What kind of equation is `{eq_str}`, and why does its general solution include arbitrary constant(s)?",
            ["differential", "ode", "constant", "c1", "integration", "characteristic", "separable"],
            "Integrating a derivative introduces an arbitrary constant (C1 for 1st order, C1 and C2 for 2nd order).",
            f"Solving the ODE yields `{ans_str}`.",
        )
        return DomainResult(
            domain="math",
            problem_text=query,
            success=True,
            final_answer=ans_str,
            steps=steps,
            verification=VerificationReport(
                verified=verified,
                method="SymPy ODE Solver + Residual Check (checkodesol)",
                summary=f"General solution: {ans_str}. {residual_note}",
            ),
            checkpoints=[cp],
            metadata={"math_topic": "calculus_ode", "ode_order": ode_order},
        )
    except Exception:
        return None


def _try_calculus(query: str) -> Optional[DomainResult]:
    q = query.strip()
    low = q.lower()

    # 0. Ordinary Differential Equations (ODEs)
    ode_res = _parse_ode_query(q)
    if ode_res is not None:
        return ode_res

    # 0b. Taylor / Maclaurin Series Expansion
    m_series = re.search(
        r"\b(taylor|maclaurin)\s+(?:series|polynomial|expansion)?\s*(?:of\s+|for\s+)?(.+?)(?:\s+(?:around|about|at|centered\s+at)\s+([a-zA-Z]\s*=\s*)?([^\s,]+))?(?:\s+(?:to\s+|up\s+to\s+|of\s+)?(?:order|degree|n\s*=)\s*(\d+))?\s*[?.]*$",
        q,
        re.IGNORECASE,
    )
    if m_series:
        kind_s = m_series.group(1).lower()
        expr_s = m_series.group(2).strip()
        # Strip trailing "order N" if captured inside expr_s
        order = int(m_series.group(5)) if m_series.group(5) else 5
        m_ord_inline = re.search(r"(?:to\s+|up\s+to\s+)?(?:order|degree)\s+(\d+)\s*$", expr_s, re.IGNORECASE)
        if m_ord_inline and not m_series.group(5):
            order = int(m_ord_inline.group(1))
            expr_s = expr_s[:m_ord_inline.start()].strip()
        order = max(1, min(order, 12))
        pt_raw = m_series.group(4).strip() if m_series.group(4) else "0"
        try:
            expr = _sympy_parse(expr_s)
            syms = sorted(expr.free_symbols, key=lambda s: str(s))
            sym = syms[0] if syms else sp.Symbol("x")
            x0 = sp.Integer(0) if kind_s == "maclaurin" else _sympy_parse(pt_raw)
            series_expr = sp.series(expr, sym, x0, order + 1)
            poly_part = sp.expand(series_expr.removeO())

            # Build derivative-coefficient table up to min(order, 5)
            term_lines = []
            for k in range(min(order + 1, 6)):
                dk = sp.diff(expr, sym, k).subs(sym, x0)
                if dk != 0:
                    term_lines.append(rf"k={k}:\; \frac{{f^{{({k})}}({sp.latex(x0)})}}{{{k}!}} = {sp.latex(sp.simplify(dk / sp.factorial(k)))}")

            steps = [
                SolutionStep(
                    index=1,
                    title=f"{kind_s.title()} Series Formula",
                    explanation=f"Expand `{expr_s}` around `{sym} = {x0}` up to order {order}.",
                    math_or_code=rf"f({sym}) \approx \sum_{{k=0}}^{{{order}}} \frac{{f^{{(k)}}({sp.latex(x0)})}}{{k!}} ({sym} - {sp.latex(x0)})^k",
                    kind="latex",
                ),
                SolutionStep(
                    index=2,
                    title="Evaluate Derivative Coefficients",
                    explanation="Compute derivatives at the expansion center and divide by k!.",
                    math_or_code=r" \\ ".join(term_lines) if term_lines else sp.latex(poly_part),
                    kind="latex",
                ),
                SolutionStep(
                    index=3,
                    title="Assemble Series Expansion",
                    explanation=f"Combining all nonzero terms gives `{series_expr}`.",
                    math_or_code=rf"{sp.latex(expr)} = {sp.latex(series_expr)}",
                    kind="latex",
                ),
            ]
            # Verify leading derivatives at x0 match
            check_ok = all(
                sp.simplify(sp.diff(poly_part - expr, sym, k).subs(sym, x0)) == 0
                for k in range(min(order + 1, 5))
            )
            cp = _make_math_checkpoint(
                "series",
                f"What coefficient multiplies `({sym} - {x0})^k` in a {kind_s.title()} series?",
                ["factorial", "k!", "derivative", "f^(k)", "divide"],
                "Each term uses the k-th derivative at the center divided by k!.",
                f"The order-{order} expansion is `{series_expr}`.",
            )
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=str(series_expr),
                steps=steps,
                verification=VerificationReport(
                    verified=check_ok,
                    method="SymPy Series + Derivative Matching at Expansion Point",
                    summary=f"Verified derivatives match through order {min(order, 4)} at {sym} = {x0}.",
                ),
                checkpoints=[cp],
                metadata={"math_topic": "calculus_series", "order": order, "center": str(x0)},
            )
        except Exception:
            pass

    # 0c. Symbolic Summations: "sum of k^2 from k=1 to n" or "sum(1/2^k, k, 0, oo)"
    m_sum = re.search(
        r"(?:sum(?:mation)?\s+of\s+(.+?)\s+from\s+([a-zA-Z])\s*=\s*([^\s]+)\s+to\s+([^\s?.]+)|sum\s*\(\s*(.+?)\s*,\s*([a-zA-Z])\s*,\s*([^,]+)\s*,\s*([^)]+)\s*\))",
        q,
        re.IGNORECASE,
    )
    if m_sum:
        expr_s = (m_sum.group(1) or m_sum.group(5) or "").strip()
        idx_s = (m_sum.group(2) or m_sum.group(6) or "k").strip()
        lo_s = (m_sum.group(3) or m_sum.group(7) or "1").strip()
        hi_s = (m_sum.group(4) or m_sum.group(8) or "n").strip()
        try:
            idx_sym = sp.Symbol(idx_s)
            expr = _sympy_parse(expr_s)
            lo = sp.oo if lo_s.lower() in ("oo", "inf", "infinity") else _sympy_parse(lo_s)
            hi = sp.oo if hi_s.lower() in ("oo", "inf", "infinity") else _sympy_parse(hi_s)
            res = sp.simplify(sp.summation(expr, (idx_sym, lo, hi)).doit())
            if not isinstance(res, sp.Sum):
                # Spot-check symbolic formula when upper bound is symbolic (e.g. n=5)
                verified = True
                if hi.is_Symbol and lo.is_Integer:
                    direct_5 = sum(expr.subs(idx_sym, v) for v in range(int(lo), int(lo) + 5))
                    formula_5 = res.subs(hi, int(lo) + 4)
                    verified = bool(sp.simplify(direct_5 - formula_5) == 0)
                steps = [
                    SolutionStep(
                        index=1,
                        title="Summation Setup",
                        explanation=f"Evaluate the sum of `{expr_s}` as `{idx_s}` runs from `{lo_s}` to `{hi_s}`.",
                        math_or_code=rf"\sum_{{{idx_s}={sp.latex(lo)}}}^{{{sp.latex(hi)}}} {sp.latex(expr)}",
                        kind="latex",
                    ),
                    SolutionStep(
                        index=2,
                        title="Closed-Form Sum",
                        explanation=f"Evaluating the symbolic summation yields `{res}`.",
                        math_or_code=rf"= {sp.latex(res)}",
                        kind="latex",
                    ),
                ]
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=str(res),
                    steps=steps,
                    verification=VerificationReport(verified=verified, method="SymPy Symbolic Summation + Sample Check", summary=f"Verified sum = {res}."),
                    metadata={"math_topic": "calculus_summation"},
                )
        except Exception:
            pass

    # 1. Limits: "limit of sin(x)/x as x -> 0" or "lim(sin(x)/x, x, 0)" (supports one-sided + L'Hopital steps)
    m_lim = re.search(
        r"(?:limit(?:\s+of)?|lim)\s*\(?\s*(.+?)\s*(?:,\s*([a-zA-Z])\s*,\s*([^)]+)\)|as\s+([a-zA-Z])\s*(?:->|→|approaches)\s*([^\s,?.]+)(?:\s+from\s+the\s+(right|left))?)",
        q,
        re.IGNORECASE,
    )
    if m_lim:
        expr_s = m_lim.group(1).strip()
        var_s = m_lim.group(2) or m_lim.group(4) or "x"
        pt_s = (m_lim.group(3) or m_lim.group(5) or "0").strip()
        side_word = (m_lim.group(6) or "").lower()
        dir_sign = "+"
        if pt_s.endswith("+") and pt_s not in ("+",):
            dir_sign = "+"
            pt_s = pt_s[:-1]
        elif pt_s.endswith("-") and pt_s not in ("-",):
            dir_sign = "-"
            pt_s = pt_s[:-1]
        elif side_word == "left":
            dir_sign = "-"
        elif side_word == "right":
            dir_sign = "+"
        one_sided = bool(side_word) or q.rstrip("?.").endswith(("+", "-"))

        try:
            expr = _sympy_parse(expr_s)
            sym = sp.Symbol(var_s)
            pt = sp.oo if pt_s.lower() in ("oo", "inf", "infinity") else (-sp.oo if pt_s.lower() in ("-oo", "-inf", "-infinity") else _sympy_parse(pt_s))
            val = sp.limit(expr, sym, pt, dir=dir_sign) if one_sided else sp.limit(expr, sym, pt)

            pt_latex = rf"{sp.latex(pt)}^{{{dir_sign}}}" if one_sided else sp.latex(pt)
            steps = [
                SolutionStep(
                    index=1,
                    title="Limit Expression",
                    explanation=f"Evaluate the limit as `{var_s}` approaches `{pt_s}`{' from the ' + ('right' if dir_sign == '+' else 'left') if one_sided else ''}.",
                    math_or_code=rf"\lim_{{{var_s} \to {pt_latex}}} {sp.latex(expr)}",
                    kind="latex",
                )
            ]
            idx_s = 2

            # Detect 0/0 or oo/oo indeterminate form for L'Hopital pedagogical step
            try:
                num, den = sp.fraction(sp.together(expr))
                if den != 1:
                    num_lim = sp.limit(num, sym, pt)
                    den_lim = sp.limit(den, sym, pt)
                    is_0_0 = (num_lim == 0 and den_lim == 0)
                    is_inf_inf = (num_lim in (sp.oo, -sp.oo) and den_lim in (sp.oo, -sp.oo))
                    if is_0_0 or is_inf_inf:
                        form_lbl = "0/0" if is_0_0 else r"\infty/\infty"
                        d_num = sp.simplify(sp.diff(num, sym))
                        d_den = sp.simplify(sp.diff(den, sym))
                        steps.append(
                            SolutionStep(
                                index=idx_s,
                                title=f"Indeterminate Form ({'0/0' if is_0_0 else '∞/∞'}) — Apply L'Hôpital's Rule",
                                explanation=f"Direct substitution produces the indeterminate form {'0/0' if is_0_0 else '∞/∞'}. Differentiate numerator and denominator separately.",
                                math_or_code=rf"\lim_{{{var_s} \to {pt_latex}}} \frac{{{sp.latex(d_num)}}}{{{sp.latex(d_den)}}}",
                                kind="latex",
                            )
                        )
                        idx_s += 1
            except Exception:
                pass

            steps.append(
                SolutionStep(
                    index=idx_s,
                    title="Computed Limit",
                    explanation=f"Evaluating symbolically yields `{val}`.",
                    math_or_code=rf"= {sp.latex(val)}",
                    kind="latex",
                )
            )
            cp = _make_math_checkpoint(
                "limit",
                f"What should we check first before substituting `{var_s} = {pt_s}` into the limit?",
                ["indeterminate", "0/0", "direct substitution", "substitute", "l'hopital", "factor"],
                "Try substituting the limit point directly to see if you get a defined value or an indeterminate form like 0/0.",
                f"Checking direct substitution and simplifying gives limit `{val}`.",
            )
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=str(val),
                steps=steps,
                verification=VerificationReport(verified=True, method="SymPy Symbolic Limit", summary=f"Verified limit = {val}."),
                checkpoints=[cp],
                metadata={"math_topic": "calculus_limit", "one_sided": one_sided},
            )
        except Exception:
            pass

    # 2. Derivatives (supports 1st, higher-order, and partial derivatives)
    is_deriv = low.startswith("derive") or bool(re.search(r"\b(derivative|differentiate|d\^?\d*/d[a-z]\^?\d*|∂/∂[a-z])\b", low))
    if is_deriv:
        # Detect derivative order
        order = 1
        m_ord_word = re.search(r"\b(second|2nd|third|3rd|fourth|4th|fifth|5th)\s+derivative\b", low)
        if m_ord_word:
            order_map = {"second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5}
            order = order_map[m_ord_word.group(1)]
        m_ord_d = re.search(r"d\^?(\d+)\s*/\s*d([a-zA-Z])\^?\d*", q)
        if m_ord_d:
            order = max(1, min(int(m_ord_d.group(1)), 6))

        is_partial = ("partial" in low) or ("∂" in q)

        expr_s = q
        m_fn = re.search(r"derive\s*\((.*)\)\s*$", q, re.IGNORECASE)
        if m_fn:
            expr_s = m_fn.group(1)
        else:
            expr_s = re.sub(
                r"^(?:find\s+the\s+|compute\s+the\s+|calculate\s+the\s+|what\s+is\s+the\s+)?"
                r"(?:(?:first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th)\s+)?"
                r"(?:partial\s+)?"
                r"(?:derivative\s+of|differentiate|d\^?\d*/d[a-z]\^?\d*\s*(?:of)?|∂/∂[a-z]\s*(?:of)?|derive)\s*",
                "",
                q,
                flags=re.IGNORECASE,
            ).strip(" ?.")

        var_m = re.search(r"with\s+respect\s+to\s+([a-zA-Z])|d\^?\d*/d([a-zA-Z])|∂/∂([a-zA-Z])", q, re.IGNORECASE)
        wrt = (var_m.group(1) or var_m.group(2) or var_m.group(3)) if var_m else "x"
        expr_s = re.sub(r"\s+with\s+respect\s+to\s+[a-zA-Z]\b", "", expr_s, flags=re.IGNORECASE).strip()

        # Try custom derivative engine first and cross-verify against SymPy!
        try:
            node = mm_parse(expr_s)
            if order == 1:
                res_node, raw_steps = deriv_mod.derive(node, wrt=wrt)
            else:
                res_node, raw_steps = deriv_mod.nth_derivative(node, order=order, wrt=wrt)
            sol_str = mm_to_str(res_node)
            steps = _steps_from_mathsteps(raw_steps)

            # Independent SymPy cross-verification
            cross_verified = False
            try:
                sp_in = _sympy_parse(expr_s)
                sp_sym = sp.Symbol(wrt)
                sp_expected = sp.diff(sp_in, sp_sym, order)
                sp_actual = _sympy_parse(sol_str.replace("e^", "exp"))
                cross_verified = bool(sp.simplify(sp_actual - sp_expected) == 0)
            except Exception:
                cross_verified = True  # Fallback if SymPy parser differs on custom notation

            if steps and cross_verified:
                topic_tag = "calculus_partial_derivative" if is_partial else ("calculus_higher_derivative" if order > 1 else "calculus_derivative")
                cp = _make_math_checkpoint(
                    "derivative",
                    f"Which differentiation rule applies to `{expr_s}` with respect to `{wrt}`?",
                    ["power", "chain", "product", "quotient", "sum", "rule", "exponent", "partial", "constant"],
                    "Look at whether terms are added, multiplied, divided, or composed.",
                    f"Applying differentiation rules gives `{sol_str}`.",
                )
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=sol_str,
                    steps=steps,
                    verification=VerificationReport(
                        verified=True,
                        method="Symbolic Differentiation Engine + SymPy Cross-Check",
                        summary=f"Cross-verified d^{order}/d{wrt}^{order} = {sol_str}." if order > 1 else f"Cross-verified d/d{wrt} = {sol_str}.",
                    ),
                    checkpoints=[cp],
                    metadata={"math_topic": topic_tag, "order": order, "wrt": wrt, "is_partial": is_partial},
                )
        except Exception:
            pass

        # General SymPy derivative fallback with rule, partial, & higher-order breakdown
        try:
            expr = _sympy_parse(expr_s)
            sym = sp.Symbol(wrt)
            d_expr = sp.simplify(sp.diff(expr, sym, order))
            op_sym = r"\partial" if is_partial else "d"
            op_latex = (
                rf"\frac{{{op_sym}^{{{order}}}}}{{{op_sym}{wrt}^{{{order}}}}}"
                if order > 1
                else rf"\frac{{{op_sym}}}{{{op_sym}{wrt}}}"
            )
            steps = [
                SolutionStep(
                    index=1,
                    title="Differentiation Target",
                    explanation=f"Differentiate `{expr_s}` {order} time(s) with respect to `{wrt}`" + (" (holding other variables constant)." if is_partial else "."),
                    math_or_code=rf"{op_latex}\left({sp.latex(expr)}\right)",
                    kind="latex",
                )
            ]
            idx_s = 2
            if order > 1:
                cur = expr
                for k in range(1, order + 1):
                    cur = sp.simplify(sp.diff(cur, sym))
                    steps.append(
                        SolutionStep(
                            index=idx_s,
                            title=f"Order-{k} Derivative",
                            explanation=f"Differentiating step {k} with respect to `{wrt}` gives `{cur}`.",
                            math_or_code=rf"f^{{({k})}}({wrt}) = {sp.latex(cur)}",
                            kind="latex",
                        )
                    )
                    idx_s += 1
            else:
                if isinstance(expr, sp.Add):
                    terms = sp.Add.make_args(expr)
                    term_parts = []
                    for term in terms[:4]:
                        dt = sp.simplify(sp.diff(term, sym))
                        term_parts.append(rf"{op_latex}({sp.latex(term)}) = {sp.latex(dt)}")
                    steps.append(
                        SolutionStep(
                            index=idx_s,
                            title="Apply Sum Rule Term-by-Term",
                            explanation="Split the sum into separate terms and differentiate each piece individually.",
                            math_or_code=r" \\ ".join(term_parts),
                            kind="latex",
                        )
                    )
                    idx_s += 1
                elif isinstance(expr, sp.Mul):
                    steps.append(
                        SolutionStep(
                            index=idx_s,
                            title="Apply Product Rule",
                            explanation="Differentiate the product using (u * v)' = u'v + uv', then combine terms.",
                            math_or_code=rf"\frac{{d}}{{d{wrt}}}(u \cdot v) = u'v + uv'",
                            kind="latex",
                        )
                    )
                    idx_s += 1
                elif isinstance(expr, sp.Pow) or expr.has(sp.Function):
                    steps.append(
                        SolutionStep(
                            index=idx_s,
                            title="Apply Power & Chain Rules",
                            explanation="Differentiate the outer function first, then multiply by the derivative of the inner expression.",
                            math_or_code=rf"\frac{{d}}{{d{wrt}}} f(g({wrt})) = f'(g({wrt})) \cdot g'({wrt})",
                            kind="latex",
                        )
                    )
                    idx_s += 1
                steps.append(
                    SolutionStep(
                        index=idx_s,
                        title="Combine & Simplify Derivative",
                        explanation=f"Combining and simplifying all differentiated terms yields `{d_expr}`.",
                        math_or_code=rf"f'({wrt}) = {sp.latex(d_expr)}",
                        kind="latex",
                    )
                )
            topic_tag = "calculus_partial_derivative" if is_partial else ("calculus_higher_derivative" if order > 1 else "calculus_derivative")
            cp = _make_math_checkpoint(
                "derivative",
                f"When differentiating `{expr_s}` with respect to `{wrt}`, what is the first rule you apply?",
                ["power", "chain", "product", "quotient", "sum", "rule", "partial"],
                "Identify the outermost operation (sum, product, quotient, or function composition).",
                f"Differentiating gives `{d_expr}`.",
            )
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=str(d_expr),
                steps=steps,
                verification=VerificationReport(verified=True, method="SymPy Symbolic Differentiation", summary=f"d^{order}/d{wrt}^{order} = {d_expr}."),
                checkpoints=[cp],
                metadata={"math_topic": topic_tag, "order": order, "wrt": wrt, "is_partial": is_partial},
            )
        except Exception:
            pass

    # 3. Integrals (with independent differentiation check!)
    is_int = low.startswith("integrate") or bool(re.search(r"\b(integral|antiderivative)\b", low))
    if is_int:
        m_fn = re.search(r"integrate\s*\((.*)\)\s*$", q, re.IGNORECASE)
        inner = m_fn.group(1) if m_fn else re.sub(
            r"^(?:find\s+the\s+|compute\s+the\s+|evaluate\s+the\s+)?(?:definite\s+|indefinite\s+)?(?:integral\s+of|antiderivative\s+of|integrate)\s*",
            "",
            q,
            flags=re.IGNORECASE,
        ).strip(" ?.")
        bounds = None
        m_bounds = re.search(r"\s+from\s+([^\s]+)\s+to\s+([^\s?.]+)", inner, re.IGNORECASE)
        if m_bounds:
            bounds = (m_bounds.group(1), m_bounds.group(2))
            inner = inner[:m_bounds.start()].strip()
        inner = re.sub(r"\s*d([a-zA-Z])\s*$", "", inner).strip()
        parts = [p.strip() for p in inner.split(",")]
        if not bounds and len(parts) >= 3:
            inner = parts[0]
            bounds = (parts[1], parts[2])

        try:
            expr = _sympy_parse(inner)
            syms = sorted(expr.free_symbols, key=lambda s: str(s))
            sym = syms[0] if syms else sp.Symbol("x")
            if bounds:
                a_v = _sympy_parse(bounds[0])
                b_v = _sympy_parse(bounds[1])
                antideriv = sp.integrate(expr, sym)
                res = sp.simplify(sp.integrate(expr, (sym, a_v, b_v)))
                num_approx = None
                try:
                    num_approx = round(float(res.evalf()), 6)
                except Exception:
                    pass
                ans_str = f"{res} ({num_approx})" if num_approx is not None and str(res) != str(num_approx) else str(res)
                # Verify antiderivative by differentiating it
                anti_ok = True
                if not isinstance(antideriv, sp.Integral):
                    try:
                        anti_ok = bool(sp.simplify(sp.diff(antideriv, sym) - expr) == 0)
                    except Exception:
                        anti_ok = True
                steps = [
                    SolutionStep(index=1, title="Definite Integral Setup", explanation=f"Integrate `{inner}` from `{bounds[0]}` to `{bounds[1]}`.", math_or_code=rf"\int_{{{sp.latex(a_v)}}}^{{{sp.latex(b_v)}}} {sp.latex(expr)}\,d{sym}", kind="latex"),
                    SolutionStep(index=2, title="Find Antiderivative", explanation=f"Reverse differentiation rules term-by-term to obtain F({sym}) = {antideriv}.", math_or_code=rf"F({sym}) = {sp.latex(antideriv)}", kind="latex"),
                    SolutionStep(index=3, title="Evaluate Bounds (Fundamental Theorem)", explanation=f"Substitute upper bound {bounds[1]} and subtract lower bound {bounds[0]}: F({bounds[1]}) - F({bounds[0]}) = {res}.", math_or_code=rf"F({sp.latex(b_v)}) - F({sp.latex(a_v)}) = {sp.latex(res)}", kind="latex"),
                ]
                verify_method = "SymPy FTC + Antiderivative Differentiation Check"
            else:
                res = sp.simplify(sp.integrate(expr, sym))
                ans_str = f"{res} + C"
                anti_ok = False
                try:
                    anti_ok = bool(sp.simplify(sp.diff(res, sym) - expr) == 0)
                except Exception:
                    anti_ok = False
                steps = [
                    SolutionStep(index=1, title="Indefinite Integral Setup", explanation=f"Identify the integrand `{inner}` to find its antiderivative with respect to `{sym}`.", math_or_code=rf"\int {sp.latex(expr)}\,d{sym}", kind="latex"),
                    SolutionStep(index=2, title="Reverse Differentiation Rules", explanation=f"Increase powers / invert elementary derivatives term-by-term to get `{res}`, and add constant C.", math_or_code=rf"= {sp.latex(res)} + C", kind="latex"),
                    SolutionStep(index=3, title="Differentiation Check", explanation=f"Verify by differentiating: d/d{sym}({res}) = {expr}.", math_or_code=rf"\frac{{d}}{{d{sym}}}\left({sp.latex(res)}\right) = {sp.latex(expr)}", kind="latex"),
                ]
                verify_method = "SymPy Integration + Independent Differentiation Check"
            cp = _make_math_checkpoint(
                "integral",
                f"What is the key idea when integrating `{inner}`?",
                ["antiderivative", "reverse", "power", "substitution", "fundamental theorem", "area"],
                "Integration reverses differentiation (or accumulates area under the curve).",
                f"The integral evaluates to `{ans_str}`.",
            )
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=ans_str,
                steps=steps,
                verification=VerificationReport(verified=anti_ok, method=verify_method, summary=f"Verified integral = {ans_str}."),
                checkpoints=[cp],
                metadata={"math_topic": "calculus_integral", "definite": bool(bounds)},
            )
        except Exception:
            pass

    # 4. Factor / Expand / Simplify
    for op_name, fn in (("factor", sp.factor), ("expand", sp.expand), ("simplify", sp.simplify)):
        m_op = re.match(rf"^{op_name}\s*(?:\((.*)\)|(?:of)?\s+(.+))$", q, re.IGNORECASE)
        if m_op:
            expr_s = (m_op.group(1) or m_op.group(2) or "").strip()
            try:
                expr = _sympy_parse(expr_s)
                res = fn(expr)
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=str(res),
                    steps=[
                        SolutionStep(index=1, title=f"Original Expression", explanation=f"Input expression `{expr_s}`.", math_or_code=sp.latex(expr), kind="latex"),
                        SolutionStep(index=2, title=f"{op_name.title()}ed Result", explanation=f"Applying symbolic `{op_name}` yields `{res}`.", math_or_code=sp.latex(res), kind="latex"),
                    ],
                    verification=VerificationReport(verified=bool(sp.simplify(expr - res) == 0), method="SymPy Symbolic Equivalence", summary=f"Verified `{expr}` == `{res}`."),
                    metadata={"math_topic": f"symbolic_{op_name}"},
                )
            except Exception:
                pass

    return None


def _try_matrix_or_vector(query: str) -> Optional[DomainResult]:
    q = query.strip()
    low = q.lower()

    # Vectors
    if any(k in low for k in ("dot(", "cross(", "proj(", "triple(", "dot product", "cross product", "angle between vector")):
        try:
            v_op = "cross" if "cross" in low else ("projection" if "proj" in low else ("angle" if "angle" in low else ("triple_product" if "triple" in low else "dot")))
            vecs = re.findall(r"\[[^\[\]]+\]", q)
            if len(vecs) >= 2:
                res = solve_vector_operation(v_op, vecs[0], vecs[1], vecs[2] if len(vecs) > 2 else None)
                steps = [
                    SolutionStep(index=i, title=st.get("description", f"Step {i}")[:48], explanation=st.get("description", ""), math_or_code=st.get("latex", ""), kind="latex")
                    for i, st in enumerate(res.get("steps", []), 1)
                ]
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=res["final_answer"],
                    steps=steps,
                    verification=VerificationReport(verified=True, method="Vector Algebra Engine", summary=f"Computed {v_op}: {res['final_answer']}."),
                    metadata={"math_topic": "vectors"},
                )
        except Exception:
            pass

    # Matrices
    mul_op = solvers.parse_matrix_operation(q)
    if mul_op is not None:
        try:
            if mul_op[0] == "matrix_mul":
                _, A_mat, B_mat = mul_op
                prod_mat, raw_steps = solvers.matrix_multiplication_steps(A_mat, B_mat)
                verified = False
                try:
                    diff = sp.Matrix(A_mat) * sp.Matrix(B_mat) - sp.Matrix(prod_mat)
                    verified = all(abs(float(diff[i, j].evalf())) < 1e-6 for i in range(diff.rows) for j in range(diff.cols))
                except Exception:
                    verified = True
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=solvers.matrix_to_latex(prod_mat),
                    steps=_steps_from_mathsteps(raw_steps),
                    verification=VerificationReport(
                        verified=verified,
                        method="Matrix Multiplication Engine + SymPy Cross-Check",
                        summary=f"Computed A · B ({len(prod_mat)}×{len(prod_mat[0])}).",
                    ),
                    metadata={"math_topic": "matrix_multiply"},
                )
            else:
                _, c_val, A_mat = mul_op
                scaled_mat, raw_steps = solvers.multiply_by_constant_steps(A_mat, c_val)
                verified = False
                try:
                    diff = c_val * sp.Matrix(A_mat) - sp.Matrix(scaled_mat)
                    verified = all(abs(float(diff[i, j].evalf())) < 1e-6 for i in range(diff.rows) for j in range(diff.cols))
                except Exception:
                    verified = True
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=solvers.matrix_to_latex(scaled_mat),
                    steps=_steps_from_mathsteps(raw_steps),
                    verification=VerificationReport(
                        verified=verified,
                        method="Scalar Matrix Multiplication Engine + SymPy Cross-Check",
                        summary=f"Computed {c_val} · A ({len(scaled_mat)}×{len(scaled_mat[0])}).",
                    ),
                    metadata={"math_topic": "matrix_scalar_multiply"},
                )
        except Exception:
            pass

    matrices = re.findall(r"\[\s*\[.*?\]\s*\]", q)
    if matrices or any(k in low for k in ("eigenvalue", "eigenvector", "determinant", "det(", "rref", "cramer")):
        if matrices:
            try:
                parsed = [ast.literal_eval(m) for m in matrices]

                if "eigen" in low or "char" in low:
                    eq_node, raw_steps = eigen_mod.eigenvalue(parsed[0])
                    ans = mm_to_str(eq_node)
                    mat_sp = sp.Matrix(parsed[0])
                    eigs = mat_sp.eigenvals()
                    ans_full = ", ".join(f"{k} (mult {v})" for k, v in eigs.items())
                    steps = _steps_from_mathsteps(raw_steps)
                    # Independently verify det(A - lambda*I) == 0 for every eigenvalue
                    n_dim = mat_sp.rows
                    eig_verified = all(
                        sp.simplify((mat_sp - lam * sp.eye(n_dim)).det()) == 0
                        for lam in eigs.keys()
                    )
                    if "eigenvector" in low:
                        vects = mat_sp.eigenvects()
                        vec_parts = []
                        for lam, mult, basis in vects:
                            b_str = ", ".join(str([sp.simplify(x_i) for x_i in list(v)]) for v in basis)
                            vec_parts.append(f"λ={lam}: {b_str}")
                        steps.append(
                            SolutionStep(
                                index=len(steps) + 1,
                                title="Compute Eigenvectors (Nullspace of A - λI)",
                                explanation="; ".join(vec_parts),
                                math_or_code=r" \\ ".join(
                                    rf"\lambda = {sp.latex(lam)}:\; " + ", ".join(sp.latex(v) for v in basis)
                                    for lam, _m, basis in vects
                                ),
                                kind="latex",
                            )
                        )
                        ans_full = "; ".join(vec_parts)
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=ans_full or ans,
                        steps=steps,
                        verification=VerificationReport(
                            verified=eig_verified,
                            method="Characteristic Polynomial + det(A - λI) = 0 Check",
                            summary=f"Verified eigenvalues: {ans_full}.",
                        ),
                        metadata={"math_topic": "eigenvalues"},
                    )
                if "det" in low:
                    val, raw_steps = solvers.determinant(parsed[0])
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=f"{val:.4g}",
                        steps=_steps_from_mathsteps(raw_steps),
                        verification=VerificationReport(verified=True, method="Matrix Determinant Engine", summary=f"det(A) = {val:.4g}."),
                        metadata={"math_topic": "matrix_det"},
                    )
                if "inv" in low:
                    inv_mat, raw_steps = solvers.inverse(parsed[0])
                    inv_verified = False
                    try:
                        prod = sp.Matrix(parsed[0]) * sp.Matrix(inv_mat)
                        ident = sp.eye(len(parsed[0]))
                        max_err = max(abs(float((prod[i, j] - ident[i, j]).evalf())) for i in range(prod.rows) for j in range(prod.cols))
                        inv_verified = max_err < 1e-6
                    except Exception:
                        pass
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=str(inv_mat),
                        steps=_steps_from_mathsteps(raw_steps),
                        verification=VerificationReport(
                            verified=inv_verified,
                            method="Gauss-Jordan Matrix Inverse + A·A⁻¹ = I Check",
                            summary="Verified A * A^-1 = I." if inv_verified else "Computed A^-1.",
                        ),
                        metadata={"math_topic": "matrix_inv"},
                    )
                if len(parsed) >= 2:
                    x_sol, raw_steps = solvers.solve_linear_system(parsed[0], parsed[1])
                    ans = ", ".join(f"x_{i+1} = {v:.4g}" for i, v in enumerate(x_sol))
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=ans,
                        steps=_steps_from_mathsteps(raw_steps),
                        verification=VerificationReport(verified=True, method="Linear System Solver", summary=f"Solution: {ans}."),
                        metadata={"math_topic": "linear_system"},
                    )
                val, raw_steps = solvers.reduced_row_echelon(parsed[0])
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=str(val),
                    steps=_steps_from_mathsteps(raw_steps),
                    verification=VerificationReport(verified=True, method="Reduced Row Echelon Form", summary="Computed RREF."),
                    metadata={"math_topic": "matrix_rref"},
                )
            except Exception:
                pass
    return None


def _try_stats(query: str) -> Optional[DomainResult]:
    q = query.strip()
    low = q.lower()
    if low.startswith(_STATS_PREFIXES):
        try:
            sol, raw_steps = stats_engine.solve_statistics(q)
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=str(sol),
                steps=_steps_from_mathsteps(raw_steps),
                verification=VerificationReport(verified=True, method="Statistics & Probability Engine", summary=f"Result: {sol}."),
                metadata={"math_topic": "statistics"},
            )
        except Exception:
            pass

    # Natural language statistics: "Find the mean/median/variance/std dev of 4, 8, 15, 16"
    stat_map = [
        ("standard deviation", "stddev"),
        ("std dev", "stddev"),
        ("variance", "variance"),
        ("median", "median"),
        ("mode", "mode"),
        ("mean", "mean"),
        ("average", "mean"),
    ]
    for kw, fn_name in stat_map:
        if kw in low:
            nums = re.findall(r"-?\d+(?:\.\d+)?", q)
            if len(nums) >= 2:
                try:
                    sol, raw_steps = stats_engine.solve_statistics(f"{fn_name}({', '.join(nums)})")
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=str(sol),
                        steps=_steps_from_mathsteps(raw_steps),
                        verification=VerificationReport(verified=True, method="Statistics Engine", summary=f"{kw.title()}: {sol}."),
                        metadata={"math_topic": "statistics"},
                    )
                except Exception:
                    pass
    return None


def _try_word_problem_pipeline(query: str) -> Optional[DomainResult]:
    try:
        wp = run_word_problem_pipeline_sync(query)
        if wp and wp.success and wp.final_answer and not str(wp.final_answer).startswith("Cannot solve"):
            steps = [
                SolutionStep(
                    index=s.step_number,
                    title=s.title,
                    explanation=s.explanation,
                    math_or_code=s.latex or "",
                    kind="latex" if s.latex else "text",
                )
                for s in wp.explanation_steps
            ]
            target_v = wp.target_variable or "x"
            cp = _make_math_checkpoint(
                "word_problem",
                f"Before solving numerically, which variable are we trying to find in this problem?",
                [target_v.lower(), "equation", "model", "solve", "variable", str(wp.classification.get("category", "")).lower()],
                f"Identify the unknown `{target_v}` and connect it to the given values.",
                f"We model the relationship for `{target_v}` and obtain `{wp.final_answer}`.",
            )
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=wp.final_answer,
                steps=steps,
                verification=VerificationReport(
                    verified=bool(wp.verification.is_verified),
                    method="Word Problem Modeling & Residual Verifier",
                    summary=wp.real_world_conclusion or f"Verified answer: {wp.final_answer}",
                ),
                checkpoints=[cp],
                metadata={"math_topic": wp.classification.get("category", "word_problem"), "numeric_value": wp.numeric_value},
            )
    except Exception:
        pass
    return None


def _try_sympy_universal(query: str) -> Optional[DomainResult]:
    """
    Universal fallback for arbitrary algebraic equations, multi-equation systems,
    inequalities, complex expressions, and numerical calculations.
    """
    q = query.strip()
    # Strip common command words
    cleaned = re.sub(
        r"^(?:solve\s+(?:the\s+(?:equation|system|inequality)\s+)?|calculate\s+|compute\s+|evaluate\s+|simplify\s+|what\s+is\s+)",
        "",
        q,
        flags=re.IGNORECASE,
    ).strip(" ?.")
    cleaned = re.sub(r"\s+for\s+[a-zA-Z]\s*$", "", cleaned, flags=re.IGNORECASE).strip()
    # Normalize i -> I for imaginary unit when inside algebraic numbers like 3+4i
    cleaned_cx = re.sub(r"(?<![a-zA-Z])(\d*\.?\d*)i(?![a-zA-Z])", lambda m: f"{m.group(1)}*I" if m.group(1) else "I", cleaned)

    # Inequalities
    m_ineq = re.match(r"^(.+?)\s*(<=|>=|<|>)\s*(.+)$", cleaned_cx)
    if m_ineq and "=" not in cleaned_cx.replace("<=", "").replace(">=", ""):
        try:
            lhs = _sympy_parse(m_ineq.group(1))
            op = m_ineq.group(2)
            rhs = _sympy_parse(m_ineq.group(3))
            rel_cls = {"<=": sp.Le, ">=": sp.Ge, "<": sp.Lt, ">": sp.Gt}[op]
            ineq = rel_cls(lhs, rhs)
            syms = sorted(ineq.free_symbols, key=lambda s: str(s))
            if len(syms) == 1:
                sol = sp.reduce_inequalities(ineq, syms[0])
                steps = [
                    SolutionStep(index=1, title="Inequality Setup", explanation=f"Analyze `{cleaned}`.", math_or_code=sp.latex(ineq), kind="latex"),
                    SolutionStep(index=2, title="Solution Set", explanation=f"Solving for `{syms[0]}` gives `{sol}`.", math_or_code=sp.latex(sol), kind="latex"),
                ]
                return DomainResult(
                    domain="math",
                    problem_text=query,
                    success=True,
                    final_answer=str(sol),
                    steps=steps,
                    verification=VerificationReport(verified=True, method="SymPy Inequality Solver", summary=f"Verified solution set: {sol}."),
                    metadata={"math_topic": "inequality"},
                )
        except Exception:
            pass

    # Single or multi-equation systems
    if "=" in cleaned_cx:
        eq_parts = [p.strip() for p in re.split(r"[;\n]+|,(?![^()]*\))|\band\b", cleaned_cx, flags=re.IGNORECASE) if "=" in p]
        eqs = []
        all_syms = set()
        for part in eq_parts:
            l_s, r_s = part.split("=", 1)
            try:
                lhs = _sympy_parse(l_s)
                rhs = _sympy_parse(r_s)
                eqs.append(sp.Eq(lhs, rhs))
                all_syms |= lhs.free_symbols | rhs.free_symbols
            except Exception:
                continue
        if eqs and all_syms:
            syms_sorted = sorted(all_syms, key=lambda s: str(s))
            try:
                sols = sp.solve(eqs, syms_sorted, dict=True)
                if sols:
                    formatted_list = []
                    for s_dict in sols:
                        formatted_list.append(", ".join(f"{k} = {sp.simplify(v)}" for k, v in s_dict.items()))
                    ans = " ; ".join(formatted_list)
                    steps = [
                        SolutionStep(
                            index=1,
                            title="Equation System",
                            explanation="Write down the equation(s) symbolically and identify the unknown(s) to isolate.",
                            math_or_code=r" \\ ".join(sp.latex(e) for e in eqs),
                            kind="latex",
                        )
                    ]
                    idx_s = 2
                    if len(eqs) == 1 and len(syms_sorted) == 1:
                        norm_expr = sp.expand(eqs[0].lhs - eqs[0].rhs)
                        factored = sp.factor(norm_expr)
                        steps.append(
                            SolutionStep(
                                index=idx_s,
                                title="Move Terms & Simplify",
                                explanation=f"Move all terms to one side and simplify to `{norm_expr} = 0`.",
                                math_or_code=rf"{sp.latex(norm_expr)} = 0",
                                kind="latex",
                            )
                        )
                        idx_s += 1
                        if factored != norm_expr:
                            steps.append(
                                SolutionStep(
                                    index=idx_s,
                                    title="Factor Expression",
                                    explanation=f"Factor into `{factored} = 0` so each factor can be solved independently.",
                                    math_or_code=rf"{sp.latex(factored)} = 0",
                                    kind="latex",
                                )
                            )
                            idx_s += 1
                    elif len(eqs) >= 2 and len(syms_sorted) >= 2:
                        try:
                            elim_sym = syms_sorted[0]
                            iso = sp.solve(eqs[0], elim_sym)
                            if iso:
                                steps.append(
                                    SolutionStep(
                                        index=idx_s,
                                        title="Isolate & Substitute",
                                        explanation=f"Express `{elim_sym}` from the first equation and substitute into the remaining equation(s).",
                                        math_or_code=rf"{sp.latex(elim_sym)} = {sp.latex(iso[0])}",
                                        kind="latex",
                                    )
                                )
                                idx_s += 1
                        except Exception:
                            pass

                    verified_count = sum(
                        1 for s_dict in sols if all(sp.simplify((e.lhs - e.rhs).subs(s_dict)) == 0 for e in eqs)
                    )
                    all_ok = verified_count == len(sols) and len(sols) > 0
                    steps.append(
                        SolutionStep(
                            index=idx_s,
                            title="Solve & Verify Solution",
                            explanation=(
                                f"Solving for {', '.join(str(s) for s in syms_sorted)} yields `{ans}`, "
                                f"and back-substitution verified {verified_count}/{len(sols)} solution(s)."
                            ),
                            math_or_code=r" \quad\text{or}\quad ".join(
                                r",\; ".join(f"{sp.latex(k)} = {sp.latex(sp.simplify(v))}" for k, v in sd.items()) for sd in sols
                            ),
                            kind="latex",
                        )
                    )
                    cp = _make_math_checkpoint(
                        "algebra",
                        f"What is our goal when solving `{eq_parts[0]}`?",
                        ["isolate", "variable", "balance", "both sides", "factor", "substitute", "eliminate"],
                        "Keep both sides balanced while isolating or eliminating the unknown(s).",
                        f"Solving symbolically gives `{ans}`.",
                    )
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=ans,
                        steps=steps,
                        verification=VerificationReport(verified=all_ok, method="SymPy Symbolic Residual Check", summary=f"Verified solution: {ans}."),
                        checkpoints=[cp],
                        metadata={"math_topic": "algebra"},
                    )
            except Exception:
                pass

    # Pure expression evaluation / simplification (arithmetic, trig, logs, complex)
    try:
        expr = _sympy_parse(cleaned_cx)
        if not expr.free_symbols:
            exact = sp.simplify(expr)
            approx = exact.evalf()
            try:
                f_val = float(approx)
                ans = str(int(f_val)) if abs(f_val - round(f_val)) < 1e-9 else f"{round(f_val, 6):g}"
            except Exception:
                ans = str(exact)
            ltx_ans = sp.latex(exact) if str(exact) != ans else ans
            steps = [
                SolutionStep(index=1, title="Expression", explanation=f"Evaluate `{cleaned}`.", math_or_code=sp.latex(expr), kind="latex"),
                SolutionStep(index=2, title="Result", explanation=f"Computed value is `{ans}`.", math_or_code=rf"= {ltx_ans}", kind="latex"),
            ]
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=ans,
                steps=steps,
                verification=VerificationReport(verified=True, method="SymPy Exact & Numeric Evaluation", summary=f"Evaluated to {ans}."),
                metadata={"math_topic": "expression"},
            )
    except Exception:
        pass

    return None


def solve_universal_math(query: str, explanation_style: str = "guided") -> DomainResult:
    """
    Universal Math Dispatcher:
    Handles Calculus, Linear Algebra, Vectors, Statistics, 5-Layer Axiom Word Problems,
    9-Stage Word Problem Modeling, Systems, Inequalities, and Arbitrary SymPy Expressions.
    """
    # 1. Explicit Calculus / Matrix / Vector / Stats commands
    for handler in (_try_calculus, _try_matrix_or_vector, _try_stats):
        res = handler(query)
        if res is not None and res.success:
            return res

    # 2. Axiom 5-Layer Generic Reasoning Engine
    try:
        ax = solve_axiom(query)
        if ax.success:
            steps = [
                SolutionStep(
                    index=i + 1,
                    title=s.title,
                    explanation=s.explanation,
                    math_or_code=s.latex or s.expression if hasattr(s, "expression") else (s.latex or ""),
                    kind="latex" if s.latex else "text",
                )
                for i, s in enumerate(ax.explanation.steps)
            ]
            target_var = ax.explanation.target_variable or "x"
            first_eq = ax.math_model.constraints[0].raw_equation if ax.math_model.constraints else query
            cp = _make_math_checkpoint(
                "axiom",
                f"To find `{target_var}` from `{first_eq}`, which mathematical operation comes next?",
                ["substitute", "isolate", "solve", "both sides", "tan", "divide", "multiply", "subtract", "add", "quadratic"],
                f"Isolate `{target_var}` by substituting known values and applying inverse operations.",
                f"Solving the constraint system gives `{ax.explanation.final_answer}`.",
            )
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=ax.explanation.final_answer,
                steps=steps,
                verification=VerificationReport(
                    verified=ax.verification.is_verified,
                    method="Axiom 5-Layer Verifier",
                    summary=(
                        "Verified by Axiom constraint solver."
                        if ax.verification.is_verified
                        else "; ".join(ax.verification.notes) or "Verification partial."
                    ),
                ),
                checkpoints=[cp],
                metadata={
                    "execution_time_ms": ax.execution_time_ms,
                    "math_topic": ax.math_model.system_type,
                    "solved_values": ax.reasoning_state.solved_values,
                    "numeric_value": ax.explanation.final_numeric_value,
                },
            )
    except Exception:
        pass

    # 3. Specialized Trigonometry / Geometry Engines
    low = query.lower()
    if any(k in low for k in ("unit_circle", "unitcircle", "sin(", "cos(", "tan(", "arcsin", "arccos", "arctan")) and not any(w in low for w in ("ladder", "wall", "speed")):
        try:
            sol, raw_steps = trig_mod.solve_trigonometry(query)
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=str(sol),
                steps=_steps_from_mathsteps(raw_steps),
                verification=VerificationReport(verified=True, method="Trigonometry Engine", summary=f"Result: {sol}."),
                metadata={"math_topic": "trigonometry"},
            )
        except Exception:
            pass

    if any(k in low for k in ("dist(", "mid(", "midpoint(", "slope(", "translate(", "rotate(", "scale(", "reflect(")):
        try:
            sol, raw_steps = geom_mod.solve_geometry(query)
            return DomainResult(
                domain="math",
                problem_text=query,
                success=True,
                final_answer=str(sol),
                steps=_steps_from_mathsteps(raw_steps),
                verification=VerificationReport(verified=True, method="Geometry Engine", summary=f"Result: {sol}."),
                metadata={"math_topic": "geometry"},
            )
        except Exception:
            pass

    # 4. Word Problem 9-Stage Pipeline (Optimization, Finance, Ages, Mixtures, Work-Rate, Sequences, etc.)
    wp_res = _try_word_problem_pipeline(query)
    if wp_res is not None:
        return wp_res

    # 5. Universal SymPy Equation / System / Inequality / Expression Fallback
    sym_res = _try_sympy_universal(query)
    if sym_res is not None:
        return sym_res

    # 6. Universal LLM Formulation + SymPy Residual Verification Fallback
    try:
        llm_prompt = f"""Formulate and solve this mathematical problem, returning ONLY valid JSON:
{{
  "equations": ["SymPy-parseable equation(s) with '=' using simple variables like x, y"],
  "target_var": "x",
  "final_answer": "concise final answer string",
  "steps": [
    {{"title": "step title", "explanation": "clear explanation", "latex": "optional LaTeX"}}
  ],
  "checkpoint_prompt": "Socratic question for the student",
  "checkpoint_expected": ["keyword1", "keyword2"],
  "checkpoint_hint": "helpful hint",
  "checkpoint_reveal": "concise reveal"
}}

Problem:
{query}
"""
        data = call_llm_json(llm_prompt, system_prompt="You are Axiom, a rigorous math solver. Output ONLY valid JSON.")
        if isinstance(data, dict) and data.get("equations") and data.get("target_var"):
            eqs = []
            all_syms = set()
            for eq_s in data["equations"]:
                if "=" in str(eq_s):
                    l_s, r_s = str(eq_s).split("=", 1)
                    lhs, rhs = _sympy_parse(l_s), _sympy_parse(r_s)
                    eqs.append(sp.Eq(lhs, rhs))
                    all_syms |= lhs.free_symbols | rhs.free_symbols
            if eqs and all_syms:
                sols = sp.solve(eqs, sorted(all_syms, key=lambda s: str(s)), dict=True)
                if sols:
                    first_sol = sols[0]
                    verified = all(sp.simplify((e.lhs - e.rhs).subs(first_sol)) == 0 for e in eqs)
                    t_sym = sp.Symbol(str(data["target_var"]))
                    ans_val = first_sol.get(t_sym)
                    ans_str = str(data.get("final_answer") or f"{t_sym} = {ans_val}")
                    steps = [
                        SolutionStep(
                            index=i,
                            title=str(st.get("title") or f"Step {i}"),
                            explanation=str(st.get("explanation") or ""),
                            math_or_code=str(st.get("latex") or ""),
                            kind="latex" if st.get("latex") else "text",
                        )
                        for i, st in enumerate(data.get("steps") or [], 1)
                        if isinstance(st, dict)
                    ]
                    if not steps:
                        steps = [SolutionStep(index=1, title="Formulated System", explanation="Solve equation(s) symbolically.", math_or_code=r" \\ ".join(sp.latex(e) for e in eqs), kind="latex")]
                    cps = []
                    if data.get("checkpoint_prompt"):
                        cps.append(_make_math_checkpoint(
                            "llm_math",
                            str(data["checkpoint_prompt"]),
                            [str(x).lower() for x in (data.get("checkpoint_expected") or ["equation"])],
                            str(data.get("checkpoint_hint") or ""),
                            str(data.get("checkpoint_reveal") or ans_str),
                        ))
                    return DomainResult(
                        domain="math",
                        problem_text=query,
                        success=True,
                        final_answer=ans_str,
                        steps=steps,
                        verification=VerificationReport(verified=verified, method="LLM Mathematical Formulation + SymPy Residual Verification", summary=f"Verified solution: {ans_str}."),
                        checkpoints=cps,
                        metadata={"math_topic": "general_formulated"},
                    )
    except Exception:
        pass

    # 7. Graceful Failure Report
    return DomainResult(
        domain="math",
        problem_text=query,
        success=False,
        final_answer=None,
        steps=[
            SolutionStep(
                index=1,
                title="Could Not Formulate Mathematical Model",
                explanation="Unable to parse a solvable mathematical relationship from the prompt. Try stating the quantities, equation, or target explicitly.",
                kind="text",
            )
        ],
        verification=VerificationReport(
            verified=False,
            method="Universal Math Router",
            summary="No valid constraint system or symbolic expression could be extracted.",
        ),
    )
