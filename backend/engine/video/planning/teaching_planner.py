"""
Teaching Planner
================

Converts a verified `NormalizedSolution` into a structured `LessonPlan`.

Architecture invariants:
1. Consumes `TeachingKnowledgeRegistry` for learning objectives, prior knowledge,
   misconceptions, and pedagogical strategies.
2. Uses `LLMAdapter` (local Ollama or cloud providers) for rich instructional
   enrichment validated with Pydantic.
3. NEVER allows the LLM to invent mathematical transformations — every beat's
   `referenced_step_ids` and formulas are validated against the verified solution.
4. Always provides high-quality deterministic fallback templates if the LLM is
   unavailable or returns invalid JSON.
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional, Set

from pydantic import BaseModel, Field

from ..adapters.llm_adapter import LLMAdapter
from ..knowledge import TeachingKnowledgeRegistry, get_knowledge_registry
from ..models.lesson_schema import (
    ExplanationLevel,
    LanguageCode,
    LessonBeat,
    LessonPlan,
    PedagogicalBeatType,
    VisualDirective,
)
from ..models.solution_schema import NormalizedSolution, VerifiedStep
from .narration_planner import NarrationPlanner


class _LLMEnrichedBeat(BaseModel):
    beat_id: str
    title: str
    teacher_narration: str
    on_screen_summary: str = ""
    pause_after_sec: float = Field(default=0.8, ge=0.0, le=6.0)
    check_understanding_question: Optional[str] = None


class _LLMEnrichedLesson(BaseModel):
    title: str
    learning_objectives: List[str] = Field(default_factory=list)
    prior_knowledge: List[str] = Field(default_factory=list)
    beats: List[_LLMEnrichedBeat] = Field(default_factory=list)


class TeachingPlanner:
    """Plans an educational lesson from a verified Axiom NormalizedSolution."""

    def __init__(
        self,
        llm_adapter: Optional[LLMAdapter] = None,
        knowledge_registry: Optional[TeachingKnowledgeRegistry] = None,
        narration_planner: Optional[NarrationPlanner] = None,
    ) -> None:
        self.llm = llm_adapter or LLMAdapter()
        self.knowledge = knowledge_registry or get_knowledge_registry()
        self.narration = narration_planner or NarrationPlanner()

    def plan(
        self,
        solution: NormalizedSolution,
        explanation_level: ExplanationLevel = ExplanationLevel.INTERMEDIATE,
        language: LanguageCode = LanguageCode.EN,
        target_duration_sec: Optional[float] = None,
        use_llm: bool = True,
    ) -> LessonPlan:
        """Creates a validated `LessonPlan`, enriching with LLM when available."""
        # 1. Always construct the mathematically-verified skeleton plan first
        base_plan = self._build_deterministic_plan(
            solution=solution,
            level=explanation_level,
            language=language,
            target_duration_sec=target_duration_sec,
        )

        if not use_llm:
            return base_plan

        # 2. Ask LLM ONLY to enrich pedagogical wording/objectives/pauses while
        #    preserving every verified step reference and LaTeX expression intact.
        enriched, provider_name = self._try_llm_enrichment(base_plan, solution, explanation_level, language)
        if enriched is not None:
            merged = self._merge_verified_enrichment(base_plan, enriched, provider_name)
            return merged

        return base_plan

    def _build_deterministic_plan(
        self,
        solution: NormalizedSolution,
        level: ExplanationLevel,
        language: LanguageCode,
        target_duration_sec: Optional[float],
    ) -> LessonPlan:
        concept = self.knowledge.resolve(solution.domain.value, solution.topic)
        lesson_id = f"les_{uuid.uuid4().hex[:12]}"
        is_he = language == LanguageCode.HE

        objectives = (concept.learning_objectives_he if is_he else concept.learning_objectives_en) or [
            "להבין כל שלב מאומת בפתרון." if is_he else "Understand each verified transformation step."
        ]
        prior = concept.prior_knowledge_he if is_he else concept.prior_knowledge_en
        misconceptions = concept.common_misconceptions_he if is_he else concept.common_misconceptions_en

        short_prob = solution.problem_input.strip()
        if len(short_prob) > 96:
            first_sent = short_prob.split(".", 1)[0].strip()
            short_prob = first_sent[:96] if 12 <= len(first_sent) <= 96 else (short_prob[:93].rsplit(" ", 1)[0] + "...")
        lesson_title = (
            f"פתרון: {short_prob}" if is_he else f"Solving {short_prob}"
        )[:180]

        beats: List[LessonBeat] = []
        order = 1

        # Beat 1: Introduction & Problem Statement
        intro_step_ids = [solution.steps[0].step_id] if solution.steps else []
        beats.append(
            LessonBeat(
                beat_id="beat_intro",
                order=order,
                beat_type=PedagogicalBeatType.INTRO,
                title=concept.name_he if is_he else concept.name_en,
                referenced_step_ids=intro_step_ids,
                teacher_narration=self.narration.build_intro_narration(solution, level, language),
                on_screen_summary=solution.problem_input,
                key_formula_latex=solution.problem_latex,
                visual_directives=[
                    VisualDirective(
                        visual_kind="title_card",
                        preferred_renderer="remotion",
                        emphasis_targets=[solution.problem_input],
                    ),
                    VisualDirective(
                        visual_kind="equation_display",
                        preferred_renderer="manim",
                    ),
                ],
                pause_after_sec=0.6,
                min_duration_sec=3.5,
                requires_animation=True,
            )
        )
        order += 1

        # Optional Prior Knowledge / Concept Recall beat for Beginner & Detailed levels
        if level in (ExplanationLevel.BEGINNER, ExplanationLevel.DETAILED) and prior:
            recall_narr = (
                f"לפני שמתחילים, ניזכר בקצרה במה שנשתמש היום: {', '.join(prior[:2])}."
                if is_he
                else f"Before we dive in, let's quickly recall the key tool we'll use: {prior[0]}."
            )
            beats.append(
                LessonBeat(
                    beat_id="beat_prior",
                    order=order,
                    beat_type=PedagogicalBeatType.CONCEPT_RECALL,
                    title="ידע קודם נדרש" if is_he else "Key Concept Recall",
                    referenced_step_ids=[],
                    teacher_narration=recall_narr,
                    on_screen_summary=" • ".join(prior[:2]),
                    visual_directives=[
                        VisualDirective(
                            visual_kind="title_card",
                            preferred_renderer="remotion",
                            extra_params={"items": prior[:3]},
                        )
                    ],
                    pause_after_sec=0.7,
                    min_duration_sec=3.5,
                )
            )
            order += 1

        # Verified Solution Step Beats
        steps_to_teach = self._select_steps_for_level(solution.steps, level)
        prev_formula: Optional[str] = None

        for idx, step in enumerate(steps_to_teach, start=1):
            visual_kind = self._choose_visual_kind(step, prev_formula)
            formula_ltx = step.expression.latex if step.expression else None
            from_ltx = (
                step.transformation.from_latex
                if step.transformation and step.transformation.from_latex
                else prev_formula
            )

            pause = 1.1 if level in (ExplanationLevel.BEGINNER, ExplanationLevel.DETAILED) else 0.7
            if step.rule_used in ("Factorization", "Zero Product Property", "Chain Rule", "Product Rule"):
                pause += 0.3

            beat_title = self._localize_step_title(step.title, language)
            directives = [
                VisualDirective(
                    visual_kind=visual_kind,
                    preferred_renderer="manim",
                    emphasis_targets=[step.rule_used] if step.rule_used else [],
                    show_rule_callout=bool(step.rule_used and step.rule_used != "Problem Statement"),
                    rule_name=step.rule_used,
                    rule_formula_latex=step.transformation.rule_formula_latex if step.transformation else None,
                    extra_params={
                        "step_type": step.step_type,
                        "matrix_rows": step.matrix_data.rows if step.matrix_data else None,
                        "code_snippet": step.code_snippet,
                    },
                )
            ]

            beats.append(
                LessonBeat(
                    beat_id=f"beat_{step.step_id}",
                    order=order,
                    beat_type=PedagogicalBeatType.STEP_EXPLANATION,
                    title=beat_title,
                    referenced_step_ids=[step.step_id],
                    teacher_narration=self.narration.build_step_narration(
                        step=step,
                        step_pos=idx,
                        total_steps=len(steps_to_teach),
                        level=level,
                        language=language,
                    ),
                    on_screen_summary=step.description[:140],
                    key_formula_latex=formula_ltx,
                    previous_formula_latex=from_ltx if visual_kind == "equation_transform" else None,
                    visual_directives=directives,
                    pause_after_sec=min(pause, 3.0),
                    min_duration_sec=3.8,
                    requires_animation=True,
                )
            )
            order += 1
            if formula_ltx:
                prev_formula = formula_ltx

        # Visual Intuition Beat (Plottable Graph for Math/Physics OR Structured Visual Flow for Physics/CS/Logic)
        has_visual_diagram = isinstance(solution.metadata.get("visual_diagram"), dict) and bool(
            solution.metadata["visual_diagram"].get("nodes")
        )
        if (solution.graph_spec is not None or has_visual_diagram) and level != ExplanationLevel.ADVANCED:
            dom_val = solution.domain.value
            if solution.graph_spec is not None:
                vis_title = (
                    ("המחשה גרפית פיזיקלית" if is_he else "Visual Intuition: Physical Graph")
                    if dom_val == "physics"
                    else ("המחשה גרפית" if is_he else "Visual Intuition: Graph & Roots")
                )
                vis_kind = "graph_plot"
                vis_extra = solution.graph_spec.model_dump()
            elif dom_val == "computer_science":
                vis_title = "זרימת האלגוריתם וסיבוכיות" if is_he else "Visual Intuition: Algorithm Flow & Complexity"
                vis_kind = "diagram"
                vis_extra = dict(solution.metadata.get("visual_diagram") or {})
            elif dom_val == "logic":
                vis_title = "שרשרת ההיסק הלוגי" if is_he else "Visual Intuition: Logical Deduction Chain"
                vis_kind = "diagram"
                vis_extra = dict(solution.metadata.get("visual_diagram") or {})
            else:
                vis_title = "מודל פיזיקלי ויחידות" if is_he else "Visual Intuition: Physical Model & Units"
                vis_kind = "diagram"
                vis_extra = dict(solution.metadata.get("visual_diagram") or {})

            beats.append(
                LessonBeat(
                    beat_id="beat_graph",
                    order=order,
                    beat_type=PedagogicalBeatType.VISUAL_INTUITION,
                    title=vis_title,
                    referenced_step_ids=[solution.steps[-1].step_id],
                    teacher_narration=self.narration.build_graph_narration(solution, language),
                    on_screen_summary=(
                        solution.graph_spec.latex_label if solution.graph_spec and solution.graph_spec.latex_label else solution.final_answer[:120]
                    ),
                    key_formula_latex=solution.final_answer_latex,
                    visual_directives=[
                        VisualDirective(
                            visual_kind=vis_kind,  # type: ignore[arg-type]
                            preferred_renderer="manim",
                            show_graph=(solution.graph_spec is not None),
                            extra_params=vis_extra,
                        )
                    ],
                    pause_after_sec=1.0,
                    min_duration_sec=4.2,
                )
            )
            order += 1

        # Conclusion & Verification Beat
        beats.append(
            LessonBeat(
                beat_id="beat_conclusion",
                order=order,
                beat_type=PedagogicalBeatType.CONCLUSION,
                title="סיכום והפתרון הסופי" if is_he else "Final Verified Solution",
                referenced_step_ids=[solution.steps[-1].step_id],
                teacher_narration=self.narration.build_conclusion_narration(solution, language),
                on_screen_summary=solution.verification.summary,
                key_formula_latex=solution.final_answer_latex,
                visual_directives=[
                    VisualDirective(
                        visual_kind="summary_card",
                        preferred_renderer="hybrid",
                        emphasis_targets=[solution.final_answer],
                    )
                ],
                pause_after_sec=1.2,
                min_duration_sec=3.5,
            )
        )

        return LessonPlan(
            lesson_id=lesson_id,
            solution_id=solution.solution_id,
            title=lesson_title,
            domain=solution.domain.value,
            topic=solution.topic,
            language=language,
            explanation_level=level,
            target_duration_sec=target_duration_sec,
            learning_objectives=objectives[:4],
            prior_knowledge=prior[:4],
            common_misconceptions=misconceptions[:3],
            explanation_strategy=(concept.explanation_strategies[0] if concept.explanation_strategies else "step_by_step_guided"),
            beats=beats,
            planner_source="template_fallback",
            metadata={"concept_id": concept.concept_id},
        )

    def _select_steps_for_level(
        self,
        steps: List[VerifiedStep],
        level: ExplanationLevel,
    ) -> List[VerifiedStep]:
        if level == ExplanationLevel.ADVANCED and len(steps) > 5:
            # Keep first, key transformations, and last step
            selected = [s for i, s in enumerate(steps) if i in (0, len(steps) - 1) or s.is_key_step]
            return selected[:6]
        return list(steps)

    @staticmethod
    def _choose_visual_kind(step: VerifiedStep, prev_formula: Optional[str]) -> str:
        if step.matrix_data is not None or step.step_type == "matrix":
            return "matrix_transform"
        if step.code_snippet or step.step_type == "code":
            return "code_trace"
        if step.step_type in ("diagram", "table") or step.metadata.get("diagram_nodes"):
            return "diagram"
        if step.transformation is not None and (step.transformation.from_latex or prev_formula):
            return "equation_transform"
        if step.step_type == "result":
            return "highlight_formula"
        return "equation_display"

    @staticmethod
    def _localize_step_title(title: str, language: LanguageCode) -> str:
        if language != LanguageCode.HE:
            return title
        he_map = {
            "Original Equation": "המשוואה המקורית",
            "Standard Quadratic Form": "צורה ריבועית תקנית",
            "Factorization": "פירוק לגורמים",
            "Zero Product Property": "תכונת מכפלת האפס",
            "Final Solutions": "הפתרונות הסופיים",
            "Differentiation Problem": "בעיית הגזירה",
            "Integral Result": "תוצאת האינטגרל",
            "Verified Python Implementation": "מימוש מאומת בפייתון",
            "Problem Representation": "ניתוח הבעיה והנתונים",
            "Algorithm Selection": "בחירת האלגוריתם",
            "Complexity Analysis": "ניתוח סיבוכיות",
            "Dimensional Analysis": "בדיקת יחידות",
            "Truth Table Verification": "בדיקת טבלת אמת",
            "Formal Deduction": "היסק לוגי פורמלי",
        }
        return he_map.get(title, title)

    def _try_llm_enrichment(
        self,
        base_plan: LessonPlan,
        solution: NormalizedSolution,
        level: ExplanationLevel,
        language: LanguageCode,
    ) -> tuple[Optional[_LLMEnrichedLesson], str]:
        lang_name = "Hebrew" if language == LanguageCode.HE else "English"
        beats_outline = [
            {
                "beat_id": b.beat_id,
                "title": b.title,
                "referenced_step_ids": b.referenced_step_ids,
                "formula_latex": b.key_formula_latex or "",
                "draft_narration": b.teacher_narration,
            }
            for b in base_plan.beats
        ]
        system_prompt = (
            "You are an expert STEM educator designing narration for an animated educational video. "
            "CRITICAL RULE: Never invent, alter, or add mathematical steps or answers. "
            "Only improve the teacher's natural spoken explanation, title, and concise summary for the exact beat_ids provided. "
            f"Respond ONLY in valid JSON matching the requested schema in {lang_name}."
        )
        prompt = (
            f"Problem: {solution.problem_input}\n"
            f"Verified Final Answer: {solution.final_answer}\n"
            f"Explanation Level: {level.value}\n"
            f"Language: {lang_name}\n"
            f"Verified Beats Outline: {beats_outline}\n\n"
            "Return JSON with keys: title (string), learning_objectives (list of 2-3 strings), "
            "prior_knowledge (list of 1-3 strings), beats (list of objects with beat_id, title, "
            "teacher_narration, on_screen_summary, pause_after_sec, check_understanding_question)."
        )
        return self.llm.generate_structured(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=_LLMEnrichedLesson,
            temperature=0.25,
            timeout=10.0,
        )

    @staticmethod
    def _merge_verified_enrichment(
        base_plan: LessonPlan,
        enriched: _LLMEnrichedLesson,
        provider_name: str,
    ) -> LessonPlan:
        """Safely merges LLM phrasing into the verified skeleton without altering math."""
        by_id: Dict[str, _LLMEnrichedBeat] = {b.beat_id: b for b in enriched.beats}
        valid_ids: Set[str] = {b.beat_id for b in base_plan.beats}

        if enriched.title.strip():
            base_plan.title = enriched.title.strip()[:180]
        if enriched.learning_objectives:
            base_plan.learning_objectives = [o.strip() for o in enriched.learning_objectives if o.strip()][:4]
        if enriched.prior_knowledge:
            base_plan.prior_knowledge = [p.strip() for p in enriched.prior_knowledge if p.strip()][:4]

        for beat in base_plan.beats:
            upd = by_id.get(beat.beat_id)
            if upd and beat.beat_id in valid_ids:
                if upd.title.strip():
                    beat.title = upd.title.strip()[:120]
                if upd.teacher_narration.strip():
                    beat.teacher_narration = upd.teacher_narration.strip()[:1200]
                if upd.on_screen_summary.strip():
                    beat.on_screen_summary = upd.on_screen_summary.strip()[:220]
                beat.pause_after_sec = upd.pause_after_sec
                beat.check_understanding_question = upd.check_understanding_question

        base_plan.planner_source = f"llm:{provider_name}"
        return base_plan
