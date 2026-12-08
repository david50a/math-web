import math
import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)
from typing import Dict, List, Any, Optional
from ..layer2_semantic.semantic_model import SemanticProblem, SemanticQuantity, SemanticRelation
from .constraint_system import MathVariable, MathConstraint, ConstraintSystem

_SYMPY_TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


def _safe_parse_sympy(expr_str: str):
    cleaned = (expr_str or "").strip().replace("²", "^2").replace("³", "^3")
    return parse_expr(cleaned, transformations=_SYMPY_TRANSFORMS)

def choose_symbol(quantity: SemanticQuantity, used_symbols: set) -> str:
    """Assigns an intuitive mathematical symbol based on dimension and role."""
    if quantity.symbol_hint and quantity.symbol_hint not in used_symbols:
        return quantity.symbol_hint
    
    dim_defaults = {
        'rate': ['v', 'r', 's'],
        'time': ['t'],
        'length': ['d', 'h', 'b', 'l', 'w'],
        'angle': ['theta', 'alpha', 'beta'],
        'area': ['A', 'S'],
        'volume': ['V'],
        'money': ['C', 'P'],
        'dimensionless': ['x', 'y', 'z', 'k', 'n']
    }
    candidates = dim_defaults.get(quantity.dimension, ['x', 'y', 'z'])
    for c in candidates:
        if c not in used_symbols:
            return c
    for i in range(1, 10):
        c = f"x_{i}"
        if c not in used_symbols:
            return c
    return f"var_{len(used_symbols)}"

def build_mathematical_model(semantic_problem: SemanticProblem) -> ConstraintSystem:
    """
    Main entry point for Layer 3 — Mathematical Model.
    Transforms semantic entities and relations into a canonical constraint system.
    """
    system = ConstraintSystem()
    used_symbols = set()
    q_to_symbol: Dict[str, str] = {}

    # 1. Map Semantic Quantities to Symbolic MathVariables
    primary_target_assigned = False
    for q in semantic_problem.quantities:
        sym = choose_symbol(q, used_symbols)
        used_symbols.add(sym)
        q_to_symbol[q.id] = sym

        # Domain inference
        domain = "positive" if q.dimension in ['length', 'time', 'rate', 'area', 'volume'] else "real"
        if q.dimension == "angle":
            domain = "angle"

        system.variables[sym] = MathVariable(
            symbol=sym,
            name=q.id,
            unit=q.unit,
            value=q.value,
            is_target=q.is_target,
            domain=domain
        )
        if q.is_target and not primary_target_assigned:
            system.target_symbol = sym
            primary_target_assigned = True

    # 2. Build Constraints from Semantic Relations
    c_idx = 1
    for rel in semantic_problem.relations:
        if rel.relation_type == "rate_definition":
            # distance = rate * time
            d_id = rel.metadata.get("distance_id")
            t_id = rel.metadata.get("time_id")
            r_id = rel.metadata.get("rate_id")

            d_sym = q_to_symbol.get(d_id, 'd')
            t_sym = q_to_symbol.get(t_id, 't')
            r_sym = q_to_symbol.get(r_id, 'v')

            v_d = sp.Symbol(d_sym)
            v_t = sp.Symbol(t_sym)
            v_r = sp.Symbol(r_sym)

            # v = d / t  or  d = v * t
            constraint = MathConstraint(
                id=f"c_rate_{c_idx}",
                raw_equation=f"{r_sym} = {d_sym} / {t_sym}",
                lhs_expr=v_r,
                rhs_expr=v_d / v_t,
                latex=rf"{r_sym} = \frac{{{d_sym}}}{{{t_sym}}}",
                description="Rate-Distance-Time relationship",
                involved_variables=[r_sym, d_sym, t_sym]
            )
            system.constraints.append(constraint)
            system.system_type = "kinematic"
            c_idx += 1

        elif rel.relation_type == "right_triangle":
            # height = base * tan(angle)
            b_id = rel.metadata.get("base_id")
            a_id = rel.metadata.get("angle_id")
            h_id = rel.metadata.get("height_id")

            b_sym = q_to_symbol.get(b_id, 'b')
            a_sym = q_to_symbol.get(a_id, 'theta')
            h_sym = q_to_symbol.get(h_id, 'h')

            v_b = sp.Symbol(b_sym)
            v_a = sp.Symbol(a_sym)
            v_h = sp.Symbol(h_sym)

            # In degrees: tan(a * pi / 180)
            angle_val = system.variables.get(a_sym, MathVariable(symbol=a_sym, name='angle')).value
            if angle_val is not None:
                tan_expr = sp.tan(angle_val * sp.pi / 180)
                rhs = v_b * tan_expr
                inv_vars = [h_sym, b_sym]
            else:
                rhs = v_b * sp.tan(v_a * sp.pi / 180)
                inv_vars = [h_sym, b_sym, a_sym]

            constraint = MathConstraint(
                id=f"c_trig_{c_idx}",
                raw_equation=f"{h_sym} = {b_sym} * tan({a_sym})",
                lhs_expr=v_h,
                rhs_expr=rhs,
                latex=rf"{h_sym} = {b_sym} \cdot \tan({a_sym}^\circ)",
                description="Right-triangle trigonometric tangent ratio (opposite = adjacent * tan(angle))",
                involved_variables=inv_vars
            )
            system.constraints.append(constraint)
            system.system_type = "trigonometric"
            c_idx += 1

        elif rel.relation_type == "pythagorean":
            a_id = rel.metadata.get("a_id")
            b_id = rel.metadata.get("b_id")
            c_id = rel.metadata.get("c_id")
            a_sym = q_to_symbol.get(a_id, 'a')
            b_sym = q_to_symbol.get(b_id, 'b')
            c_sym = q_to_symbol.get(c_id, 'c')
            v_a, v_b, v_c = sp.Symbol(a_sym), sp.Symbol(b_sym), sp.Symbol(c_sym)
            if rel.metadata.get("find_leg"):
                # The larger known length is always the hypotenuse; target is the unknown leg
                a_val = system.known_values.get(a_sym)
                b_val = system.known_values.get(b_sym)
                if a_val is not None and b_val is not None and a_val > b_val:
                    hyp_sym, leg_sym = a_sym, b_sym
                    v_hyp, v_leg = v_a, v_b
                else:
                    hyp_sym, leg_sym = b_sym, a_sym
                    v_hyp, v_leg = v_b, v_a
                lhs = v_c**2 + v_leg**2
                rhs = v_hyp**2
                eq_str = f"{c_sym}^2 + {leg_sym}^2 = {hyp_sym}^2"
                latex_str = rf"{c_sym}^2 + {leg_sym}^2 = {hyp_sym}^2"
            else:
                lhs = v_a**2 + v_b**2
                rhs = v_c**2
                eq_str = f"{a_sym}^2 + {b_sym}^2 = {c_sym}^2"
                latex_str = rf"{a_sym}^2 + {b_sym}^2 = {c_sym}^2"
            system.constraints.append(MathConstraint(
                id=f"c_pyth_{c_idx}",
                raw_equation=eq_str,
                lhs_expr=lhs,
                rhs_expr=rhs,
                latex=latex_str,
                description="Pythagorean theorem for a right triangle",
                involved_variables=[a_sym, b_sym, c_sym],
            ))
            system.system_type = "geometric"
            c_idx += 1

            # Optional coupled right-triangle area constraint: A = (1/2) * leg1 * leg2
            area_id = rel.metadata.get("area_id")
            if area_id and area_id in q_to_symbol:
                area_sym = q_to_symbol[area_id]
                v_area = sp.Symbol(area_sym)
                if rel.metadata.get("find_leg"):
                    l1_sym, l2_sym = leg_sym, c_sym
                    v_l1, v_l2 = v_leg, v_c
                else:
                    l1_sym, l2_sym = a_sym, b_sym
                    v_l1, v_l2 = v_a, v_b
                system.constraints.append(MathConstraint(
                    id=f"c_area_{c_idx}",
                    raw_equation=f"{area_sym} = 0.5 * {l1_sym} * {l2_sym}",
                    lhs_expr=v_area,
                    rhs_expr=sp.Rational(1, 2) * v_l1 * v_l2,
                    latex=rf"{area_sym} = \frac{{1}}{{2}} \cdot {l1_sym} \cdot {l2_sym}",
                    description="Area of a right triangle equals half the product of its two perpendicular legs",
                    involved_variables=[area_sym, l1_sym, l2_sym],
                ))
                c_idx += 1

        elif rel.relation_type == "percentage_relation":
            pct_id = rel.metadata.get("pct_id")
            base_id = rel.metadata.get("base_id")
            target_id = rel.metadata.get("target_id")
            mode = rel.metadata.get("mode", "part")
            p_sym = q_to_symbol.get(pct_id, 'p')
            b_sym = q_to_symbol.get(base_id, 'B')
            t_sym = q_to_symbol.get(target_id, 'x')
            v_p, v_b, v_t = sp.Symbol(p_sym), sp.Symbol(b_sym), sp.Symbol(t_sym)
            if mode == "discount":
                rhs = v_b * (1 - v_p / 100)
                raw_eq = f"{t_sym} = {b_sym} * (1 - {p_sym}/100)"
                ltx = rf"{t_sym} = {b_sym} \cdot \left(1 - \frac{{{p_sym}}}{{100}}\right)"
            elif mode == "increase":
                rhs = v_b * (1 + v_p / 100)
                raw_eq = f"{t_sym} = {b_sym} * (1 + {p_sym}/100)"
                ltx = rf"{t_sym} = {b_sym} \cdot \left(1 + \frac{{{p_sym}}}{{100}}\right)"
            else:
                rhs = v_b * (v_p / 100)
                raw_eq = f"{t_sym} = {b_sym} * ({p_sym}/100)"
                ltx = rf"{t_sym} = {b_sym} \cdot \frac{{{p_sym}}}{{100}}"
            system.constraints.append(MathConstraint(
                id=f"c_pct_{c_idx}",
                raw_equation=raw_eq,
                lhs_expr=v_t,
                rhs_expr=rhs,
                latex=ltx,
                description=f"Percentage ({mode}) relationship",
                involved_variables=[t_sym, b_sym, p_sym],
            ))
            system.system_type = "algebraic"
            c_idx += 1

        elif rel.relation_type == "pure_expression":
            expr_str = rel.metadata.get("expression", "")
            try:
                rhs = _safe_parse_sympy(expr_str)
                t_sym = system.target_symbol or "x"
                if t_sym not in system.variables:
                    system.variables[t_sym] = MathVariable(symbol=t_sym, name="result", value=None, is_target=True)
                system.constraints.append(MathConstraint(
                    id=f"c_expr_{c_idx}",
                    raw_equation=f"{t_sym} = {expr_str}",
                    lhs_expr=sp.Symbol(t_sym),
                    rhs_expr=rhs,
                    latex=rf"{t_sym} = {sp.latex(rhs)}",
                    description="Direct arithmetic / algebraic expression evaluation",
                    involved_variables=[t_sym],
                ))
                system.system_type = "algebraic"
                c_idx += 1
            except Exception:
                pass

        elif rel.relation_type == "algebraic_equality":
            eq_str = rel.metadata.get("equation", "")
            if '=' in eq_str and not any(op in eq_str for op in ('<=', '>=')):
                lhs_str, rhs_str = eq_str.split('=', 1)
                try:
                    lhs = _safe_parse_sympy(lhs_str)
                    rhs = _safe_parse_sympy(rhs_str)
                    inv_vars = sorted(str(s) for s in (lhs.free_symbols | rhs.free_symbols))
                    # Drop heuristic numeric-only quantities and orphaned placeholder targets not in the equation
                    for k in list(system.variables.keys()):
                        if system.variables[k].name.startswith("quantity_") or (
                            system.variables[k].name.startswith("target_") and k not in inv_vars
                        ):
                            del system.variables[k]
                    preferred_target = system.target_symbol if system.target_symbol in inv_vars else None
                    for iv in inv_vars:
                        existing = system.variables.get(iv)
                        is_tgt = (preferred_target is None or iv == preferred_target)
                        if existing is None or existing.name.startswith(("quantity_", "variable_", "target_")):
                            system.variables[iv] = MathVariable(
                                symbol=iv,
                                name=f"variable_{iv}",
                                value=None,
                                is_target=is_tgt,
                                domain="real"
                            )
                        if preferred_target is None:
                            preferred_target = iv
                    if preferred_target:
                        system.target_symbol = preferred_target

                    constraint = MathConstraint(
                        id=f"c_alg_{c_idx}",
                        raw_equation=eq_str,
                        lhs_expr=lhs,
                        rhs_expr=rhs,
                        latex=f"{sp.latex(lhs)} = {sp.latex(rhs)}",
                        description=f"Algebraic equality constraint for variable {', '.join(inv_vars)}",
                        involved_variables=inv_vars
                    )
                    system.constraints.append(constraint)
                    system.system_type = "algebraic"
                    c_idx += 1
                except Exception:
                    pass

    return system
