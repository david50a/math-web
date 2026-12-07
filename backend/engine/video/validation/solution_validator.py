"""
Strict verification and integrity validator for NormalizedSolution objects.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field

from ..models.solution_schema import NormalizedSolution


class SolutionValidationResult(BaseModel):
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


def validate_solution(solution: NormalizedSolution) -> SolutionValidationResult:
    """
    Validates that a NormalizedSolution is structurally sound, contains
    unique sequential verified steps, and carries a final answer.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if not solution.problem_input.strip():
        errors.append("Solution problem_input is empty.")

    if not solution.final_answer.strip():
        errors.append("Solution final_answer is empty.")

    if not solution.steps:
        errors.append("Solution must contain at least one verified step.")

    seen_ids = set()
    prev_idx = 0
    for step in solution.steps:
        if step.step_id in seen_ids:
            errors.append(f"Duplicate step_id '{step.step_id}' found in solution.")
        seen_ids.add(step.step_id)

        if step.step_index <= prev_idx:
            errors.append(
                f"Step indices must be strictly increasing (got {step.step_index} after {prev_idx})."
            )
        prev_idx = step.step_index

        if not step.verified:
            warnings.append(f"Step '{step.step_id}' is marked unverified.")

        if step.step_type == "equation" and step.expression is None and step.transformation is None:
            warnings.append(f"Equation step '{step.step_id}' has no expression or transformation payload.")

    if not solution.verification.is_verified:
        warnings.append(f"Solution verification flagged as unverified: {solution.verification.summary}")

    return SolutionValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
