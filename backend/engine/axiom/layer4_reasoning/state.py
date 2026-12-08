from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import copy
from ..layer3_math_model.constraint_system import ConstraintSystem, MathVariable, MathConstraint

@dataclass
class MathStepRecord:
    """Represents a rigorous derivation step performed by an operation."""
    step_number: int
    title: str
    latex: str
    explanation: str
    rule: str
    operation_name: str
    state_complexity: float = 0.0

@dataclass
class ReasoningState:
    """
    Represents the active mathematical state during strategy search & derivation.
    """
    system: ConstraintSystem
    solved_values: Dict[str, float] = field(default_factory=dict)
    derivation_steps: List[MathStepRecord] = field(default_factory=list)
    step_count: int = 0
    risk_factor: float = 0.0

    @property
    def target_symbol(self) -> str:
        return self.system.target_symbol

    def is_solved(self) -> bool:
        """The problem is solved when all target variables have determined values."""
        target_syms = [sym for sym, var in self.system.variables.items() if var.is_target]
        if target_syms:
            return all(sym in self.solved_values for sym in target_syms)
        return self.target_symbol in self.solved_values

    def get_complexity(self) -> float:
        """
        Calculates mathematical complexity score based on:
        - Number of unsolved unknowns
        - Number of constraints
        - Complexity of algebraic expressions
        """
        unsolved_count = len(self.system.unknown_symbols) - len(self.solved_values)
        constraint_count = len(self.system.constraints)
        return max(0.0, float(unsolved_count * 10 + constraint_count * 2))

    def clone(self) -> 'ReasoningState':
        """Deep copy of the reasoning state."""
        return copy.deepcopy(self)
