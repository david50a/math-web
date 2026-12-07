"""
LessonPlan Pydantic models produced by the Teaching Planner.

Every mathematical beat strictly references verified `step_ids` from a
`NormalizedSolution` so the Teaching Engine never invents transformations.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class ExplanationLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    DETAILED = "detailed"


class LanguageCode(str, Enum):
    EN = "en"
    HE = "he"


class PedagogicalBeatType(str, Enum):
    INTRO = "intro"
    PROBLEM_STATEMENT = "problem_statement"
    CONCEPT_RECALL = "concept_recall"
    STEP_EXPLANATION = "step_explanation"
    VISUAL_INTUITION = "visual_intuition"
    HIGHLIGHT_INSIGHT = "highlight_insight"
    VERIFICATION = "verification"
    CONCLUSION = "conclusion"


class VisualDirective(BaseModel):
    """High-level pedagogical instruction for what to show visually in a beat."""

    visual_kind: str = Field(
        ...,
        description=(
            "Semantic visual request: title_card, equation_display, equation_transform, "
            "highlight_formula, graph_plot, diagram, matrix_transform, code_trace, summary_card."
        ),
    )
    preferred_renderer: str = Field(
        default="manim",
        description="Hint for ScenePlanner: manim, remotion, or hybrid.",
    )
    emphasis_targets: List[str] = Field(
        default_factory=list,
        description="Symbols, sub-expressions, or concepts to highlight.",
    )
    show_graph: bool = False
    show_rule_callout: bool = False
    rule_name: Optional[str] = None
    rule_formula_latex: Optional[str] = None
    extra_params: Dict[str, Any] = Field(default_factory=dict)


class LessonBeat(BaseModel):
    """One pedagogical segment in the planned lesson."""

    beat_id: str = Field(..., min_length=1)
    order: int = Field(..., ge=1)
    beat_type: PedagogicalBeatType
    title: str = Field(..., min_length=1)
    referenced_step_ids: List[str] = Field(
        default_factory=list,
        description="Verified step IDs from NormalizedSolution explained in this beat.",
    )
    teacher_narration: str = Field(..., min_length=1, description="Natural teacher explanation spoken aloud.")
    on_screen_summary: str = Field(default="", description="Concise visual caption/takeaway.")
    key_formula_latex: Optional[str] = None
    previous_formula_latex: Optional[str] = None
    visual_directives: List[VisualDirective] = Field(default_factory=list)
    pause_after_sec: float = Field(
        default=0.8,
        ge=0.0,
        le=8.0,
        description="Deliberate cognitive pause so the student can absorb the step.",
    )
    min_duration_sec: float = Field(default=3.0, ge=1.0, le=60.0)
    requires_animation: bool = True
    check_understanding_question: Optional[str] = None


class LessonPlan(BaseModel):
    """Structured instructional design produced by the Teaching Planner."""

    lesson_id: str = Field(..., min_length=1)
    solution_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    domain: str
    topic: str
    language: LanguageCode = LanguageCode.EN
    explanation_level: ExplanationLevel = ExplanationLevel.INTERMEDIATE
    target_duration_sec: Optional[float] = Field(default=None, ge=10.0, le=600.0)
    learning_objectives: List[str] = Field(default_factory=list, min_length=1)
    prior_knowledge: List[str] = Field(default_factory=list)
    common_misconceptions: List[str] = Field(default_factory=list)
    explanation_strategy: str = Field(default="step_by_step_guided")
    beats: List[LessonBeat] = Field(..., min_length=1)
    planner_source: str = Field(
        default="template_fallback",
        description="Indicates whether an LLM provider or deterministic fallback produced the plan.",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("beats")
    @classmethod
    def _validate_unique_beat_ids(cls, beats: List[LessonBeat]) -> List[LessonBeat]:
        seen = set()
        for beat in beats:
            if beat.beat_id in seen:
                raise ValueError(f"Duplicate beat_id '{beat.beat_id}' in LessonPlan")
            seen.add(beat.beat_id)
        return beats

    def all_referenced_step_ids(self) -> List[str]:
        refs: List[str] = []
        for beat in self.beats:
            refs.extend(beat.referenced_step_ids)
        return refs
