import sympy as sp
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

@dataclass
class MathVariable:
    """Represents a symbolic variable in the constraint system."""
    symbol: str
    name: str
    unit: Optional[str] = None
    value: Optional[float] = None
    is_target: bool = False
    domain: str = "real"  # "real", "positive", "integer", "angle"

    @property
    def is_known(self) -> bool:
        return self.value is not None

@dataclass
class MathConstraint:
    """Represents an algebraic or geometric equation f(x1, x2, ...) = 0 or LHS = RHS."""
    id: str
    raw_equation: str
    lhs_expr: Any = None
    rhs_expr: Any = None
    latex: str = ""
    description: str = ""
    involved_variables: List[str] = field(default_factory=list)

    @property
    def zero_expr(self) -> Any:
        """Returns lhs - rhs such that zero_expr == 0."""
        if self.lhs_expr is not None and self.rhs_expr is not None:
            return self.lhs_expr - self.rhs_expr
        return None

@dataclass
class ConstraintSystem:
    """
    Layer 3 Output:
    Mathematical Model represented as a constraint system of symbolic variables
    and algebraic/geometric equations.
    """
    variables: Dict[str, MathVariable] = field(default_factory=dict)
    constraints: List[MathConstraint] = field(default_factory=list)
    target_symbol: str = "x"
    system_type: str = "algebraic"  # "algebraic", "trigonometric", "kinematic", "geometric"

    @property
    def known_values(self) -> Dict[str, float]:
        return {sym: var.value for sym, var in self.variables.items() if var.is_known}

    @property
    def unknown_symbols(self) -> List[str]:
        return [sym for sym, var in self.variables.items() if not var.is_known]

    def degrees_of_freedom(self) -> int:
        """Degrees of freedom = unknowns - independent constraints."""
        return max(0, len(self.unknown_symbols) - len(self.constraints))

    def is_determined(self) -> bool:
        """A system is determined if degrees of freedom <= 0."""
        return len(self.constraints) >= len(self.unknown_symbols)
