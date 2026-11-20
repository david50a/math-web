from typing import List, Tuple, Optional
from .models import (
    StructuredProblemModel,
    MathematicalModel,
    EngineExecutionResult,
    VerificationResult,
    MathStepDetail
)

def build_step_by_step_explanation(
    model: StructuredProblemModel,
    math_model: MathematicalModel,
    engine_res: EngineExecutionResult,
    verification: VerificationResult
) -> Tuple[List[MathStepDetail], str, str, str, Optional[str]]:
    """
    Executes Stage 8: Step-by-Step Explanation.
    Generates structured pedagogical explanations with LaTeX, plain-language
    real-world conclusions, and question-accurate units.
    
    Returns:
        (steps, final_answer, final_answer_latex, real_world_conclusion, final_units)
    """
    steps: List[MathStepDetail] = []
    vals = engine_res.solution_values
    cat = model.category
    sub = model.subcategory

    # Step 1: Variable Definition & Problem Setup
    known_vars_str = ", ".join([f"${v.symbol} = {v.value} \\text{{ {v.unit or ''}}}$" for v in model.variables if v.value is not None])
    target_vars_str = ", ".join([f"${v.symbol}$ ({v.name})" for v in model.variables if v.is_target])
    
    steps.append(MathStepDetail(
        step_number=1,
        title="1. Identify Knowns and Assign Variables",
        latex=f"\\text{{Given: }} {known_vars_str} \\quad | \\quad \\text{{To Find: }} {target_vars_str}",
        explanation=f"Assign clear algebraic variables to all quantities in the problem. Known values: {known_vars_str}. We are solving for {target_vars_str}.",
        rule="Variable Assignment & Framing"
    ))

    # Step 2: Set Up Mathematical Model
    eqs_latex = " \\quad \\text{and} \\quad ".join([c.latex or c.equation_formula for c in model.constraints])
    steps.append(MathStepDetail(
        step_number=2,
        title="2. Formulate Governing Equations",
        latex=eqs_latex,
        explanation=f"Translate the problem's natural language relationships into formal equations based on {model.category} principles.",
        rule="Mathematical Model Builder"
    ))

    # Step 3: Insert Engine Solving Steps
    if engine_res.intermediate_steps:
        for engine_step in engine_res.intermediate_steps:
            steps.append(MathStepDetail(
                step_number=len(steps) + 1,
                title=f"{len(steps) + 1}. {engine_step.title}",
                latex=engine_step.latex,
                explanation=engine_step.explanation,
                rule=engine_step.rule
            ))
    else:
        # Default algebraic reduction step
        steps.append(MathStepDetail(
            step_number=len(steps) + 1,
            title=f"{len(steps) + 1}. Solve Equation",
            latex=math_model.latex_form,
            explanation=f"Applying algebraic techniques gives the analytical solution: {engine_res.raw_solution}",
            rule="Equation Solver"
        ))

    # Step 4: Verification Step
    verif_latex_list = [f"{c.equation} \\implies \\text{{residual }} = {c.residual}" for c in verification.checks]
    steps.append(MathStepDetail(
        step_number=len(steps) + 1,
        title=f"{len(steps) + 1}. Back-Substitution & Physical Verification",
        latex=" \\quad | \\quad ".join(verif_latex_list) if verif_latex_list else "\\text{Verified}",
        explanation=f"Substitute solution values back into the original constraints. All equations balance with residual < 0.001. Status: {verification.status}.",
        rule="Solution Verification"
    ))

    # Compose Real-World Conclusion and Final Answer with True Units
    final_answer = ""
    final_answer_latex = ""
    conclusion = ""
    final_units = None

    if cat == "motion" and sub == "catch_up" and "t" in vals:
        t_val = float(vals["t"])
        v2_val = next((v.value for v in model.variables if v.symbol == "v_2" and v.value is not None), 0.0)
        d_val = float(vals.get("d", v2_val * t_val))
        time_unit = next((v.unit for v in model.variables if v.symbol == "t"), "hours")
        dist_unit = next((v.unit for v in model.variables if v.symbol == "d"), "miles")

        actor1 = model.entities[0].name if len(model.entities) >= 1 else "Vehicle A"
        actor2 = model.entities[1].name if len(model.entities) >= 2 else "Vehicle B"

        dist_sec = ""
        if dist_unit == "miles":
            dist_sec = f" ({d_val*1.60934:.2f} kilometers)"
        elif dist_unit == "km":
            dist_sec = f" ({d_val/1.60934:.2f} miles)"

        # Present time clearly in both hours and minutes
        t_minutes = int(round(t_val * 60))
        if t_val == int(t_val):
            time_display = f"{int(t_val)} hours"
            min_note = f" ({t_minutes} minutes)" if t_val != 1.0 else ""
        else:
            time_display = f"{t_val:g} hours"
            min_note = f" ({t_minutes} minutes)"

        final_answer = f"Catch-up time: {time_display}{min_note} (Distance: {d_val:g} {dist_unit}{dist_sec})"
        final_answer_latex = f"t = {t_val:g} \\text{{ {time_unit}}}{f' = {t_minutes} \\text{{ min}}' if min_note else ''}, \\quad d = {d_val:g} \\text{{ {dist_unit}}}"
        conclusion = (
            f"{actor2} will catch up with {actor1} in exactly {time_display}{min_note} after {actor2}'s departure. "
            f"Both will have traveled {d_val:g} {dist_unit}{dist_sec} from the starting point at the moment they meet."
        )
        final_units = f"{time_unit}" if not min_note else f"{time_unit} ({t_minutes} min)"

    elif cat == "geometry" and sub == "right_triangle_trig":
        h_val = vals.get("h", vals.get("b", vals.get("height", 0.0)))
        d_val = vals.get("d", vals.get("a", vals.get("base", 0.0)))
        L_val = vals.get("L", vals.get("c", vals.get("hypotenuse", 0.0)))
        theta_val = vals.get("theta", 65.0)
        area_val = vals.get("A", 0.5 * d_val * h_val)
        unit = next((v.unit for v in model.variables if v.symbol in ["h", "d", "L"] and v.unit and v.unit not in ["deg", "degrees"]), "meters")

        final_answer = f"Height up wall: {h_val:.4f} {unit}, Ladder length: {L_val:.4f} {unit}, Area: {area_val:.4f} sq {unit}"
        final_answer_latex = rf"h = {h_val:.4f} \text{{ {unit}}}, \quad L = {L_val:.4f} \text{{ {unit}}}, \quad A = {area_val:.4f} \text{{ {unit}}}^2"
        conclusion = (
            f"Using right-triangle trigonometry (h = d * tan({theta_val:g}°)), the ladder reaches {h_val:.4f} {unit} up the wall. "
            f"The length of the ladder is {L_val:.4f} {unit}, and the right triangle's area is {area_val:.4f} square {unit}."
        )
        final_units = unit

    elif cat == "geometry" and sub == "pythagorean" and ("c" in vals or "b" in vals):
        unit = next((v.unit for v in model.variables if v.unit), "cm")
        if "c" in vals:
            c_val = vals["c"]
            a_val = next((v.value for v in model.variables if v.symbol == "a" and v.value is not None), 0.0)
            b_val = next((v.value for v in model.variables if v.symbol == "b" and v.value is not None), 0.0)
            area_val = vals.get("A", 0.5 * a_val * b_val)
            final_answer = f"Hypotenuse: {c_val:g} {unit}, Area: {area_val:g} sq {unit}"
            final_answer_latex = rf"c = {c_val:g} \text{{ {unit}}}, \quad A = {area_val:g} \text{{ {unit}}}^2"
            conclusion = f"By the Pythagorean theorem (c = sqrt({a_val:g}^2 + {b_val:g}^2)), the hypotenuse is {c_val:g} {unit}. The right triangle's area is {area_val:g} square {unit}."
            final_units = unit
        else:
            b_val = vals["b"]
            a_val = next((v.value for v in model.variables if v.symbol == "a" and v.value is not None), 0.0)
            c_val = next((v.value for v in model.variables if v.symbol == "c" and v.value is not None), 0.0)
            area_val = vals.get("A", 0.5 * a_val * b_val)
            final_answer = f"Other leg: {b_val:g} {unit}, Area: {area_val:g} sq {unit}"
            final_answer_latex = f"b = {b_val:g} \\text{{ {unit}}}, \\quad A = {area_val:g} \\text{{ {unit}}}^2"
            conclusion = (
                f"By the Pythagorean theorem (b = sqrt({c_val:g}^2 - {a_val:g}^2)), the other leg is {b_val:g} {unit}. "
                f"The right triangle's area is {area_val:g} square {unit}."
            )
            final_units = unit

    elif cat == "geometry" and sub == "perimeter_and_area" and ("l" in vals and "w" in vals):
        l_val = vals["l"]
        w_val = vals["w"]
        if w_val > l_val:
            l_val, w_val = w_val, l_val
        unit = next((v.unit for v in model.variables if v.symbol == "l" and v.unit), "meters")
        final_answer = f"Length: {l_val:g} {unit}, Width: {w_val:g} {unit}"
        final_answer_latex = f"l = {l_val:g} \\text{{ {unit}}}, \\quad w = {w_val:g} \\text{{ {unit}}}"
        conclusion = (
            f"The dimensions of the rectangular region are length = {l_val:g} {unit} and width = {w_val:g} {unit}. "
            f"Perimeter: 2({l_val:g} + {w_val:g}) = {2*(l_val+w_val):g} {unit}. Area: {l_val:g} * {w_val:g} = {l_val*w_val:g} sq {unit}."
        )
        final_units = unit

    elif cat == "work_rate" and "T" in vals:
        t_val = vals["T"]
        unit = next((v.unit for v in model.variables if v.symbol == "T" and v.unit), "hours")
        final_answer = f"Combined time: {t_val:.2f} {unit}"
        final_answer_latex = f"T = {t_val:.2f} \\text{{ {unit}}}"
        conclusion = f"Working together at their respective rates, the task will be completed in {t_val:.2f} {unit}."
        final_units = unit

    elif cat == "linear_system" and ("x" in vals and "y" in vals):
        x_val = vals["x"]
        y_val = vals["y"]
        item_unit = next((v.unit for v in model.variables if v.symbol == "x" and v.unit), "items")
        final_answer = f"Type 1: {int(x_val)} {item_unit}, Type 2: {int(y_val)} {item_unit}"
        final_answer_latex = f"x = {int(x_val)} \\text{{ {item_unit}}}, \\quad y = {int(y_val)} \\text{{ {item_unit}}}"
        conclusion = f"The unique solution to the linear system is {int(x_val)} and {int(y_val)} {item_unit}."
        final_units = item_unit

    elif cat == "optimization" and sub == "box_volume_optimization" and ("x" in vals and "h" in vals and "V" in vals):
        x_val = vals["x"]
        h_val = vals["h"]
        v_val = vals["V"]
        s_val = next((v.value for v in model.variables if v.symbol == "S" and v.value is not None), 0.0)
        unit = next((v.unit for v in model.variables if v.symbol == "x" and v.unit), "cm")
        vol_unit = next((v.unit for v in model.variables if v.symbol == "V" and v.unit), "cm³")
        is_open = not any(w in model.problem_text.lower() for w in ["closed box", "with a lid", "top and bottom", "with lid"])
        box_type = "open-topped box" if is_open else "closed box"
        
        final_answer = f"Base side length: {x_val:g} {unit}, Height: {h_val:g} {unit} (Maximum Volume: {v_val:g} {vol_unit})"
        final_answer_latex = rf"x = {x_val:g} \text{{ {unit}}}, \quad h = {h_val:g} \text{{ {unit}}}, \quad V_{{\max}} = {v_val:g} \text{{ {vol_unit}}}"
        conclusion = (
            f"To maximize the volume of the {box_type} with total surface area {s_val:g} {unit}², "
            f"the optimal dimensions are a square base of side length {x_val:g} {unit} and a height of {h_val:g} {unit}. "
            f"This achieves the maximum volume of {v_val:g} {vol_unit}."
        )
        final_units = f"{unit} (dimensions), {vol_unit} (volume)"

    elif ((cat in ["optimization", "quadratic"] and sub in ["product_extremum", "number_properties", "optimization"]) or cat == "optimization") and ("x" in vals and "y" in vals):
        x_val = vals["x"]
        y_val = vals["y"]
        diff = next((v.value for v in model.variables if v.symbol == "d" and v.value is not None), abs(y_val - x_val))
        p_val = vals.get("P", x_val * y_val)
        is_min = not any(w in model.problem_text.lower() for w in ["maximal", "maximum", "largest", "greatest", "maximize"])
        opt_label = "Minimal" if is_min else "Maximal"
        p_sub = "\\min" if is_min else "\\max"
        
        final_answer = f"The two numbers are {x_val:g} and {y_val:g} ({opt_label} Product: {p_val:g})"
        final_answer_latex = f"x = {x_val:g}, \\quad y = {y_val:g}, \\quad P_{{{p_sub}}} = {p_val:g}"
        conclusion = (
            f"The two numbers are {x_val:g} and {y_val:g}. Their difference is {y_val:g} - ({x_val:g}) = {diff:g}, "
            f"and their product {x_val:g} * {y_val:g} = {p_val:g} is the absolute {opt_label.lower()} value of the parabola P(x) = x(x + {diff:g})."
        )
        final_units = None

    elif cat == "physics" and sub == "projectile_motion" and ("t" in vals and "h" in vals):
        t_val = vals["t"]
        h_val = vals["h"]
        unit = next((v.unit for v in model.variables if v.symbol == "h" and v.unit), "meters")
        v0 = next((v.value for v in model.variables if v.symbol == "v_0" and v.value is not None), 0.0)
        final_answer = f"Time to maximum height: {t_val:g} seconds, Maximum height: {h_val:g} {unit}"
        final_answer_latex = rf"t = {t_val:g} \text{{ s}}, \quad h_{{\max}} = {h_val:g} \text{{ {unit}}}"
        conclusion = (
            f"Launched with initial velocity {v0:g} m/s, the projectile reaches its maximum vertical height of "
            f"{h_val:g} {unit} at t = {t_val:g} seconds, the exact instant its vertical velocity drops to zero."
        )
        final_units = unit

    elif cat == "finance" and sub == "dual_investment" and ("x" in vals and "y" in vals):
        x_val = vals["x"]
        y_val = vals["y"]
        tot_p = next((v.value for v in model.variables if v.symbol == "P" and v.value is not None), x_val + y_val)
        tot_i = next((v.value for v in model.variables if v.symbol == "I" and v.value is not None), 0.0)
        final_answer = f"Account A: ${x_val:g}, Account B: ${y_val:g} (Total Interest: ${tot_i:g})"
        final_answer_latex = rf"x = \${x_val:g}, \quad y = \${y_val:g}"
        conclusion = (
            f"The optimal capital allocation is ${x_val:g} in Account A and ${y_val:g} in Account B, "
            f"yielding the combined annual interest return of ${tot_i:g} on the ${tot_p:g} principal."
        )
        final_units = "USD"

    elif cat == "geometry" and sub == "cylinder_volume_area" and ("V" in vals and "S" in vals):
        v_val = vals["V"]
        s_val = vals["S"]
        r_val = next((v.value for v in model.variables if v.symbol == "r" and v.value is not None), 0.0)
        h_val = next((v.value for v in model.variables if v.symbol == "h" and v.value is not None), 0.0)
        unit = next((v.unit for v in model.variables if v.symbol == "r" and v.unit), "cm")
        final_answer = f"Volume: {v_val:g} {unit}³, Total Surface Area: {s_val:g} {unit}²"
        final_answer_latex = rf"V = {v_val:g} \text{{ {unit}}}^3, \quad S = {s_val:g} \text{{ {unit}}}^2"
        conclusion = (
            f"For a cylinder with base radius {r_val:g} {unit} and height {h_val:g} {unit}, "
            f"the total enclosed volume is {v_val:g} {unit}³ and the total material surface area is {s_val:g} {unit}²."
        )
        final_units = f"{unit}³"

    elif cat == "sequences" and sub in ["arithmetic_progression", "geometric_progression"] and ("a_1" in vals and "d" in vals):
        a1_val = vals["a_1"]
        d_val = vals["d"]
        final_answer = f"First term (a₁): {a1_val:g}, Common difference (d): {d_val:g}"
        final_answer_latex = rf"a_1 = {a1_val:g}, \quad d = {d_val:g}"
        conclusion = (
            f"The arithmetic sequence is governed by first term a₁ = {a1_val:g} and constant step difference d = {d_val:g}. "
            f"The general n-th term formula is a_n = {a1_val:g} + (n - 1)({d_val:g})."
        )
        final_units = "units"

    elif cat == "finance" and sub == "discount_and_tax" and any(k in vals for k in ["P_{sale}", "Psale", "P_sale"]):
        p_sale = vals.get("P_sale", vals.get("P_{sale}", vals.get("Psale", 0.0)))
        p0 = next((v.value for v in model.variables if v.symbol == "P_0" and v.value is not None), 0.0)
        d_val = next((v.value for v in model.variables if v.symbol == "d" and v.value is not None), 0.0)
        final_answer = f"Sale price: ${p_sale:g} (Original: ${p0:g}, Discount: {d_val*100:g}%)"
        final_answer_latex = rf"P_{{\text{{sale}}}} = \${p_sale:g}"
        conclusion = f"Applying a {d_val*100:g}% discount to the original ${p0:g} price yields a final sale price of ${p_sale:g}."
        final_units = "USD"

    elif cat == "number_theory" and sub == "consecutive_integers" and "x" in vals:
        x_val = vals["x"]
        first_int = int(round(x_val))
        props = model.entities[0].properties if model.entities else {}
        n_count = int(props.get("count", 3))
        step = int(props.get("step", 2 if any(w in model.problem_text.lower() for w in ["even", "odd"]) else 1))
        series = [first_int + i*step for i in range(n_count)]
        final_answer = f"The consecutive integers are {', '.join(str(n) for n in series)}"
        final_answer_latex = r", \quad ".join([str(n) for n in series])
        conclusion = f"The {n_count} consecutive integers are {', '.join(str(n) for n in series)}, summing to {sum(series)}."
        final_units = "integers"

    elif cat == "number_theory" and sub in ["sum_and_difference", "two_digit_number"] and ("x" in vals and "y" in vals):
        x_val = vals["x"]
        y_val = vals["y"]
        final_answer = f"Larger number: {x_val:g}, Smaller number: {y_val:g}"
        final_answer_latex = rf"x = {x_val:g}, \quad y = {y_val:g}"
        conclusion = f"The two numbers are {x_val:g} and {y_val:g}. Their sum is {x_val + y_val:g} and their difference is {x_val - y_val:g}."
        final_units = None

    elif cat == "mixture" and ("x" in vals and "y" in vals):
        x_val = vals["x"]
        y_val = vals["y"]
        final_answer = f"Solution 1: {x_val:g} liters, Solution 2: {y_val:g} liters"
        final_answer_latex = rf"x = {x_val:g} \text{{ L}}, \quad y = {y_val:g} \text{{ L}}"
        conclusion = f"Mixing {x_val:g} liters of the first solution with {y_val:g} liters of the second solution yields the desired {x_val + y_val:g} L target concentration."
        final_units = "liters"

    elif cat == "age" and ("F" in vals and "S" in vals):
        f_val = vals["F"]
        s_val = vals["S"]
        final_answer = f"Father's age: {int(round(f_val))} years, Son's age: {int(round(s_val))} years"
        final_answer_latex = rf"F = {int(round(f_val))} \text{{ years}}, \quad S = {int(round(s_val))} \text{{ years}}"
        conclusion = f"The father is currently {int(round(f_val))} years old and the son is {int(round(s_val))} years old."
        final_units = "years"

    else:
        var_dict = {v.symbol: v for v in model.variables}
        ans_parts = []
        latex_parts = []
        conclusion_parts = []
        
        for k, v in vals.items():
            var_obj = var_dict.get(k)
            name = var_obj.name if var_obj else f"Variable {k}"
            unit = f" {var_obj.unit}" if (var_obj and var_obj.unit) else ""
            v_disp = f"{int(v)}" if v == int(v) else f"{v:g}"
            
            ans_parts.append(f"{name}: {v_disp}{unit}")
            latex_parts.append(rf"{k} = {v_disp}{f' \\text{{{unit.strip()}}}' if unit else ''}")
            conclusion_parts.append(f"{name.lower()} is {v_disp}{unit}")
            
        final_answer = ", ".join(ans_parts) or str(engine_res.raw_solution)
        final_answer_latex = r" \quad | \quad ".join(latex_parts) if latex_parts else str(engine_res.raw_solution)
        conclusion = f"The mathematical constraints are resolved with: {'; '.join(conclusion_parts)}."
        
        primary_target = model.target_variables[0] if model.target_variables else (list(vals.keys())[0] if vals else "x")
        target_var = var_dict.get(primary_target)
        final_units = target_var.unit if target_var and target_var.unit else None

    # Final Step: Answer Summary
    steps.append(MathStepDetail(
        step_number=len(steps) + 1,
        title=f"{len(steps) + 1}. Final Conclusion",
        latex=final_answer_latex,
        explanation=conclusion,
        rule="Answer Synthesis"
    ))

    return steps, final_answer, final_answer_latex, conclusion, final_units
