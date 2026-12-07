"""
VideoEngineOrchestrator
=======================

High-level entry point coordinating:
1. Full resumable video generation via `VideoPipeline`.
2. Contextual "Ask About This Step" AI tutoring grounded strictly in the
   verified solution, selected step/scene, and neighboring steps.
"""

from __future__ import annotations

from typing import Optional

from ..adapters import LLMAdapter
from ..config import VideoEngineConfig, get_video_config
from ..models.api_schema import AskAboutStepResponse, VideoGenerateRequest
from ..models.lesson_schema import LanguageCode
from ..models.scene_schema import SceneDefinition, SceneScript
from ..models.solution_schema import NormalizedSolution, VerifiedStep
from .pipeline import CancelCheck, PipelineResult, ProgressCallback, VideoPipeline


class VideoEngineOrchestrator:
    """Facade uniting the Video Engine pipeline and step-aware AI tutor."""

    def __init__(
        self,
        pipeline: Optional[VideoPipeline] = None,
        llm_adapter: Optional[LLMAdapter] = None,
        config: Optional[VideoEngineConfig] = None,
    ) -> None:
        self.config = config or get_video_config()
        self.llm = llm_adapter or LLMAdapter(config=self.config)
        self.pipeline = pipeline or VideoPipeline(config=self.config, llm_adapter=self.llm)

    def generate_lesson(
        self,
        job_id: str,
        request: VideoGenerateRequest,
        existing_checkpoint: Optional[dict] = None,
        on_progress: Optional[ProgressCallback] = None,
        is_cancelled: Optional[CancelCheck] = None,
    ) -> PipelineResult:
        return self.pipeline.run(
            job_id=job_id,
            request=request,
            existing_checkpoint=existing_checkpoint,
            on_progress=on_progress,
            is_cancelled=is_cancelled,
        )

    def ask_about_step(
        self,
        job_id: str,
        question: str,
        solution: NormalizedSolution,
        scene_script: Optional[SceneScript] = None,
        scene_id: Optional[str] = None,
        step_id: Optional[str] = None,
        language: Optional[LanguageCode] = None,
    ) -> AskAboutStepResponse:
        """
        Answers a student's contextual question ("Why did we do this?") about
        a specific equation/step/scene without losing exercise context.
        """
        lang = language or (
            LanguageCode.HE if (scene_script and scene_script.language == "he") else LanguageCode.EN
        )

        # Locate selected scene & verified step
        selected_scene: Optional[SceneDefinition] = None
        if scene_script and scene_id:
            selected_scene = next((s for s in scene_script.scenes if s.scene_id == scene_id), None)

        resolved_step_id = step_id
        if not resolved_step_id and selected_scene and selected_scene.step_refs:
            resolved_step_id = selected_scene.step_refs[0]

        selected_step: Optional[VerifiedStep] = (
            solution.get_step_by_id(resolved_step_id) if resolved_step_id else None
        )
        if selected_step is None and solution.steps:
            selected_step = solution.steps[0]
            resolved_step_id = selected_step.step_id

        prev_step, next_step = (
            solution.get_neighbor_steps(selected_step.step_id) if selected_step else (None, None)
        )

        # Build strict domain-aware pedagogical context packet
        lang_label = "Hebrew" if lang == LanguageCode.HE else "English"
        dom = solution.domain.value
        domain_role = {
            "physics": "Physics educator (emphasize physical laws, SI units, and dimensional intuition)",
            "computer_science": "Computer Science & Algorithms educator (emphasize loop invariants, state transitions, and Big-O complexity)",
            "logic": "Formal Logic educator (emphasize premises, valid inference rules, and truth-value consistency)",
        }.get(dom, "Mathematics & STEM educator")

        system_prompt = (
            f"You are QED Solve's AI {domain_role} helping a student who paused a video lesson "
            "and asked a question about a specific step. "
            "Explain WHY this verified step works clearly, intuitively, and concisely (3-5 sentences), "
            "referencing the previous and next steps so the student never loses sight of the full problem. "
            "Never contradict or alter the verified solution. "
            f"Use LaTeX ($...$) for formulas where helpful and respond in {lang_label}."
        )
        context_lines = [
            f"Original Exercise: {solution.problem_input} (LaTeX: {solution.problem_latex})",
            f"Method Used: {solution.method_used}",
            f"Verified Final Answer: {solution.final_answer}",
        ]
        if prev_step:
            prev_ltx = prev_step.expression.latex if prev_step.expression else ""
            context_lines.append(f"Previous Step ({prev_step.title}): {prev_step.description} | {prev_ltx}")
        if selected_step:
            sel_ltx = selected_step.expression.latex if selected_step.expression else ""
            context_lines.append(
                f"SELECTED STEP ({selected_step.title}, rule={selected_step.rule_used or 'N/A'}): "
                f"{selected_step.description} | {sel_ltx}"
            )
        if next_step:
            next_ltx = next_step.expression.latex if next_step.expression else ""
            context_lines.append(f"Next Step ({next_step.title}): {next_step.description} | {next_ltx}")
        if selected_scene:
            context_lines.append(f"Scene Explanation / Narration: {selected_scene.narration.text}")

        prompt = "\n".join(context_lines) + f"\n\nStudent Question: {question}"

        llm_answer, provider_name = self.llm.generate_text(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.3,
            timeout=12.0,
        )

        if not llm_answer:
            llm_answer = self._build_deterministic_step_answer(
                question=question,
                solution=solution,
                selected_step=selected_step,
                prev_step=prev_step,
                next_step=next_step,
                selected_scene=selected_scene,
                language=lang,
            )
            provider_name = "deterministic_tutor"

        return AskAboutStepResponse(
            job_id=job_id,
            scene_id=selected_scene.scene_id if selected_scene else scene_id,
            step_id=selected_step.step_id if selected_step else resolved_step_id,
            question=question,
            answer=llm_answer,
            step_title=selected_step.title if selected_step else None,
            step_latex=(selected_step.expression.latex if (selected_step and selected_step.expression) else None),
            provider=provider_name,
        )

    @staticmethod
    def _build_deterministic_step_answer(
        question: str,
        solution: NormalizedSolution,
        selected_step: Optional[VerifiedStep],
        prev_step: Optional[VerifiedStep],
        next_step: Optional[VerifiedStep],
        selected_scene: Optional[SceneDefinition],
        language: LanguageCode,
    ) -> str:
        _ = question
        if selected_step is None:
            return (
                f"אנחנו פותרים את ${solution.problem_latex}$ כדי להגיע לפתרון המאומת ${solution.final_answer_latex}$."
                if language == LanguageCode.HE
                else f"We are solving ${solution.problem_latex}$ step by step to arrive at the verified solution ${solution.final_answer_latex}$."
            )

        sel_ltx = selected_step.expression.latex if selected_step.expression else ""
        rule = selected_step.rule_used or selected_step.title
        dom = solution.domain.value

        if language == LanguageCode.HE:
            parts = [f"בשלב **{selected_step.title}** (באמצעות {rule}), {selected_step.description}"]
            if sel_ltx:
                parts.append(f"הביטוי המתקבל הוא $${sel_ltx}$$.")
            elif selected_step.code_snippet:
                parts.append("קטע הקוד מממש בדיוק את הצעד האלגוריתמי הזה בצורה מאומתת.")
            if prev_step:
                parts.append(f"שלב זה ממשיך ישירות מהשלב הקודם (**{prev_step.title}**).")
            if next_step:
                parts.append(f"צעד זה מכין אותנו לשלב הבא: **{next_step.title}**, בדרך לפתרון הסופי ({solution.final_answer}).")
            return " ".join(parts)

        domain_bridge = {
            "physics": "keeping physical units and governing laws consistent",
            "computer_science": "preserving the algorithm's loop invariant and efficiency",
            "logic": "ensuring each deduction follows validly from the premises",
        }.get(dom, "keeping both sides mathematically equivalent")

        parts = [f"In **{selected_step.title}**, we apply **{rule}**: {selected_step.description}"]
        if sel_ltx:
            parts.append(f"This gives $${sel_ltx}$$.")
        elif selected_step.code_snippet:
            comp = solution.metadata.get("complexity") or {}
            t_c = comp.get("time")
            parts.append(
                f"This Python implementation executes cleanly"
                + (f" in {t_c} time." if t_c else ".")
            )
        if prev_step:
            prev_detail = f" (${prev_step.expression.latex}$)" if prev_step.expression else f" (**{prev_step.title}**)"
            parts.append(f"It follows directly from the previous step{prev_detail}, {domain_bridge}.")
        if next_step:
            parts.append(f"Doing this sets up the next move — **{next_step.title}** — leading directly to the verified result: `{solution.final_answer}`.")
        elif selected_scene and selected_scene.narration.text:
            parts.append(selected_scene.narration.text)
        return " ".join(parts)
