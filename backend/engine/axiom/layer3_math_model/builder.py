import math
import sympy as sp
from typing import Dict, List, Any, Optional
from ..layer2_semantic.semantic_model import SemanticProblem, SemanticQuantity, SemanticRelation
from .constraint_system import MathVariable, MathConstraint, ConstraintSystem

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
        if q.is_target:
            system.target_symbol = sym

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

        elif rel.relation_type == "algebraic_equality":
            eq_str = rel.metadata.get("equation", "")
            if '=' in eq_str:
                lhs_str, rhs_str = eq_str.split('=', 1)
                try:
                    lhs = sp.sympify(lhs_str.replace('^', '**'))
                    rhs = sp.sympify(rhs_str.replace('^', '**'))
                    inv_vars = [str(s) for s in (lhs.free_symbols | rhs.free_symbols)]
                    for iv in inv_vars:
                        # Free symbol in the equation is the unknown variable and target
                        system.variables[iv] = MathVariable(
                            symbol=iv,
                            name=f"variable_{iv}",
                            value=None,
                            is_target=True,
                            domain="real"
                        )
                        system.target_symbol = iv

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

    # If no explicit constraints generated yet, attempt to infer from target and knowns
    if not system.constraints and system.unknown_symbols:
        target_sym = system.target_symbol
        # Fallback to single linear variable if text has numbers
        knowns = system.known_values
        if knowns:
            # Create default balance constraint
            pass

    return system
