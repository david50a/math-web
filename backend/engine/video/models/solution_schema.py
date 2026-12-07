"""
Normalized Solution Interface for the ThetaWise Video Engine.

Consumes output from all existing Axiom Math Engine modules (algebra,
derivative, integral, linear algebra, eigenvalues, statistics, geometry,
trigonometry, and the unified multi-domain orchestrator) and normalizes them
into a single verified, strictly-typed contract.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field, field_validator


class SolutionDomain(str, Enum):
    ALGEBRA = "algebra"
    CALCULUS = "calculus"
    GEOMETRY = "geometry"
    TRIGONOMETRY = "trigonometry"
    LINEAR_ALGEBRA = "linear_algebra"
    STATISTICS = "statistics"
    VECTORS = "vectors"
    COMPLEX = "complex"
    PHYSICS = "physics"
    COMPUTER_SCIENCE = "computer_science"
    LOGIC = "logic"
    GENERAL_MATH = "general_math"


class MathExpression(BaseModel):
    """Canonical representation of a mathematical expression."""

    raw: str = Field(..., description="Plain text or SymPy-compatible expression string.")
    latex: str = Field(..., description="Clean LaTeX representation for rendering.")
    spoken_en: Optional[str] = Field(default=None, description="Optional natural English reading.")
    spoken_he: Optional[str] = Field(default=None, description="Optional natural Hebrew reading.")


class StepTransformation(BaseModel):
    """Explicit before -> after mathematical transformation with the exact rule used."""

    from_latex: Optional[str] = None
    to_latex: str
    rule_name: str = Field(..., description="Verified mathematical rule or theorem applied.")
    rule_formula_latex: Optional[str] = None
    justification: str = ""


class SolutionGraphSpec(BaseModel):
    """Optional plottable function/curve metadata derived from the verified solution."""

    expression: str
    latex_label: str = ""
    variable: str = "x"
    x_range: Tuple[float, float] = (-5.0, 5.0)
    y_range: Optional[Tuple[float, float]] = None
    roots: List[float] = Field(default_factory=list)
    key_points: List[Dict[str, Any]] = Field(default_factory=list)
    secondary_expression: Optional[str] = None
    secondary_label: Optional[str] = None


class SolutionMatrixData(BaseModel):
    """Optional structured matrix payload for linear algebra / eigenvalue steps."""

    rows: List[List[Any]]
    label: Optional[str] = None
    augmented_col: Optional[int] = None


class VerifiedStep(BaseModel):
    """A single verified solution step emitted by Axiom."""

    step_id: str = Field(..., min_length=1, description="Stable unique ID referenced by LessonPlan and Scene DSL.")
    step_index: int = Field(..., ge=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    expression: Optional[MathExpression] = None
    transformation: Optional[StepTransformation] = None
    step_type: str = Field(
        default="equation",
        description="Semantic kind: equation, matrix, graph, diagram, code, table, text, result.",
    )
    rule_used: Optional[str] = None
    matrix_data: Optional[SolutionMatrixData] = None
    code_snippet: Optional[str] = None
    is_key_step: bool = True
    verified: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("step_id")
    @classmethod
    def _validate_step_id(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("step_id must not be blank")
        return clean


class SolutionVerification(BaseModel):
    """Verification metadata proving mathematical correctness."""

    is_verified: bool = True
    method: str = "Axiom Symbolic Engine"
    summary: str = "Verified by Axiom."
    checked_values: Dict[str, Any] = Field(default_factory=dict)
    residuals: List[float] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class NormalizedSolution(BaseModel):
    """
    Canonical verified SolutionResult consumed by the Teaching Engine and Video Engine.

    The Teaching Engine may ONLY explain and visualize steps present in `steps`.
    """

    solution_id: str = Field(..., min_length=1)
    problem_input: str = Field(..., min_length=1)
    problem_latex: str = Field(..., min_length=1)
    domain: SolutionDomain
    topic: str = Field(default="general", description="Specific concept slug e.g. quadratic_factoring, derivative_power_rule.")
    method_used: str = Field(default="Axiom Symbolic Solver")
    final_answer: str = Field(..., min_length=1)
    final_answer_latex: str = Field(..., min_length=1)
    variables: List[str] = Field(default_factory=list)
    steps: List[VerifiedStep] = Field(..., min_length=1)
    verification: SolutionVerification = Field(default_factory=SolutionVerification)
    graph_spec: Optional[SolutionGraphSpec] = None
    source_engine: str = Field(default="axiom")
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def get_step_ids(self) -> List[str]:
        return [s.step_id for s in self.steps]

    def get_step_by_id(self, step_id: str) -> Optional[VerifiedStep]:
        for step in self.steps:
            if step.step_id == step_id:
                return step
        return None

    def get_neighbor_steps(self, step_id: str) -> Tuple[Optional[VerifiedStep], Optional[VerifiedStep]]:
        for idx, step in enumerate(self.steps):
            if step.step_id == step_id:
                prev_step = self.steps[idx - 1] if idx > 0 else None
                next_step = self.steps[idx + 1] if idx + 1 < len(self.steps) else None
                return prev_step, next_step
        return None, None
