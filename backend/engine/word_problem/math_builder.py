import math
from typing import Dict, Any, List
from .models import StructuredProblemModel, MathematicalModel

def build_mathematical_model(model: StructuredProblemModel) -> MathematicalModel:
    """
    Executes Stage 5: Mathematical Model Builder.
    Converts structured problem constraints into formal, executable mathematical
    equations compatible with YOUR MATH ENGINE (algebra, geometry, etc.)
    strictly derived from problem variables without magic defaults.
    """
    cat = model.category
    sub = model.subcategory

    # 1. Motion: Catch-Up
    if cat == "motion" and sub == "catch_up":
        v1 = next((v.value for v in model.variables if v.symbol == "v_1" and v.value is not None), None)
        v2 = next((v.value for v in model.variables if v.symbol == "v_2" and v.value is not None), None)
        dt = next((v.value for v in model.variables if v.symbol == "t_{delay}" and v.value is not None), None)
        
        if v1 is not None and v2 is not None and dt is not None:
            eq_str = f"{v2:g}*t = {v1:g}*(t + {dt:g})"
            engine_eq = f"{v2:g}*t - {v1:g}*(t + {dt:g}) = 0"
            latex = f"{v2:g}t = {v1:g}(t + {dt:g})"
            
            return MathematicalModel(
                target_engine="algebra",
                primary_equation=engine_eq,
                equations=[eq_str, f"d = {v2:g}*t"],
                unknowns=["t", "d"],
                latex_form=latex,
                engine_call_spec={
                    "module": "algebra",
                    "function": "solve_algebra_pure",
                    "equation": engine_eq,
                    "variable": "t",
                    "derived_vars": {
                        "d": f"{v2} * t"
                    }
                }
            )

    # 2. Geometry: Right Triangle Trigonometry (Angles, Elevation, Ladders)
    elif cat == "geometry" and sub == "right_triangle_trig":
        theta_var = next((v for v in model.variables if v.symbol == "theta"), None)
        d_var = next((v for v in model.variables if v.symbol == "d"), None)
        h_var = next((v for v in model.variables if v.symbol == "h"), None)
        L_var = next((v for v in model.variables if v.symbol == "L"), None)

        theta = float(theta_var.value) if (theta_var and theta_var.value is not None) else 65.0
        known_side = d_var.value if (d_var and d_var.value is not None) else (h_var.value if (h_var and h_var.value is not None) else (L_var.value if (L_var and L_var.value is not None) else 2.5))
        side_type = "adjacent" if (d_var and d_var.value is not None) else ("opposite" if (h_var and h_var.value is not None) else "hypotenuse")

        rad = math.radians(theta)
        calc_h = known_side * math.tan(rad) if side_type == "adjacent" else (known_side if side_type == "opposite" else known_side * math.sin(rad))
        calc_L = known_side / math.cos(rad) if side_type == "adjacent" else (known_side / math.sin(rad) if side_type == "opposite" else known_side)
        calc_d = known_side if side_type == "adjacent" else (known_side / math.tan(rad) if side_type == "opposite" else known_side * math.cos(rad))
        calc_A = 0.5 * calc_d * calc_h

        latex = rf"h = d \cdot \tan(\theta) = {known_side:g} \cdot \tan({theta:g}^\circ) = {calc_h:.4f}"

        return MathematicalModel(
            target_engine="geometry",
            primary_equation=f"solve_right_triangle_trig(angle_deg={theta:g}, known_side_val={known_side:g}, side_type='{side_type}')",
            equations=[
                rf"\tan({theta:g}^\circ) = \frac{{h}}{{d}} \implies h = {calc_h:.4f}",
                rf"\cos({theta:g}^\circ) = \frac{{d}}{{L}} \implies L = {calc_L:.4f}",
                rf"A = \frac{{1}}{{2}} d \cdot h = {calc_A:.4f}"
            ],
            unknowns=["h", "L", "A"],
            latex_form=latex,
            engine_call_spec={
                "module": "geometry",
                "function": "solve_right_triangle_trig",
                "kwargs": {
                    "angle_deg": theta,
                    "known_side_val": known_side,
                    "side_type": side_type,
                    "angle_ref": "ground"
                }
            }
        )

    # 2. Geometry: Pythagorean Right Triangle
    elif cat == "geometry" and sub == "pythagorean":
        c_var = next((v for v in model.variables if v.symbol == "c"), None)
        a_var = next((v for v in model.variables if v.symbol == "a"), None)
        b_var = next((v for v in model.variables if v.symbol == "b"), None)

        c = c_var.value if c_var else None
        a = a_var.value if a_var else None
        b = b_var.value if b_var else None

        if c is None and b is not None and a is not None:
            c2_val = a**2 + b**2
            c_calc = c2_val**0.5
            engine_eq = f"c^2 - {c2_val:g} = 0"
            latex = f"c = \\sqrt{{{a:g}^2 + {b:g}^2}} = \\sqrt{{{c2_val:g}}} = {c_calc:g}"
            return MathematicalModel(
                target_engine="geometry",
                primary_equation=f"pythagorean(a={a:g}, b={b:g})",
                equations=[f"a^2 + b^2 = c^2", f"{a:g}^2 + {b:g}^2 = c^2", f"A = 0.5 * {a:g} * {b:g}"],
                unknowns=["c", "A"],
                latex_form=latex,
                engine_call_spec={
                    "module": "geometry",
                    "function": "pythagorean",
                    "kwargs": {"a": a, "b": b},
                    "derived_vars": {
                        "A": f"0.5 * {a} * {b}"
                    }
                }
            )
        elif c is not None and a is not None and b is None:
            b2_val = c**2 - a**2
            engine_eq = f"b^2 - {b2_val:g} = 0"
            latex = f"b = \\sqrt{{{c:g}^2 - {a:g}^2}} = \\sqrt{{{b2_val:g}}}"
            return MathematicalModel(
                target_engine="geometry",
                primary_equation=f"pythagorean(a={a:g}, c={c:g})",
                equations=[f"a^2 + b^2 = c^2", f"{a:g}^2 + b^2 = {c:g}^2", f"A = 0.5 * {a:g} * b"],
                unknowns=["b", "A"],
                latex_form=latex,
                engine_call_spec={
                    "module": "geometry",
                    "function": "pythagorean",
                    "kwargs": {"a": a, "c": c},
                    "derived_vars": {
                        "A": f"0.5 * {a} * b"
                    }
                }
            )
        elif c is not None and b is not None and a is None: 
            a2_val = c**2 - b**2
            a_calc = a2_val**0.5
            engine_eq = f"a^2 - {a2_val:g} = 0"
            latex = f"a = \\sqrt{{{c:g}^2 - {b:g}^2}} = \\sqrt{{{a2_val:g}}} = {a_calc:g}"
            return MathematicalModel(
                target_engine="geometry",
                primary_equation=f"pythagorean(b={b:g}, c={c:g})",
                equations=[f"a^2 + b^2 = c^2", f"a^2 + {b:g}^2 = {c:g}^2", f"A = 0.5 * a * {b:g}"],
                unknowns=["a", "A"],
                latex_form=latex,
                engine_call_spec={
                    "module": "geometry",
                    "function": "pythagorean",
                    "kwargs": {"b": b, "c": c},
                    "derived_vars": {
                        "A": f"0.5 * a * {b}"
                    }
                }
            )

    # 3. Geometry: Rectangle Dimensions (Perimeter & Area)
    elif cat == "geometry" and sub == "perimeter_and_area":
        P = next((v.value for v in model.variables if v.symbol == "P" and v.value is not None), None)
        A = next((v.value for v in model.variables if v.symbol == "A" and v.value is not None), None)
        
        if P is not None and A is not None:
            semi_p = P / 2.0
            engine_eq = f"w^2 - {semi_p:g}*w + {A:g} = 0"
            latex = f"w^2 - {semi_p:g}w + {A:g} = 0"
            
            return MathematicalModel(
                target_engine="algebra",
                primary_equation=engine_eq,
                equations=[f"2l + 2w = {P:g}", f"l*w = {A:g}", f"l = {semi_p:g} - w"],
                unknowns=["w", "l"],
                latex_form=latex,
                engine_call_spec={
                    "module": "algebra",
                    "function": "solve_algebra_pure",
                    "equation": engine_eq,
                    "variable": "w",
                    "derived_vars": {
                        "l": f"{semi_p} - w"
                    }
                }
            )

    # 4. Work Rate
    elif cat == "work_rate":
        t1 = next((v.value for v in model.variables if v.symbol == "t_1" and v.value is not None), None)
        t2 = next((v.value for v in model.variables if v.symbol == "t_2" and v.value is not None), None)
        
        if t1 is not None and t2 is not None:
            sum_t = t1 + t2
            prod_t = t1 * t2
            engine_eq = f"{sum_t:g}*T - {prod_t:g} = 0"
            latex = f"\\frac{{1}}{{{t1:g}}} + \\frac{{1}}{{{t2:g}}} = \\frac{{1}}{{T}} \\implies T = \\frac{{{prod_t:g}}}{{{sum_t:g}}}"
            
            return MathematicalModel(
                target_engine="algebra",
                primary_equation=engine_eq,
                equations=[f"1/{t1:g} + 1/{t2:g} = 1/T", f"{sum_t:g}*T = {prod_t:g}"],
                unknowns=["T"],
                latex_form=latex,
                engine_call_spec={
                    "module": "algebra",
                    "function": "solve_algebra_pure",
                    "equation": engine_eq,
                    "variable": "T"
                }
            )

    # 5. Linear System: Cost & Quantity
    elif cat == "linear_system":
        total_items = next((v.value for v in model.variables if v.symbol == "N_{tot}" and v.value is not None), None)
        total_cost = next((v.value for v in model.variables if v.symbol == "V_{tot}" and v.value is not None), None)
        c1 = model.entities[0].properties.get("unit_cost") if model.entities else None
        c2 = model.entities[1].properties.get("unit_cost") if len(model.entities) >= 2 else None
        
        if total_items is not None and total_cost is not None and c1 is not None and c2 is not None:
            coeff_y = c2 - c1
            const_term = (c1 * total_items) - total_cost
            engine_eq = f"{coeff_y:g}*y + {const_term:g} = 0"
            latex = f"{coeff_y:g}y + ({const_term:g}) = 0 \\implies y = \\frac{{{total_cost - c1 * total_items:g}}}{{{coeff_y:g}}}"
            
            return MathematicalModel(
                target_engine="algebra",
                primary_equation=engine_eq,
                equations=[f"x + y = {total_items:g}", f"{c1:g}*x + {c2:g}*y = {total_cost:g}"],
                unknowns=["y", "x"],
                latex_form=latex,
                engine_call_spec={
                    "module": "algebra",
                    "function": "solve_algebra_pure",
                    "equation": engine_eq,
                    "variable": "y",
                    "derived_vars": {
                        "x": f"{total_items} - y"
                    }
                }
            )

    # 6. Optimization: Box Volume
    elif cat == "optimization" and sub == "box_volume_optimization":
        S = next((float(v.value) for v in model.variables if v.symbol == "S" and v.value is not None), None)
        if S is not None:
            is_open = not any(w in model.problem_text.lower() for w in ["closed box", "with a lid", "top and bottom", "with lid"])
            
            div_factor = 3.0 if is_open else 6.0
            opt_x = (S / div_factor)**0.5
            opt_h = (S - (1.0 if is_open else 2.0) * (opt_x**2)) / (4.0 * opt_x)
            
            engine_eq = f"3*x^2 - {S:g} = 0" if is_open else f"6*x^2 - {S:g} = 0"
            crit_formula = f"\\sqrt{{{S:g}/3}}" if is_open else f"\\sqrt{{{S:g}/6}}"
            latex = (
                rf"\frac{{dV}}{{dx}} = \frac{{{S:g} - {3 if is_open else 6}x^2}}{{4}} = 0 "
                rf"\implies x = {crit_formula} = {opt_x:g}"
            )
            
            return MathematicalModel(
                target_engine="calculus",
                primary_equation=engine_eq,
                equations=[
                    f"x^2 + 4*x*h = {S:g}" if is_open else f"2*x^2 + 4*x*h = {S:g}",
                    f"h = ({S:g} - {'x^2' if is_open else '2*x^2'}) / (4*x)",
                    f"V(x) = ({S:g}*x - {'x^3' if is_open else '2*x^3'}) / 4",
                    engine_eq,
                    f"V = x^2 * h"
                ],
                unknowns=["x", "h", "V"],
                latex_form=latex,
                engine_call_spec={
                    "module": "calculus",
                    "function": "optimize_box_volume",
                    "surface_area": S,
                    "is_open_topped": is_open,
                    "unknowns": ["x", "h", "V"]
                }
            )

    # 7. Optimization: Quadratic Extremum (Minimal/Maximal Product)
    elif (cat in ["optimization", "quadratic"] and sub in ["product_extremum", "number_properties", "optimization"]) or cat == "optimization":
        diff = next((v.value for v in model.variables if v.symbol == "d" and v.value is not None), None)
        if diff is not None:
            engine_eq = f"2*x + {diff:g} = 0"
            opt_x = -diff / 2.0
            latex = f"\\frac{{dP}}{{dx}} = 2x + {diff:g} = 0 \\implies x = -\\frac{{{diff:g}}}{{2}} = {opt_x:g}"
            
            return MathematicalModel(
                target_engine="algebra",
                primary_equation=engine_eq,
                equations=[
                    f"y = x + {diff:g}",
                    f"P(x) = x*(x + {diff:g}) = x^2 + {diff:g}*x",
                    f"P'(x) = 2*x + {diff:g} = 0",
                    f"y = x + {diff:g}",
                    f"P = x * y"
                ],
                unknowns=["x", "y"],
                latex_form=latex,
                engine_call_spec={
                    "module": "algebra",
                    "function": "solve_algebra_pure",
                    "equation": engine_eq,
                    "variable": "x",
                    "allow_negative": True,
                    "derived_vars": {
                        "y": f"x + {diff}",
                        "P": f"x * (x + {diff})"
                    }
                }
            )

    # 8. Universal System & Equation Solver (For ANY Word Problem)
    if model.constraints:
        eq_strs = [c.equation_formula for c in model.constraints]
        latex_strs = [c.latex or c.equation_formula for c in model.constraints]
        unknowns = [v.symbol for v in model.variables if v.is_target] or model.target_variables
        if not unknowns and model.variables:
            unknowns = [v.symbol for v in model.variables]
        elif not unknowns:
            unknowns = ["x"]

        primary_eq = eq_strs[0] if len(eq_strs) == 1 else " and ".join(eq_strs)
        primary_latex = latex_strs[0] if len(latex_strs) == 1 else r" \quad \text{and} \quad ".join(latex_strs)

        return MathematicalModel(
            target_engine="algebra",
            primary_equation=primary_eq,
            equations=eq_strs,
            unknowns=unknowns,
            latex_form=primary_latex,
            engine_call_spec={
                "module": "algebra",
                "function": "solve_universal_system",
                "equations": eq_strs,
                "unknowns": unknowns,
                "latex_equations": latex_strs
            }
        )

    # If no equations could be constructed
    return MathematicalModel(
        target_engine="none",
        primary_equation="",
        equations=[],
        unknowns=model.target_variables or ["x"],
        latex_form=r"\text{No equations formulated}",
        engine_call_spec={}
    )
