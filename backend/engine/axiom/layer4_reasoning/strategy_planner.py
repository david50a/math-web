import time
from typing import List, Dict, Any, Optional, Tuple
from .state import ReasoningState, MathStepRecord
from .operations import Operation, OperationRegistry
from ..layer3_math_model.constraint_system import ConstraintSystem

class StrategyPlanner:
    """
    Generic Strategy Selection and State Space Search for Axiom.
    Evaluates candidate operations based on complexity reduction, pedagogical difficulty,
    step count, and extraneous root risk:
    Score(S) = w1 * C_complexity + w2 * C_steps + w3 * C_difficulty + w4 * C_risk
    """
    def __init__(
        self,
        w_complexity: float = 1.0,
        w_steps: float = 0.5,
        w_difficulty: float = 1.2,
        w_risk: float = 2.0,
        max_iterations: int = 15
    ):
        self.w_complexity = w_complexity
        self.w_steps = w_steps
        self.w_difficulty = w_difficulty
        self.w_risk = w_risk
        self.max_iterations = max_iterations
        self.registry = OperationRegistry()

    def evaluate_score(self, current_state: ReasoningState, candidate_op: Operation, next_state: ReasoningState) -> float:
        """
        Computes the human-pedagogical strategy selection score.
        Lower score = better, more natural strategy.
        """
        c_complexity = next_state.get_complexity()
        c_steps = float(next_state.step_count)
        c_difficulty = candidate_op.cost(current_state)
        c_risk = next_state.risk_factor

        # Reward solved state heavily
        if next_state.is_solved():
            c_complexity -= 100.0

        # Reward solving new variables
        new_solved_count = len(next_state.solved_values) - len(current_state.solved_values)
        if new_solved_count > 0:
            c_complexity -= 30.0 * new_solved_count

        score = (
            self.w_complexity * c_complexity +
            self.w_steps * c_steps +
            self.w_difficulty * c_difficulty +
            self.w_risk * c_risk
        )

        # Heavily penalize operations that make zero progress
        if new_solved_count == 0 and len(next_state.derivation_steps) == len(current_state.derivation_steps):
            score += 1000.0

        return score

    def solve(self, initial_system: ConstraintSystem) -> ReasoningState:
        """
        Executes strategy planning loop:
        Constraint System -> Generate Candidate Operations -> Evaluate Operations -> Select Strategy -> Execute -> Repeat until solved.
        """
        # Populate initial state with any pre-known values from variables
        initial_solved = initial_system.known_values.copy()
        current_state = ReasoningState(
            system=initial_system,
            solved_values=initial_solved,
            derivation_steps=[],
            step_count=0
        )

        # Initial step: State setup
        if initial_system.constraints:
            if len(initial_system.constraints) == 1:
                first_c = initial_system.constraints[0]
                setup_latex = first_c.latex or first_c.raw_equation
                setup_expl = first_c.description or "Formalize the governing physical and geometric constraints."
            else:
                setup_latex = r",\quad ".join((c.latex or c.raw_equation) for c in initial_system.constraints)
                setup_expl = "; ".join(c.description for c in initial_system.constraints if c.description) or "Formalize the governing physical and geometric constraints."
            current_state.derivation_steps.append(MathStepRecord(
                step_number=1,
                title="Step 1: Constraint System Setup",
                latex=setup_latex,
                explanation=setup_expl,
                rule="Mathematical Modeling",
                operation_name="model_setup"
            ))
            current_state.step_count = 1

        for iteration in range(self.max_iterations):
            if current_state.is_solved():
                break

            candidates = self.registry.get_candidate_operations(current_state)
            if not candidates:
                break

            # Evaluate each candidate and score the resulting states
            best_op: Optional[Operation] = None
            best_next_state: Optional[ReasoningState] = None
            best_score = float('inf')

            for op in candidates:
                try:
                    next_s = op.execute(current_state)
                    score = self.evaluate_score(current_state, op, next_s)
                    if score < best_score:
                        best_score = score
                        best_op = op
                        best_next_state = next_s
                except Exception:
                    continue

            if best_next_state is None:
                break

            # Commit to the best strategy step
            current_state = best_next_state

        return current_state
