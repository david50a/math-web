import math
import sympy as sp
from typing import List, Dict, Any, Optional, Tuple
from .state import ReasoningState, MathStepRecord
from ..layer3_math_model.constraint_system import MathConstraint

class Operation:
    """
    Abstract Base Class for Generic Mathematical Operations.
    Operations do not know whether the problem involves cars, trains, or ladders;
    they operate purely on mathematical constraints and variables.
    """
    name: str = "base_operation"
    difficulty_score: float = 1.0  # 1.0 (elementary) to 5.0 (advanced)

    def applicable(self, state: ReasoningState) -> bool:
        raise NotImplementedError

    def execute(self, state: ReasoningState) -> ReasoningState:
        raise NotImplementedError

    def cost(self, state: ReasoningState) -> float:
        """Intrinsic computational and pedagogical cost of this operation."""
        return self.difficulty_score


class SubstitutionOperation(Operation):
    """
    Substitutes known values into constraints containing those variables.
    """
    name = "substitution"
    difficulty_score = 1.0

    def applicable(self, state: ReasoningState) -> bool:
        # Check if any known variable has not yet been substituted into constraints
        knowns = state.solved_values.copy()
        for sym, var in state.system.variables.items():
            if var.is_known and sym not in knowns:
                knowns[sym] = var.value

        for c in state.system.constraints:
            for sym, val in knowns.items():
                if sym in c.involved_variables:
                    return True
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        knowns = new_state.solved_values.copy()
        for sym, var in new_state.system.variables.items():
            if var.is_known and sym not in knowns:
                knowns[sym] = var.value

        substituted_any = False
        new_constraints = []

        for c in new_state.system.constraints:
            subs_dict = {}
            for sym, val in knowns.items():
                if sym in c.involved_variables:
                    subs_dict[sp.Symbol(sym)] = val

            if subs_dict:
                new_lhs = c.lhs_expr.subs(subs_dict) if c.lhs_expr is not None else None
                new_rhs = c.rhs_expr.subs(subs_dict) if c.rhs_expr is not None else None
                
                # Check remaining variables
                rem_vars = [str(s) for s in ((new_lhs.free_symbols if new_lhs else set()) | 
                                             (new_rhs.free_symbols if new_rhs else set()))]

                new_c = MathConstraint(
                    id=f"{c.id}_sub",
                    raw_equation=f"{new_lhs} = {new_rhs}",
                    lhs_expr=new_lhs,
                    rhs_expr=new_rhs,
                    latex=f"{sp.latex(new_lhs)} = {sp.latex(new_rhs)}",
                    description=f"Substitute known values: {', '.join(f'{k}={v}' for k, v in subs_dict.items())}",
                    involved_variables=rem_vars
                )
                new_constraints.append(new_c)
                substituted_any = True

                new_state.step_count += 1
                new_state.derivation_steps.append(MathStepRecord(
                    step_number=new_state.step_count,
                    title=f"Step {new_state.step_count}: Substitution of Known Quantities",
                    latex=f"{sp.latex(new_lhs)} = {sp.latex(new_rhs)}",
                    explanation=f"Substitute known parameters ({', '.join(f'{k}={v}' for k, v in subs_dict.items())}) into the governing constraint equation.",
                    rule="Substitution Property of Equality",
                    operation_name=self.name
                ))

                # If LHS is a single unknown and RHS evaluates to a numerical constant, solve directly
                if isinstance(new_lhs, sp.Symbol) and not (new_rhs.free_symbols if new_rhs else set()):
                    try:
                        val = float(new_rhs.evalf())
                        new_state.solved_values[str(new_lhs)] = round(val, 4)
                        if str(new_lhs) in new_state.system.variables:
                            new_state.system.variables[str(new_lhs)].value = round(val, 4)
                    except Exception:
                        pass
            else:
                new_constraints.append(c)

        new_state.system.constraints = new_constraints
        return new_state


class TrigonometricEvaluationOperation(Operation):
    """
    Evaluates trigonometric functions with known angle arguments.
    e.g., h = 2.5 * tan(65 degrees) -> h = 5.3613 meters.
    """
    name = "trigonometric_evaluation"
    difficulty_score = 1.5

    def applicable(self, state: ReasoningState) -> bool:
        for c in state.system.constraints:
            if c.rhs_expr is not None and any(isinstance(f, (sp.tan, sp.sin, sp.cos)) for f in c.rhs_expr.atoms(sp.Function)):
                # If there are no free symbols or remaining symbols are known
                free_on_right = c.rhs_expr.free_symbols
                if not free_on_right or all(str(s) in state.solved_values for s in free_on_right):
                    return True
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        new_constraints = []
        subs_dict = {sp.Symbol(k): v for k, v in new_state.solved_values.items()}

        for c in new_state.system.constraints:
            if c.rhs_expr is not None and any(isinstance(f, (sp.tan, sp.sin, sp.cos)) for f in c.rhs_expr.atoms(sp.Function)):
                eval_rhs = c.rhs_expr.subs(subs_dict).evalf()
                try:
                    num_val = float(eval_rhs)
                    target_sym = str(c.lhs_expr)
                    new_state.solved_values[target_sym] = round(num_val, 4)
                    if target_sym in new_state.system.variables:
                        new_state.system.variables[target_sym].value = round(num_val, 4)

                    new_state.step_count += 1
                    new_state.derivation_steps.append(MathStepRecord(
                        step_number=new_state.step_count,
                        title=f"Step {new_state.step_count}: Trigonometric Evaluation",
                        latex=rf"{sp.latex(c.lhs_expr)} = {round(num_val, 4)}",
                        explanation=f"Compute the trigonometric value: {c.raw_equation} yields {round(num_val, 4)}.",
                        rule="Trigonometric Function Evaluation",
                        operation_name=self.name
                    ))
                    continue
                except Exception:
                    pass
            new_constraints.append(c)

        new_state.system.constraints = new_constraints
        return new_state


class IsolateVariableOperation(Operation):
    """
    Isolates an unknown variable in a single constraint equation.
    e.g., 3x + 5 = 20 -> x = 5, or v = 150 / 3 -> v = 50.
    """
    name = "isolate_variable"
    difficulty_score = 1.2

    def applicable(self, state: ReasoningState) -> bool:
        for c in state.system.constraints:
            # Check if this constraint has at least one unknown variable
            rem = [v for v in c.involved_variables if v not in state.solved_values]
            if len(rem) == 1:
                return True
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        new_constraints = []
        subs_dict = {sp.Symbol(k): v for k, v in new_state.solved_values.items()}

        for c in new_state.system.constraints:
            rem = [v for v in c.involved_variables if v not in new_state.solved_values]
            if len(rem) == 1:
                target_var = rem[0]
                target_sym = sp.Symbol(target_var)

                # Solve equation zero_expr == 0 with knowns substituted
                zero_expr = c.zero_expr
                if zero_expr is not None:
                    try:
                        num_zero_expr = zero_expr.subs(subs_dict)
                        sols = sp.solve(num_zero_expr, target_sym)
                        if sols:
                            var_meta = new_state.system.variables.get(target_var)
                            sol_num = None
                            for s in sols:
                                try:
                                    val = float(s.evalf())
                                    if var_meta and var_meta.domain == "positive" and val <= 0:
                                        continue
                                    sol_num = val
                                    break
                                except Exception:
                                    pass

                            if sol_num is None:
                                sol_num = float(sols[0].evalf())

                            new_state.solved_values[target_var] = round(sol_num, 4)
                            if target_var in new_state.system.variables:
                                new_state.system.variables[target_var].value = round(sol_num, 4)

                            # Emit intermediate algebraic breakdown so Axiom explains HOW it solved for target_var
                            try:
                                expanded = sp.expand(num_zero_expr)
                                poly = sp.Poly(expanded, target_sym)
                                deg = poly.degree()
                                coeffs = poly.all_coeffs()
                                if deg == 1 and len(coeffs) == 2:
                                    a_c, b_c = coeffs
                                    if b_c != 0:
                                        new_state.step_count += 1
                                        new_state.derivation_steps.append(MathStepRecord(
                                            step_number=new_state.step_count,
                                            title=f"Step {new_state.step_count}: Move Constant & Isolate Term",
                                            latex=rf"{sp.latex(a_c * target_sym)} = {sp.latex(-b_c)}",
                                            explanation=f"Move the constant term to the other side to isolate {a_c * target_sym}, then divide by {a_c}.",
                                            rule="Inverse Operations",
                                            operation_name=self.name,
                                        ))
                                elif deg == 2 and len(coeffs) == 3:
                                    a_c, b_c, c_c = coeffs
                                    factored = sp.factor(expanded)
                                    if factored != expanded:
                                        new_state.step_count += 1
                                        new_state.derivation_steps.append(MathStepRecord(
                                            step_number=new_state.step_count,
                                            title=f"Step {new_state.step_count}: Factor Quadratic Expression",
                                            latex=rf"{sp.latex(factored)} = 0",
                                            explanation=f"Factor {expanded} = 0 into {factored} = 0 and solve each factor.",
                                            rule="Factoring",
                                            operation_name=self.name,
                                        ))
                                    else:
                                        disc = sp.simplify(b_c**2 - 4 * a_c * c_c)
                                        new_state.step_count += 1
                                        new_state.derivation_steps.append(MathStepRecord(
                                            step_number=new_state.step_count,
                                            title=f"Step {new_state.step_count}: Apply Quadratic Formula",
                                            latex=rf"\Delta = {sp.latex(disc)}, \quad {target_var} = \frac{{-{sp.latex(b_c)} \pm \sqrt{{{sp.latex(disc)}}}}}{{{sp.latex(2 * a_c)}}}",
                                            explanation=f"Compute discriminant Delta = {disc} and substitute into the quadratic formula.",
                                            rule="Quadratic Formula",
                                            operation_name=self.name,
                                        ))
                            except Exception:
                                pass

                            new_state.step_count += 1
                            new_state.derivation_steps.append(MathStepRecord(
                                step_number=new_state.step_count,
                                title=f"Step {new_state.step_count}: Variable Isolation & Solution",
                                latex=rf"{target_var} = {round(sol_num, 4)}",
                                explanation=f"Isolate variable {target_var} from the constraint equation: yields {target_var} = {round(sol_num, 4)}.",
                                rule="Properties of Equality (Isolation)",
                                operation_name=self.name
                            ))
                            continue
                    except Exception:
                        pass
            new_constraints.append(c)

        new_state.system.constraints = new_constraints
        return new_state


class SimplificationOperation(Operation):
    """
    Simplifies reducible algebraic expressions (combining like terms, constant evaluation).
    """
    name = "simplification"
    difficulty_score = 0.8

    def applicable(self, state: ReasoningState) -> bool:
        for c in state.system.constraints:
            if c.rhs_expr is not None:
                simp = sp.simplify(c.rhs_expr)
                if simp != c.rhs_expr:
                    return True
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        for c in new_state.system.constraints:
            if c.rhs_expr is not None:
                c.rhs_expr = sp.simplify(c.rhs_expr)
                c.latex = f"{sp.latex(c.lhs_expr)} = {sp.latex(c.rhs_expr)}"
        return new_state


class SolveSystemOperation(Operation):
    """
    Solves a system of 2 or more simultaneous equations in 2+ unknowns using SymPy.
    """
    name = "solve_system"
    difficulty_score = 1.6

    def applicable(self, state: ReasoningState) -> bool:
        if len(state.system.constraints) < 2:
            return False
        unsolved = set()
        for c in state.system.constraints:
            for v in c.involved_variables:
                if v not in state.solved_values:
                    unsolved.add(v)
        return len(unsolved) >= 2 and len(state.system.constraints) >= len(unsolved)

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        subs_dict = {sp.Symbol(k): v for k, v in new_state.solved_values.items()}
        eqs = []
        unsolved = []
        for c in new_state.system.constraints:
            if c.zero_expr is not None:
                eqs.append(sp.Eq(c.zero_expr.subs(subs_dict), 0))
            for v in c.involved_variables:
                if v not in new_state.solved_values and v not in unsolved:
                    unsolved.append(v)

        if not eqs or not unsolved:
            return new_state

        syms = [sp.Symbol(v) for v in unsolved]
        sol = sp.solve(eqs, syms, dict=True)
        if not sol:
            return new_state

        chosen = sol[0]
        # Prefer positive solution if variables have positive domain
        for cand in sol:
            ok = True
            for sym_obj, val_expr in cand.items():
                meta = new_state.system.variables.get(str(sym_obj))
                try:
                    vf = float(val_expr.evalf())
                    if meta and meta.domain == "positive" and vf <= 0:
                        ok = False
                        break
                except Exception:
                    ok = False
                    break
            if ok:
                chosen = cand
                break

        solved_pairs = []
        for sym_obj, val_expr in chosen.items():
            name = str(sym_obj)
            try:
                num_val = round(float(val_expr.evalf()), 4)
            except Exception:
                continue
            new_state.solved_values[name] = num_val
            if name in new_state.system.variables:
                new_state.system.variables[name].value = num_val
            solved_pairs.append(f"{name} = {num_val:g}")

        if solved_pairs:
            # Show substituted equations before the final solved values when known parameters exist
            if subs_dict:
                sub_latex = r",\quad ".join(
                    f"{sp.latex(c.lhs_expr.subs(subs_dict))} = {sp.latex(c.rhs_expr.subs(subs_dict))}"
                    for c in new_state.system.constraints
                    if c.lhs_expr is not None and c.rhs_expr is not None
                )
                if sub_latex:
                    new_state.step_count += 1
                    new_state.derivation_steps.append(MathStepRecord(
                        step_number=new_state.step_count,
                        title=f"Step {new_state.step_count}: Substitute Known Quantities",
                        latex=sub_latex,
                        explanation=f"Substitute known values ({', '.join(f'{k} = {v:g}' for k, v in subs_dict.items())}) into the governing equations.",
                        rule="Substitution Property of Equality",
                        operation_name=self.name,
                    ))
            new_state.step_count += 1
            new_state.derivation_steps.append(MathStepRecord(
                step_number=new_state.step_count,
                title=f"Step {new_state.step_count}: Solve System of Equations",
                latex=r",\; ".join(solved_pairs),
                explanation=f"Solve the simultaneous constraint equations for ({', '.join(unsolved)}): {', '.join(solved_pairs)}.",
                rule="Simultaneous System Elimination",
                operation_name=self.name,
            ))
            new_state.system.constraints = []
        return new_state


class QuadraticFormulaOperation(Operation):
    """
    Applies the quadratic formula x = (-b +- sqrt(b^2 - 4ac)) / (2a) to 2nd-degree polynomials.
    """
    name = "quadratic_formula"
    difficulty_score = 1.4  # Lower than isolate_variable when quadratic so step breakdown is shown

    def applicable(self, state: ReasoningState) -> bool:
        for c in state.system.constraints:
            rem = [v for v in c.involved_variables if v not in state.solved_values]
            if len(rem) == 1:
                var = rem[0]
                z = c.zero_expr
                if z is not None:
                    try:
                        poly = sp.Poly(sp.expand(z), sp.Symbol(var))
                        if poly.degree() == 2:
                            return True
                    except Exception:
                        pass
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        subs_dict = {sp.Symbol(k): v for k, v in new_state.solved_values.items()}
        new_constraints = []
        for c in new_state.system.constraints:
            rem = [v for v in c.involved_variables if v not in new_state.solved_values]
            if len(rem) == 1:
                var = rem[0]
                sym = sp.Symbol(var)
                z = c.zero_expr.subs(subs_dict)
                try:
                    poly = sp.Poly(sp.expand(z), sym)
                    if poly.degree() == 2:
                        a, b, c_coef = [float(x.evalf()) for x in poly.all_coeffs()]
                        disc = b * b - 4 * a * c_coef
                        new_state.step_count += 1
                        new_state.derivation_steps.append(MathStepRecord(
                            step_number=new_state.step_count,
                            title=f"Step {new_state.step_count}: Quadratic Discriminant",
                            latex=rf"\Delta = b^2 - 4ac = ({b:g})^2 - 4({a:g})({c_coef:g}) = {disc:g}",
                            explanation=f"Rewrite as {a:g}{var}^2 + {b:g}{var} + {c_coef:g} = 0 and compute discriminant Δ = {disc:g}.",
                            rule="Quadratic Formula",
                            operation_name=self.name,
                        ))
                        if disc >= 0:
                            r1 = round((-b - math.sqrt(disc)) / (2 * a), 4)
                            r2 = round((-b + math.sqrt(disc)) / (2 * a), 4)
                            roots = [r1] if abs(r1 - r2) < 1e-9 else [r1, r2]
                            var_meta = new_state.system.variables.get(var)
                            chosen = roots[0]
                            if var_meta and var_meta.domain == "positive":
                                pos = [r for r in roots if r > 0]
                                if pos:
                                    chosen = pos[0]
                            new_state.solved_values[var] = chosen
                            if var in new_state.system.variables:
                                new_state.system.variables[var].value = chosen
                            roots_ltx = r",\; ".join(f"{var} = {r:g}" for r in roots)
                            new_state.step_count += 1
                            new_state.derivation_steps.append(MathStepRecord(
                                step_number=new_state.step_count,
                                title=f"Step {new_state.step_count}: Quadratic Roots",
                                latex=roots_ltx,
                                explanation=f"Apply the quadratic formula to obtain {', '.join(f'{var} = {r:g}' for r in roots)}.",
                                rule="Quadratic Formula",
                                operation_name=self.name,
                            ))
                            continue
                except Exception:
                    pass
            new_constraints.append(c)
        new_state.system.constraints = new_constraints
        return new_state


class FactorizationOperation(Operation):
    """
    Factors reducible polynomials into product of binomials.
    """
    name = "factorization"
    difficulty_score = 2.0

    def applicable(self, state: ReasoningState) -> bool:
        for c in state.system.constraints:
            z = c.zero_expr
            if z is not None:
                factored = sp.factor(z)
                if factored != z and isinstance(factored, sp.Mul):
                    return True
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        new_state = state.clone()
        for c in new_state.system.constraints:
            z = c.zero_expr
            if z is not None:
                factored = sp.factor(z)
                if factored != z:
                    c.rhs_expr = factored
                    new_state.step_count += 1
                    new_state.derivation_steps.append(MathStepRecord(
                        step_number=new_state.step_count,
                        title=f"Step {new_state.step_count}: Factorization",
                        latex=rf"{sp.latex(factored)} = 0",
                        explanation=f"Factor the algebraic expression to find linear factors.",
                        rule="Zero Product Property",
                        operation_name=self.name
                    ))
        return new_state


class OperationRegistry:
    """
    Central Registry for all mathematical operations.
    Maintains available transformations and produces candidates for state evaluation.
    """
    def __init__(self):
        self.operations: List[Operation] = [
            SubstitutionOperation(),
            TrigonometricEvaluationOperation(),
            SolveSystemOperation(),
            QuadraticFormulaOperation(),
            IsolateVariableOperation(),
            SimplificationOperation(),
            FactorizationOperation()
        ]

    def get_candidate_operations(self, state: ReasoningState) -> List[Operation]:
        """Returns all operations applicable to the current reasoning state."""
        return [op for op in self.operations if op.applicable(state)]
