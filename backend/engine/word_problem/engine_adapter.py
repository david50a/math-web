import sys
import os
import re
import math
from typing import Dict, Any, List, Tuple
from .models import MathematicalModel, EngineExecutionResult, MathStepDetail

# Ensure engine path is available
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

import algebra
import geometry
import sympy as sp
from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application

def _parse_algebra_solution_to_floats(raw_solution_str: str) -> List[float]:
    """
    Parses algebra raw solutions which may be in LaTeX or SymPy format, e.g.:
    't = \\frac{3}{2}', 'x = 4', 'w = 12, \\quad w = 15', or 'x = -\\frac{5}{2}'
    and converts them to exact floating point values.
    """
    parts = re.split(r'\\quad|,', str(raw_solution_str))
    vals = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if '=' in part:
            rhs = part.split('=', 1)[1].strip()
        else:
            rhs = part
        
        # Replace LaTeX fractions \frac{num}{den} -> ((num)/(den))
        converted = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'((\1)/(\2))', rhs)
        converted = re.sub(r'\\sqrt\{([^{}]+)\}', r'((\1)**0.5)', converted)
        converted = converted.replace('^', '**').replace('{', '(').replace('}', ')')
        converted = converted.replace(r'\cdot', '*').replace(r'\times', '*')
        
        try:
            expr = sp.sympify(converted)
            num = float(expr.evalf())
            vals.append(num)
        except Exception:
            for n in re.findall(r'[-+]?\d*\.?\d+', converted):
                try:
                    vals.append(float(n))
                except ValueError:
                    pass
    return vals

def execute_math_engine(math_model: MathematicalModel) -> EngineExecutionResult:
    """
    Executes Stage 6: YOUR MATH ENGINE.
    Dispatches to your backend math engines (algebra, geometry, etc.), captures
    analytical solutions and step-by-step transformation steps.
    """
    spec = math_model.engine_call_spec
    module_name = spec.get("module", "algebra")
    func_name = spec.get("function", "solve_algebra_pure")
    
    solution_values: Dict[str, float] = {}
    intermediate_steps: List[MathStepDetail] = []
    raw_solution = None
    success = False
    error_message = None

    try:
        if module_name == "algebra" and func_name == "solve_algebra_pure":
            eq = spec.get("equation", math_model.primary_equation)
            var_name = spec.get("variable", "x")
            
            # Call your algebra pure engine!
            raw_solution, steps = algebra.solve_algebra_pure(eq, allow_complex=False)
            
            # Parse step objects from MathStep
            step_idx = 1
            for st in steps:
                latex_val = getattr(st, 'latex', '') or getattr(st, 'description', '')
                desc_val = getattr(st, 'description', '') or getattr(st, 'rule', 'Algebraic simplification')
                rule_val = getattr(st, 'rule', None)
                intermediate_steps.append(MathStepDetail(
                    step_number=step_idx,
                    title=f"Step {step_idx}: Algebraic Transformation",
                    latex=latex_val,
                    explanation=desc_val,
                    rule=rule_val
                ))
                step_idx += 1
                
            # Extract numerical values from raw_solution (e.g., "t = \frac{3}{2}", "x = 4", or "w = 12, \quad w = 15")
            float_vals = _parse_algebra_solution_to_floats(str(raw_solution))
                    
            if float_vals:
                allow_neg = spec.get("allow_negative", False)
                if allow_neg:
                    primary_val = float_vals[0]
                else:
                    pos_vals = [f for f in float_vals if f > 0]
                    primary_val = pos_vals[0] if pos_vals else float_vals[0]
                solution_values[var_name] = primary_val
                
                # Check derived variables
                derived = spec.get("derived_vars", {})
                for d_var, expr in derived.items():
                    try:
                        # Safe evaluate derived expression with variable value
                        eval_scope = {var_name: primary_val}
                        # Replace variable occurrences
                        derived_num = eval(expr, {"__builtins__": {}}, eval_scope)
                        solution_values[d_var] = float(derived_num)
                    except Exception as ex:
                        print(f"Derived eval error for {d_var}: {ex}")

            success = True

        elif module_name == "calculus" and func_name == "optimize_box_volume":
            S = float(spec["surface_area"])
            is_open = bool(spec.get("is_open_topped", True))
            
            base_coeff = 1 if is_open else 2
            side_coeff = 3 if is_open else 6
            div_factor = 3.0 if is_open else 6.0
            
            opt_x = (S / div_factor)**0.5
            opt_h = (S - base_coeff * (opt_x**2)) / (4.0 * opt_x)
            opt_V = (opt_x**2) * opt_h
            d2_val = -(side_coeff / 2.0) * opt_x
            
            solution_values["x"] = round(opt_x, 4)
            solution_values["h"] = round(opt_h, 4)
            solution_values["V"] = round(opt_V, 4)
            solution_values["S"] = round(S, 4)
            
            surface_eq_latex = f"x^2 + 4xh = {S:g}" if is_open else f"2x^2 + 4xh = {S:g}"
            intermediate_steps.append(MathStepDetail(
                step_number=1,
                title="1. Formulate Surface Area Constraint",
                latex=surface_eq_latex,
                explanation=f"The material constitutes the {'open base (x²) and 4 side faces (4xh)' if is_open else 'top and bottom bases (2x²) and 4 side faces (4xh)'}, limited to {S:g} cm².",
                rule="Geometric Surface Area Model"
            ))
            
            h_iso_latex = rf"h = \frac{{{S:g} - {'' if is_open else '2'}x^2}}{{4x}}"
            intermediate_steps.append(MathStepDetail(
                step_number=2,
                title="2. Isolate Height h in Terms of Base Side x",
                latex=h_iso_latex,
                explanation="Rearrange the surface area constraint to express height h as a single-variable rational function of x.",
                rule="Algebraic Substitution"
            ))
            
            v_simp_latex = rf"V(x) = {S/4:g}x - {0.25 if is_open else 0.5:g}x^3"
            intermediate_steps.append(MathStepDetail(
                step_number=3,
                title="3. Construct the Objective Volume Function",
                latex=rf"V(x) = x^2 \cdot \left({h_iso_latex.split('=')[1].strip()}\right) = {v_simp_latex}",
                explanation="Multiply base area x² by height h(x) to yield a single-variable cubic objective polynomial for volume V(x).",
                rule="Objective Formulation"
            ))
            
            deriv_latex = rf"\frac{{dV}}{{dx}} = {S/4:g} - {0.75 if is_open else 1.5:g}x^2 = \frac{{{S:g} - {side_coeff}x^2}}{{4}}"
            intermediate_steps.append(MathStepDetail(
                step_number=4,
                title="4. Differentiate and Solve for Critical Points",
                latex=rf"{deriv_latex} = 0 \implies x = \sqrt{{\frac{{{S:g}}}{{{side_coeff}}}}} = {opt_x:g} \text{{ cm}}",
                explanation=f"Setting the first derivative dV/dx = 0 locates the stationary critical point. Discarding negative roots (x > 0) yields x = {opt_x:g} cm.",
                rule="Calculus First Derivative Test"
            ))
            
            h_eval_latex = rf"h = \frac{{{S:g} - {base_coeff}({opt_x:g}^2)}}{{4({opt_x:g})}} = {opt_h:g} \text{{ cm}}"
            v_eval_latex = rf"V = x^2 h = ({opt_x:g})^2 \cdot ({opt_h:g}) = {opt_V:g} \text{{ cm}}^3"
            intermediate_steps.append(MathStepDetail(
                step_number=5,
                title="5. Calculate Height and Maximum Volume",
                latex=rf"{h_eval_latex}, \quad {v_eval_latex}",
                explanation=f"Substitute x = {opt_x:g} cm back to compute the optimal height h = {opt_h:g} cm and maximum volume V = {opt_V:g} cm³.",
                rule="Geometric Evaluation"
            ))
            
            second_deriv_latex = rf"\frac{{d^2V}}{{dx^2}} = -{side_coeff/2:g}x \implies \left.\frac{{d^2V}}{{dx^2}}\right|_{{x={opt_x:g}}} = {d2_val:g} < 0"
            intermediate_steps.append(MathStepDetail(
                step_number=6,
                title="6. Verify Maximum via Second Derivative Test",
                latex=rf"{second_deriv_latex} \implies \text{{Strict Global Maximum}}",
                explanation=f"Because d²V/dx² = {d2_val:g} < 0, the volume curve is strictly concave down, proving conclusively that (x = {opt_x:g}, h = {opt_h:g}) achieves the absolute maximum volume.",
                rule="Second Derivative Test"
            ))
            
            raw_solution = f"x = {opt_x:g} cm, h = {opt_h:g} cm, V = {opt_V:g} cm³"
            success = True

        elif module_name == "geometry" and func_name in ["solve_right_triangle_trig", "right_triangle_trig"]:
            kwargs = spec.get("kwargs", {})
            res_dict, steps = geometry.solve_right_triangle_trig(**kwargs)
            for k, v in res_dict.items():
                solution_values[k] = float(v)
            raw_solution = f"Height h = {res_dict['height']:.4f}, Ladder L = {res_dict['hypotenuse']:.4f}, Area = {res_dict['area']:.4f}"

            step_idx = 1
            for st in steps:
                intermediate_steps.append(MathStepDetail(
                    step_number=step_idx,
                    title=f"Step {step_idx}: Trigonometric Derivation",
                    latex=getattr(st, 'latex', '') or getattr(st, 'description', ''),
                    explanation=getattr(st, 'description', '') or "Trigonometric calculation",
                    rule=getattr(st, 'rule', 'Right Triangle Trigonometry')
                ))
                step_idx += 1

            success = True

        elif module_name == "geometry" and func_name == "pythagorean":
            kwargs = spec.get("kwargs", {})
            a = kwargs.get("a")
            b = kwargs.get("b")
            c = kwargs.get("c")
            
            # Call your geometry engine!
            raw_val, steps = geometry.pythagorean(a=a, b=b, c=c)
            raw_solution = raw_val
            
            target_var = "b" if b is None else ("c" if c is None else "a")
            solution_values[target_var] = float(raw_val)
            
            step_idx = 1
            for st in steps:
                intermediate_steps.append(MathStepDetail(
                    step_number=step_idx,
                    title=f"Step {step_idx}: Geometric Derivation",
                    latex=getattr(st, 'latex', '') or getattr(st, 'description', ''),
                    explanation=getattr(st, 'description', '') or "Geometric calculation",
                    rule=getattr(st, 'rule', 'Pythagorean Theorem')
                ))
                step_idx += 1
                
            # Derived vars (like Area)
            derived = spec.get("derived_vars", {})
            for d_var, expr in derived.items():
                try:
                    eval_scope = {"a": a, "b": b, "c": c}
                    eval_scope = {k: v for k, v in eval_scope.items() if v is not None}
                    eval_scope[target_var] = float(raw_val)
                    val_calc = eval(expr, {"__builtins__": {}}, eval_scope)
                    solution_values[d_var] = float(val_calc)
                except Exception as ex:
                    print(f"Geometry derived error: {ex}")
                    
            success = True

        elif module_name == "calculus" and func_name == "optimize_function":
            obj_func_str = spec.get("objective_function", "x**2")
            var_name = spec.get("variable", "x")
            is_min = spec.get("is_min", True)

            x_sym = sp.Symbol(var_name, real=True)
            f_clean = obj_func_str.replace("^", "**")
            f_sym = sp.sympify(f_clean, locals={var_name: x_sym})

            intermediate_steps.append(
                MathStepDetail(
                    step_number=1,
                    title="1. Formulate Objective Function",
                    latex=rf"f({var_name}) = {sp.latex(f_sym)}",
                    explanation="Express the objective quantity as a function of the single optimization variable.",
                    rule="Objective Formulation",
                )
            )

            # 1st Derivative
            df_sym = sp.diff(f_sym, x_sym)
            intermediate_steps.append(
                MathStepDetail(
                    step_number=2,
                    title="2. Differentiate Objective Function",
                    latex=rf"\frac{{df}}{{d{var_name}}} = {sp.latex(df_sym)}",
                    explanation=f"Compute the first derivative with respect to {var_name} to locate stationary points.",
                    rule="First Derivative",
                )
            )

            # Find and filter real critical points
            crit_pts = sp.solve(sp.Eq(df_sym, 0), x_sym)
            real_crit = []
            for pt in crit_pts:
                val = pt.evalf()
                if val.is_real or abs(sp.im(val)) < 1e-12:
                    real_crit.append(pt)

            if not real_crit:
                intermediate_steps.append(
                    MathStepDetail(
                        step_number=3,
                        title="3. Stationary Points",
                        latex=rf"\frac{{df}}{{d{var_name}}} = 0 \implies \emptyset",
                        explanation=f"No real stationary critical points found for {var_name}.",
                        rule="Stationary Condition",
                    )
                )
                success = False
                return

            # Select optimal point according to is_min
            eval_pts = [(pt, float(f_sym.subs(x_sym, pt).evalf())) for pt in real_crit]
            if is_min:
                best_pt, opt_f = min(eval_pts, key=lambda item: item[1])
            else:
                best_pt, opt_f = max(eval_pts, key=lambda item: item[1])

            opt_x = float(best_pt.evalf())
            crit_latex = sp.latex(best_pt)

            intermediate_steps.append(
                MathStepDetail(
                    step_number=3,
                    title="3. Solve for Stationary Critical Points",
                    latex=rf"\frac{{df}}{{d{var_name}}} = 0 \implies {var_name}^* = {crit_latex}",
                    explanation=f"Stationary critical point selected to {'minimize' if is_min else 'maximize'} the objective.",
                    rule="Stationary Condition",
                )
            )

            # 2nd Derivative Test
            d2f_sym = sp.diff(df_sym, x_sym)
            d2_val = float(d2f_sym.subs(x_sym, best_pt).evalf())

            if d2_val > 0:
                concavity = "Local Minimum (Concave Up)"
                test_latex = rf"{d2_val:g} > 0 \implies \text{{{concavity}}}"
            elif d2_val < 0:
                concavity = "Local Maximum (Concave Down)"
                test_latex = rf"{d2_val:g} < 0 \implies \text{{{concavity}}}"
            else:
                concavity = "Inconclusive (Inflection or Higher Order)"
                test_latex = rf"{d2_val:g} = 0 \implies \text{{{concavity}}}"

            intermediate_steps.append(
                MathStepDetail(
                    step_number=4,
                    title="4. Second Derivative Test & Verification",
                    latex=rf"\left.\frac{{d^2f}}{{d{var_name}^2}}\right|_{{{var_name}={opt_x:g}}} = {test_latex}",
                    explanation=f"Second derivative d²f/d{var_name}² = {d2_val:g} indicates {concavity.lower()}.",
                    rule="Second Derivative Test",
                )
            )

            solution_values[var_name] = round(opt_x, 4)
            solution_values["f_opt"] = round(opt_f, 4)
            raw_solution = f"{var_name} = {opt_x:g}, f({var_name}) = {opt_f:g}"
            success = True

        elif module_name == "algebra" and func_name == "solve_universal_system":
            eq_strs = spec.get("equations", math_model.equations)
            unknowns = [str(u) for u in spec.get("unknowns", math_model.unknowns)]
            latex_eqs = spec.get("latex_equations", eq_strs)
            
            # Step 1: Write down system of equations
            intermediate_steps.append(MathStepDetail(
                step_number=1,
                title="1. Formulate System of Equations",
                latex=r" \quad \text{and} \quad ".join(latex_eqs),
                explanation="Express the problem constraints as a formal mathematical system.",
                rule="System Formulation"
            ))
            
            sym_map = {str(name): sp.Symbol(str(name), real=True) for name in unknowns}
            sp_eqs = []
            transformations = standard_transformations + (implicit_multiplication_application,)
            
            for eq_s in eq_strs:
                eq_s_clean = eq_s.strip().replace('^', '**').replace(r'\cdot', '*').replace(r'\times', '*').replace('{', '(').replace('}', ')')
                if "==" in eq_s_clean:
                    lhs_s, rhs_s = eq_s_clean.split("==", 1)
                elif "=" in eq_s_clean:
                    lhs_s, rhs_s = eq_s_clean.split("=", 1)
                else:
                    lhs_s, rhs_s = eq_s_clean, "0"
                try:
                    lhs_sym = parse_expr(lhs_s, local_dict=sym_map, transformations=transformations)
                    rhs_sym = parse_expr(rhs_s, local_dict=sym_map, transformations=transformations)
                    sp_eqs.append(sp.Eq(lhs_sym, rhs_sym))
                except Exception:
                    try:
                        lhs_sym = sp.sympify(lhs_s, locals=sym_map)
                        rhs_sym = sp.sympify(rhs_s, locals=sym_map)
                        sp_eqs.append(sp.Eq(lhs_sym, rhs_sym))
                    except Exception as ex:
                        print(f"SymPy parse warning for {eq_s}: {ex}")
                
            # Free symbols in equations
            all_free = set()
            for eq in sp_eqs:
                all_free.update(eq.free_symbols)
            for s in all_free:
                s_name = str(s)
                if s_name not in sym_map:
                    sym_map[s_name] = s
                    if s_name not in unknowns:
                        unknowns.append(s_name)
                        
            unk_syms = [sym_map[name] for name in unknowns if name in sym_map]
            
            # Solve using SymPy
            raw_sols = sp.solve(sp_eqs, unk_syms, dict=True)
            
            if not raw_sols and len(unk_syms) == 1 and sp_eqs:
                raw_sols = sp.solve(sp_eqs[0], unk_syms[0], dict=True)
                
            if raw_sols:
                # Filter for real candidates
                real_candidates = []
                for sol in raw_sols:
                    try:
                        if all(sol[s].is_real for s in sol if hasattr(sol[s], 'is_real')):
                            real_candidates.append(sol)
                    except Exception:
                        pass

                candidates_to_use = real_candidates if real_candidates else raw_sols
                pos_candidates = []
                for sol in candidates_to_use:
                    try:
                        if all(float(sol[s].evalf() if hasattr(sol[s], 'evalf') else sol[s]) >= 0 for s in sol):
                            pos_candidates.append(sol)
                    except Exception:
                        pass

                chosen_sol = pos_candidates[0] if pos_candidates else candidates_to_use[0]
                        
                for s, val in chosen_sol.items():
                    try:
                        num_f = float(val.evalf() if hasattr(val, 'evalf') else val)
                        solution_values[str(s)] = round(num_f, 4) if abs(num_f - round(num_f)) > 1e-4 else float(round(num_f))
                    except Exception:
                        pass

                # Compute derived variables if specified
                derived = spec.get("derived_vars", {})
                for d_var, expr_str in derived.items():
                    try:
                        eval_scope = {k: v for k, v in solution_values.items()}
                        clean_expr = expr_str.replace('^', '**')
                        val_calc = eval(clean_expr, {"__builtins__": {}, "math": math}, eval_scope)
                        solution_values[d_var] = round(float(val_calc), 4)
                    except Exception as ex:
                        print(f"Universal derived eval error for {d_var}: {ex}")
                        
                # Intermediate steps for substitution / reduction if 2+ equations
                if len(sp_eqs) >= 2 and len(unk_syms) >= 2:
                    v1, v2 = unk_syms[0], unk_syms[1]
                    try:
                        iso_v1 = sp.solve(sp_eqs[0], v1)
                        if iso_v1:
                            intermediate_steps.append(MathStepDetail(
                                step_number=2,
                                title=f"2. Isolate Variable {v1}",
                                latex=f"{v1} = {sp.latex(iso_v1[0])}",
                                explanation=f"Rearrange Equation 1 to isolate ${v1}$ in terms of the remaining unknowns.",
                                rule="Algebraic Isolation"
                            ))
                            subbed_eq = sp_eqs[1].subs(v1, iso_v1[0])
                            intermediate_steps.append(MathStepDetail(
                                step_number=3,
                                title=f"3. Substitute into Remaining Equation",
                                latex=f"{sp.latex(subbed_eq.lhs)} = {sp.latex(subbed_eq.rhs)}",
                                explanation=f"Substitute the expression for ${v1}$ to reduce the system to a single variable equation.",
                                rule="Substitution Method"
                            ))
                    except Exception:
                        pass

                step_num = len(intermediate_steps) + 1
                sol_latex_items = [f"{k} = {v:g}" for k, v in solution_values.items()]
                intermediate_steps.append(MathStepDetail(
                    step_number=step_num,
                    title=f"{step_num}. Analytical System Resolution",
                    latex=r" \quad | \quad ".join(sol_latex_items),
                    explanation=f"Simultaneous solution of the constraints yields the unique algebraic values.",
                    rule="System Solution"
                ))
                
                raw_solution = ", ".join(sol_latex_items)
                success = True
            else:
                raw_solution = "No analytical solution found"
                success = False
                error_message = "SymPy could not find a consistent solution for the constraints."

        else:
            # Fallback evaluation
            eq = math_model.primary_equation
            raw_solution, steps = algebra.solve_algebra_pure(eq)
            success = True

    except Exception as e:
        success = False
        error_message = str(e)
        print(f"Error during math engine execution: {e}")

    return EngineExecutionResult(
        raw_solution=str(raw_solution),
        solution_values=solution_values,
        intermediate_steps=intermediate_steps,
        engine_name=f"{module_name}.{func_name}",
        success=success,
        error_message=error_message
    )
