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


class QuadraticFormulaOperation(Operation):
    """
    Applies the quadratic formula x = (-b +- sqrt(b^2 - 4ac)) / (2a) to 2nd-degree polynomials.
    """
    name = "quadratic_formula"
    difficulty_score = 2.5

    def applicable(self, state: ReasoningState) -> bool:
        for c in state.system.constraints:
            rem = [v for v in c.involved_variables if v not in state.solved_values]
            if len(rem) == 1:
                var = rem[0]
                z = c.zero_expr
                if z is not None:
                    try:
                        deg = sp.degree(z, sp.Symbol(var))
                        if deg == 2:
                            return True
                    except Exception:
                        pass
        return False

    def execute(self, state: ReasoningState) -> ReasoningState:
        # Delegate to isolation or solve quadratic with discriminant breakdown
        return IsolateVariableOperation().execute(state)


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
            IsolateVariableOperation(),
            SimplificationOperation(),
            QuadraticFormulaOperation(),
            FactorizationOperation()
        ]

    def get_candidate_operations(self, state: ReasoningState) -> List[Operation]:
        """Returns all operations applicable to the current reasoning state."""
        return [op for op in self.operations if op.applicable(state)]
