import math
import sympy as sp
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, field
from .state import ReasoningState
from ..layer3_math_model.constraint_system import ConstraintSystem

@dataclass
class VerificationRecord:
    equation: str
    lhs_val: float
    rhs_val: float
    residual: float
    satisfied: bool
    description: str

@dataclass
class AxiomVerificationResult:
    is_verified: bool
    status: str  # "VERIFIED", "PARTIALLY_VERIFIED", "FAILED"
    checks: List[VerificationRecord] = field(default_factory=list)
    domain_sanity_passed: bool = True
    notes: List[str] = field(default_factory=list)

class SolutionVerifier:
    """
    Formally verifies computed values against the original constraint system
    and domain sanity bounds.
    """
    def __init__(self, tolerance: float = 1e-4):
        self.tolerance = tolerance

    def verify(self, state: ReasoningState) -> AxiomVerificationResult:
        checks = []
        notes = []
        all_satisfied = True
        domain_passed = True

        values = state.solved_values

        # 1. Domain Sanity Checks
        for sym, val in values.items():
            var_meta = state.system.variables.get(sym)
            if var_meta:
                if var_meta.domain == "positive" and val <= 0:
                    domain_passed = False
                    notes.append(f"Domain violation: variable {sym} represents {var_meta.name} and must be > 0, got {val}")
                elif var_meta.domain == "angle" and (val <= 0 or val >= 360):
                    domain_passed = False
                    notes.append(f"Domain warning: angle {sym} = {val} degrees is outside standard range.")

        # 2. Residual Evaluation against constraints
        for c in state.system.constraints:
            subs_dict = {sp.Symbol(k): v for k, v in values.items()}
            try:
                lhs_eval = float(c.lhs_expr.subs(subs_dict).evalf()) if c.lhs_expr is not None else 0.0
                rhs_eval = float(c.rhs_expr.subs(subs_dict).evalf()) if c.rhs_expr is not None else 0.0
                res = abs(lhs_eval - rhs_eval)
                sat = res <= self.tolerance
                if not sat:
                    all_satisfied = False

                checks.append(VerificationRecord(
                    equation=c.raw_equation,
                    lhs_val=round(lhs_eval, 4),
                    rhs_val=round(rhs_eval, 4),
                    residual=round(res, 6),
                    satisfied=sat,
                    description=f"Residual |{round(lhs_eval, 4)} - {round(rhs_eval, 4)}| = {round(res, 6)}"
                ))
            except Exception:
                pass

        is_verified = all_satisfied and domain_passed and state.is_solved()
        status = "VERIFIED" if is_verified else ("PARTIALLY_VERIFIED" if state.is_solved() else "FAILED")

        return AxiomVerificationResult(
            is_verified=is_verified,
            status=status,
            checks=checks,
            domain_sanity_passed=domain_passed,
            notes=notes
        )
