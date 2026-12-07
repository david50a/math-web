"""
Scene Planner
=============

Converts a verified `LessonPlan` + `NormalizedSolution` into a strictly
validated, renderer-independent `SceneScript` (ThetaWise Scene DSL).
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional

from ..config import VideoEngineConfig, get_video_config
from ..models.lesson_schema import LanguageCode, LessonBeat, LessonPlan, PedagogicalBeatType
from ..models.scene_schema import (
    AnimationConfig,
    AnimationType,
    CodeBlockPrimitive,
    DiagramEdge,
    DiagramNode,
    DiagramPrimitive,
    EquationPrimitive,
    EquationTransformPrimitive,
    GraphFunctionCurve,
    GraphPointMarker,
    GraphPrimitive,
    HighlightPrimitive,
    LayoutConfig,
    LayoutZone,
    MatrixPrimitive,
    NarrationCue,
    Position2D,
    RendererBackend,
    SceneDefinition,
    SceneElement,
    SceneRendererConfig,
    SceneScript,
    StylePalette,
    TextPrimitive,
    TransitionConfig,
    TransitionType,
    VideoFormat,
)
from ..models.solution_schema import NormalizedSolution, VerifiedStep
from ..validation.scene_validator import validate_scene_script
from .narration_planner import condense_visual_narration
from .visual_storyboard import VisualStoryboardPlanner


STYLE_PALETTES: Dict[str, StylePalette] = {
    "executive": StylePalette(
        theme_name="executive",
        background="#090B10",
        surface="#11141B",
        surface_border="#1F2633",
        primary="#3B82F6",
        secondary="#60A5FA",
        accent="#F59E0B",
        success="#10B981",
        warning="#F59E0B",
        danger="#EF4444",
        text_primary="#F4F6FA",
        text_muted="#8B949E",
    ),
    "thetawise_dark": StylePalette(),
    "chalkboard": StylePalette(
        theme_name="chalkboard",
        background="#0E1712",
        surface="#14231B",
        surface_border="#2A4435",
        primary="#FBBF24",
        secondary="#34D399",
        accent="#FDE047",
        success="#4ADE80",
        text_primary="#F5F5ED",
        text_muted="#A7B8AD",
    ),
    "blueprint": StylePalette(
        theme_name="blueprint",
        background="#071326",
        surface="#0D1E3B",
        surface_border="#1E3A5F",
        primary="#38BDF8",
        secondary="#818CF8",
        accent="#FDE047",
        success="#34D399",
        text_primary="#E0F2FE",
        text_muted="#7DD3FC",
    ),
    "light_academic": StylePalette(
        theme_name="light_academic",
        background="#0F172A",
        surface="#1E293B",
        surface_border="#334155",
        primary="#60A5FA",
        secondary="#C084FC",
        accent="#FBBF24",
        success="#4ADE80",
        text_primary="#F8FAFC",
        text_muted="#CBD5E1",
    ),
}


def get_style_palette(style_name: str = "thetawise_dark") -> StylePalette:
    return STYLE_PALETTES.get(style_name, STYLE_PALETTES["thetawise_dark"]).model_copy(deep=True)


class ScenePlanner:
    """Compiles a LessonPlan into a validated SceneScript for Manim/Remotion."""

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()
        self.storyboard = VisualStoryboardPlanner()

    def build_scene_script(
        self,
        lesson_plan: LessonPlan,
        solution: NormalizedSolution,
        video_format: VideoFormat = VideoFormat.LANDSCAPE,
        quality: str = "high",
        style_name: str = "thetawise_dark",
        enable_remotion: bool = False,
    ) -> SceneScript:
        preset = self.config.get_resolution(video_format.value, quality)
        style = get_style_palette(style_name)
        is_rtl = lesson_plan.language == LanguageCode.HE
        is_vertical = video_format == VideoFormat.VERTICAL

        step_map: Dict[str, VerifiedStep] = {s.step_id: s for s in solution.steps}
        scenes: List[SceneDefinition] = []
        total_beats = len(lesson_plan.beats)
        step_counter = 0

        for idx, beat in enumerate(lesson_plan.beats, start=1):
            if beat.beat_type == PedagogicalBeatType.STEP_EXPLANATION:
                step_counter += 1
            scene = self._beat_to_scene(
                beat=beat,
                order=idx,
                step_order_in_steps=step_counter,
                total_beats=total_beats,
                solution=solution,
                step_map=step_map,
                style=style,
                is_rtl=is_rtl,
                is_vertical=is_vertical,
                language=lesson_plan.language.value,
                enable_remotion=enable_remotion,
            )
            scenes.append(scene)

        script = SceneScript(
            script_id=f"scr_{uuid.uuid4().hex[:12]}",
            lesson_id=lesson_plan.lesson_id,
            solution_id=solution.solution_id,
            title=lesson_plan.title[:220],
            domain=solution.domain.value,
            language=lesson_plan.language.value,  # type: ignore[arg-type]
            video_format=video_format,
            width=preset.width,
            height=preset.height,
            fps=preset.fps,
            style=style,
            scenes=scenes,
            metadata={
                "explanation_level": lesson_plan.explanation_level.value,
                "planner_source": lesson_plan.planner_source,
                "method_used": solution.method_used,
            },
        ).recalculate_timeline()

        # Respect optional target duration proportionally if requested
        if lesson_plan.target_duration_sec is not None and script.total_duration_sec > 0:
            ratio = lesson_plan.target_duration_sec / script.total_duration_sec
            if 0.65 <= ratio <= 1.6:
                for sc in script.scenes:
                    sc.duration_sec = round(max(sc.min_duration_sec, min(sc.max_duration_sec, sc.duration_sec * ratio)), 2)
                script.recalculate_timeline()

        val = validate_scene_script(script, solution=solution, config=self.config)
        if not val.is_valid:
            raise ValueError(f"Generated SceneScript failed validation: {'; '.join(val.errors)}")

        return script

    @staticmethod
    def _is_prose_statement(text: str) -> bool:
        """Returns True if `text` is a natural-language sentence rather than a LaTeX formula."""
        s = (text or "").strip()
        if not s:
            return True
        if any(tok in s for tok in ("\\frac", "\\sqrt", "\\int", "\\sum", "\\begin{", "\\left", "\\right", "^", "_")):
            return len(s.split()) > 10
        words = [w for w in s.split() if any(ch.isalpha() for ch in w)]
        return len(words) >= 5 or len(s) > 48

    @staticmethod
    def _domain_kicker(domain: str, is_rtl: bool) -> str:
        if is_rtl:
            labels = {
                "physics": "שיעור פיזיקה — QED Solve",
                "computer_science": "שיעור קוד ואלגוריתמים — QED Solve",
                "logic": "שיעור לוגיקה פורמלית — QED Solve",
            }
            return labels.get(domain, "שיעור וידאו — QED Solve")
        labels = {
            "physics": "QED Solve • Physics Studio",
            "computer_science": "QED Solve • Coding & Algorithms",
            "logic": "QED Solve • Formal Logic Studio",
        }
        return labels.get(domain, "QED Solve Video Lesson")

    @staticmethod
    def _build_diagram_primitive(
        el_id: str,
        raw_nodes: List[dict],
        raw_edges: List[dict],
        domain: str,
        style: StylePalette,
        step_ref: Optional[str] = None,
        title: Optional[str] = None,
        position: Optional[Position2D] = None,
    ) -> DiagramPrimitive:
        palette_cycle = [style.primary, style.accent, style.success, style.secondary]
        nodes: List[DiagramNode] = []
        for idx, nd in enumerate(raw_nodes[:5]):
            lbl = str(nd.get("label") or f"Node {idx + 1}").strip()[:36]
            shape = str(nd.get("shape") or ("pill" if idx == 1 else "box"))
            if shape not in ("box", "circle", "pill", "diamond"):
                shape = "box"
            nodes.append(
                DiagramNode(
                    id=str(nd.get("id") or f"n{idx + 1}"),
                    label=lbl,
                    shape=shape,  # type: ignore[arg-type]
                    color=nd.get("color") or palette_cycle[idx % len(palette_cycle)],
                )
            )
        valid_ids = {n.id for n in nodes}
        edges: List[DiagramEdge] = []
        for ed in raw_edges[:6]:
            src = str(ed.get("source_id") or "")
            dst = str(ed.get("target_id") or "")
            if src in valid_ids and dst in valid_ids:
                edges.append(
                    DiagramEdge(
                        source_id=src,
                        target_id=dst,
                        label=str(ed.get("label"))[:20] if ed.get("label") else None,
                        directed=bool(ed.get("directed", True)),
                        dashed=bool(ed.get("dashed", False)),
                    )
                )
        dtype_map = {
            "physics": "force",
            "computer_science": "flowchart",
            "logic": "tree",
        }
        return DiagramPrimitive(
            id=el_id,
            diagram_type=dtype_map.get(domain, "flowchart"),  # type: ignore[arg-type]
            nodes=nodes,
            edges=edges,
            title=title,
            position=position or Position2D(x=0.0, y=0.08),
            step_ref=step_ref,
            animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.85)],
        )

    def _beat_to_scene(
        self,
        beat: LessonBeat,
        order: int,
        step_order_in_steps: int,
        total_beats: int,
        solution: NormalizedSolution,
        step_map: Dict[str, VerifiedStep],
        style: StylePalette,
        is_rtl: bool,
        is_vertical: bool,
        language: str,
        enable_remotion: bool,
    ) -> SceneDefinition:
        elements: List[SceneElement] = []
        primary_step = step_map.get(beat.referenced_step_ids[0]) if beat.referenced_step_ids else None
        primary_directive = beat.visual_directives[0] if beat.visual_directives else None
        visual_kind = primary_directive.visual_kind if primary_directive else "equation_display"
        dom = solution.domain.value
        lang_enum = LanguageCode.HE if is_rtl else LanguageCode.EN

        # Build animated VisualProp storyboard elements whenever this problem has visual objects/motion/structures
        sb_visuals = self.storyboard.build_beat_visuals(
            beat=beat,
            step_order_in_steps=step_order_in_steps,
            solution=solution,
            primary_step=primary_step,
            style=style,
            language=lang_enum,
            is_vertical=is_vertical,
        )

        # Choose renderer backend (Remotion for title/prior/outro motion graphics when enabled and no custom Manim props)
        backend = RendererBackend.MANIM
        if (
            enable_remotion
            and not (sb_visuals and sb_visuals.elements)
            and beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.CONCEPT_RECALL)
        ):
            backend = RendererBackend.REMOTION

        layout_template = "centered"
        phase_label = f"{order} / {total_beats}"

        # ── INTRO ────────────────────────────────────────────────────────────
        if beat.beat_type == PedagogicalBeatType.INTRO:
            layout_template = "title_card"
            elements.append(
                TextPrimitive(
                    id=f"{beat.beat_id}_kicker",
                    content=self._domain_kicker(dom, is_rtl),
                    font_size=22,
                    weight="semibold",
                    color=style.primary,
                    position=Position2D(x=0.0, y=0.68 if (sb_visuals and sb_visuals.elements) else 0.40),
                    rtl=is_rtl,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                )
            )
            if sb_visuals and sb_visuals.elements and sb_visuals.replaces_default_visual:
                elements.extend(sb_visuals.elements)
            else:
                intro_formula = beat.key_formula_latex or solution.problem_latex
                if dom in ("physics", "computer_science", "logic") and self._is_prose_statement(intro_formula):
                    elements.append(
                        TextPrimitive(
                            id=f"{beat.beat_id}_prompt",
                            content=solution.problem_input[:130],
                            font_size=26 if not is_vertical else 22,
                            weight="semibold",
                            badge_style=True,
                            color=style.text_primary,
                            position=Position2D(x=0.0, y=0.02),
                            rtl=is_rtl,
                            step_ref=primary_step.step_id if primary_step else None,
                            animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.8)],
                        )
                    )
                else:
                    elements.append(
                        EquationPrimitive(
                            id=f"{beat.beat_id}_eq",
                            latex=intro_formula,
                            font_size=48 if not is_vertical else 40,
                            framed=True,
                            frame_color=style.primary,
                            position=Position2D(x=0.0, y=0.02),
                            step_ref=primary_step.step_id if primary_step else None,
                            animations=[AnimationConfig(type=AnimationType.WRITE, duration=0.9)],
                        )
                    )
                if sb_visuals and sb_visuals.elements:
                    elements.extend(sb_visuals.elements)
            badge_text = solution.method_used
            if dom == "computer_science" and isinstance(solution.metadata.get("complexity"), dict):
                comp = solution.metadata["complexity"]
                badge_text = f"{solution.method_used} • Time {comp.get('time', 'O(n)')}"
            elements.append(
                TextPrimitive(
                    id=f"{beat.beat_id}_method",
                    content=badge_text[:68],
                    font_size=20,
                    color=style.accent,
                    badge_style=True,
                    position=Position2D(x=0.0, y=-0.68 if (sb_visuals and sb_visuals.elements) else -0.45),
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                )
            )

        # ── CONCEPT RECALL ───────────────────────────────────────────────────
        elif beat.beat_type == PedagogicalBeatType.CONCEPT_RECALL:
            layout_template = "title_card"
            if sb_visuals and sb_visuals.elements:
                elements.extend(sb_visuals.elements)
                elements.append(
                    TextPrimitive(
                        id=f"{beat.beat_id}_body",
                        content=(beat.on_screen_summary or beat.teacher_narration[:120])[:120],
                        font_size=20,
                        badge_style=True,
                        color=style.secondary,
                        zone=LayoutZone.BOTTOM,
                        position=Position2D(x=0.0, y=-0.62),
                        rtl=is_rtl,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.6)],
                    )
                )
            else:
                elements.append(
                    TextPrimitive(
                        id=f"{beat.beat_id}_body",
                        content=beat.on_screen_summary or beat.teacher_narration[:160],
                        font_size=26,
                        badge_style=True,
                        color=style.secondary,
                        position=Position2D(x=0.0, y=0.0),
                        rtl=is_rtl,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.7)],
                    )
                )

        # ── VISUAL INTUITION (Graph for Math/Physics OR Structured Diagram for Physics/CS/Logic)
        elif beat.beat_type == PedagogicalBeatType.VISUAL_INTUITION and solution.graph_spec is not None:
            layout_template = "graph_focus"
            gs = solution.graph_spec
            curves = [
                GraphFunctionCurve(
                    expression=gs.expression,
                    label_latex=gs.latex_label or None,
                    color=style.primary,
                )
            ]
            if gs.secondary_expression:
                curves.append(
                    GraphFunctionCurve(
                        expression=gs.secondary_expression,
                        label_latex=gs.secondary_label or None,
                        color=style.danger,
                    )
                )
            pts = [
                GraphPointMarker(
                    x=float(pt["x"]),
                    y=float(pt["y"]),
                    label=str(pt.get("label") or ""),
                    color=style.success if pt.get("kind") == "root" else style.accent,
                )
                for pt in gs.key_points
                if "x" in pt and "y" in pt
            ]
            y_rng = gs.y_range if gs.y_range is not None else (-5.0, 8.0)
            elements.append(
                GraphPrimitive(
                    id=f"{beat.beat_id}_graph",
                    x_range=gs.x_range,
                    y_range=y_rng,
                    curves=curves,
                    points=pts,
                    position=Position2D(x=0.0 if is_vertical else -0.28, y=0.14 if is_vertical else -0.02),
                    step_ref=primary_step.step_id if primary_step else None,
                    animations=[AnimationConfig(type=AnimationType.DRAW, duration=1.0)],
                )
            )
            if self._is_prose_statement(solution.final_answer_latex):
                elements.append(
                    TextPrimitive(
                        id=f"{beat.beat_id}_ans",
                        content=solution.final_answer[:64],
                        font_size=24,
                        weight="bold",
                        badge_style=True,
                        color=style.success,
                        position=Position2D(x=0.0 if is_vertical else 0.52, y=-0.52 if is_vertical else 0.05),
                        step_ref=primary_step.step_id if primary_step else None,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.7)],
                    )
                )
            else:
                elements.append(
                    EquationPrimitive(
                        id=f"{beat.beat_id}_ans",
                        latex=solution.final_answer_latex,
                        font_size=34,
                        framed=True,
                        frame_color=style.success,
                        position=Position2D(x=0.0 if is_vertical else 0.52, y=-0.52 if is_vertical else 0.05),
                        step_ref=primary_step.step_id if primary_step else None,
                        animations=[AnimationConfig(type=AnimationType.WRITE, duration=0.7)],
                    )
                )

        elif beat.beat_type == PedagogicalBeatType.VISUAL_INTUITION and sb_visuals and sb_visuals.elements:
            layout_template = "centered"
            elements.extend(sb_visuals.elements)
            elements.append(
                TextPrimitive(
                    id=f"{beat.beat_id}_vis_note",
                    content=(beat.on_screen_summary or solution.final_answer)[:110],
                    font_size=20,
                    color=style.success,
                    badge_style=True,
                    rtl=is_rtl,
                    zone=LayoutZone.BOTTOM,
                    position=Position2D(x=0.0, y=-0.64),
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.6)],
                )
            )

        elif beat.beat_type == PedagogicalBeatType.VISUAL_INTUITION and isinstance(solution.metadata.get("visual_diagram"), dict):
            layout_template = "centered"
            vdiag = solution.metadata["visual_diagram"]
            elements.append(
                self._build_diagram_primitive(
                    el_id=f"{beat.beat_id}_vis_diag",
                    raw_nodes=vdiag.get("nodes") or [],
                    raw_edges=vdiag.get("edges") or [],
                    domain=dom,
                    style=style,
                    step_ref=primary_step.step_id if primary_step else None,
                    title=beat.title[:48],
                    position=Position2D(x=0.0, y=0.12),
                )
            )
            summary_pill = beat.on_screen_summary or solution.final_answer[:90]
            if dom == "computer_science" and isinstance(solution.metadata.get("complexity"), dict):
                comp = solution.metadata["complexity"]
                summary_pill = f"Time: {comp.get('time', 'O(n)')}  |  Space: {comp.get('space', 'O(n)')}"
            elements.append(
                TextPrimitive(
                    id=f"{beat.beat_id}_vis_note",
                    content=summary_pill[:110],
                    font_size=21,
                    color=style.success,
                    badge_style=True,
                    rtl=is_rtl,
                    zone=LayoutZone.BOTTOM,
                    position=Position2D(x=0.0, y=-0.58),
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.6)],
                )
            )

        # ── CONCLUSION ───────────────────────────────────────────────────────
        elif beat.beat_type == PedagogicalBeatType.CONCLUSION:
            layout_template = "summary"
            if sb_visuals and sb_visuals.elements and sb_visuals.replaces_default_visual:
                elements.extend(sb_visuals.elements)
            else:
                ans_el_id = f"{beat.beat_id}_final_eq"
                if dom in ("physics", "computer_science", "logic") and self._is_prose_statement(solution.final_answer_latex):
                    elements.append(
                        TextPrimitive(
                            id=ans_el_id,
                            content=solution.final_answer[:120],
                            font_size=30 if not is_vertical else 24,
                            weight="bold",
                            badge_style=True,
                            color=style.success,
                            rtl=is_rtl,
                            position=Position2D(x=0.0, y=0.10),
                            step_ref=primary_step.step_id if primary_step else None,
                            animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.8)],
                        )
                    )
                else:
                    elements.append(
                        EquationPrimitive(
                            id=ans_el_id,
                            latex=solution.final_answer_latex,
                            font_size=50 if not is_vertical else 40,
                            framed=True,
                            frame_color=style.success,
                            color=style.success,
                            position=Position2D(x=0.0, y=0.10),
                            step_ref=primary_step.step_id if primary_step else None,
                            animations=[AnimationConfig(type=AnimationType.WRITE, duration=0.8)],
                        )
                    )
                elements.append(
                    HighlightPrimitive(
                        id=f"{beat.beat_id}_hl",
                        target_element_id=ans_el_id,
                        style="circumscribe",
                        highlight_color=style.success,
                    )
                )
            elements.append(
                TextPrimitive(
                    id=f"{beat.beat_id}_verified",
                    content=("מאומת ✓  " if is_rtl else "Verified ✓  ") + solution.verification.summary[:90],
                    font_size=20,
                    color=style.success,
                    badge_style=True,
                    rtl=is_rtl,
                    position=Position2D(x=0.0, y=-0.64 if (sb_visuals and sb_visuals.elements) else -0.48),
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                )
            )

        # ── STEP EXPLANATION (Storyboard Props, Matrix, Code, Diagram, Equation) ──
        else:
            if sb_visuals and sb_visuals.elements and sb_visuals.replaces_default_visual:
                elements.extend(sb_visuals.elements)
            elif visual_kind == "matrix_transform" and primary_step and primary_step.matrix_data:
                str_rows = [[str(cell) for cell in row] for row in primary_step.matrix_data.rows]
                elements.append(
                    MatrixPrimitive(
                        id=f"{beat.beat_id}_mat",
                        rows=str_rows,
                        label=primary_step.matrix_data.label,
                        position=Position2D(x=0.0, y=0.08),
                        step_ref=primary_step.step_id,
                        animations=[AnimationConfig(type=AnimationType.WRITE, duration=0.9)],
                    )
                )
            elif visual_kind == "code_trace" and primary_step and primary_step.code_snippet:
                hl_lines = [
                    int(ln)
                    for ln in (primary_step.metadata.get("highlight_lines") or [])
                    if isinstance(ln, int) and ln > 0
                ]
                elements.append(
                    CodeBlockPrimitive(
                        id=f"{beat.beat_id}_code",
                        language="python",
                        code=primary_step.code_snippet,
                        highlight_lines=hl_lines,
                        title=beat.title,
                        position=Position2D(x=0.0, y=0.08),
                        step_ref=primary_step.step_id,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.8)],
                    )
                )
            elif visual_kind == "diagram" and primary_step and primary_step.metadata.get("diagram_nodes"):
                elements.append(
                    self._build_diagram_primitive(
                        el_id=f"{beat.beat_id}_diag",
                        raw_nodes=primary_step.metadata.get("diagram_nodes") or [],
                        raw_edges=primary_step.metadata.get("diagram_edges") or [],
                        domain=dom,
                        style=style,
                        step_ref=primary_step.step_id,
                        title=beat.title[:48],
                        position=Position2D(x=0.0, y=0.10),
                    )
                )
            elif visual_kind == "equation_transform" and beat.previous_formula_latex and beat.key_formula_latex and not self._is_prose_statement(beat.key_formula_latex):
                elements.append(
                    EquationTransformPrimitive(
                        id=f"{beat.beat_id}_transform",
                        from_latex=beat.previous_formula_latex,
                        to_latex=beat.key_formula_latex,
                        rule_label=primary_directive.rule_name if primary_directive else None,
                        font_size=44 if not is_vertical else 36,
                        transform_style="morph",
                        position=Position2D(x=0.0, y=0.10),
                        step_ref=primary_step.step_id if primary_step else None,
                    )
                )
                elements.append(
                    HighlightPrimitive(
                        id=f"{beat.beat_id}_hl",
                        target_element_id=f"{beat.beat_id}_transform",
                        style="box",
                        highlight_color=style.accent,
                    )
                )
            elif beat.key_formula_latex and not self._is_prose_statement(beat.key_formula_latex):
                elements.append(
                    EquationPrimitive(
                        id=f"{beat.beat_id}_eq",
                        latex=beat.key_formula_latex,
                        font_size=44 if not is_vertical else 36,
                        framed=True,
                        frame_color=style.success if visual_kind == "highlight_formula" else style.primary,
                        label=primary_directive.rule_name if (primary_directive and primary_directive.show_rule_callout) else None,
                        position=Position2D(x=0.0, y=0.10),
                        step_ref=primary_step.step_id if primary_step else None,
                        animations=[AnimationConfig(type=AnimationType.WRITE, duration=0.85)],
                    )
                )
                if visual_kind == "highlight_formula":
                    elements.append(
                        HighlightPrimitive(
                            id=f"{beat.beat_id}_hl",
                            target_element_id=f"{beat.beat_id}_eq",
                            style="glow",
                            highlight_color=style.success,
                        )
                    )
            else:
                # Structured multi-node diagram fallback using step rule & title (never a bare single box)
                rule_lbl = (primary_step.rule_used if primary_step and primary_step.rule_used else beat.title)[:28]
                content_lbl = (beat.key_formula_latex or beat.on_screen_summary or beat.title)[:34]
                elements.append(
                    self._build_diagram_primitive(
                        el_id=f"{beat.beat_id}_diag",
                        raw_nodes=[
                            {"id": "n1", "label": beat.title[:28], "shape": "box"},
                            {"id": "n2", "label": content_lbl, "shape": "pill"},
                        ],
                        raw_edges=[
                            {"source_id": "n1", "target_id": "n2", "label": rule_lbl[:18], "directed": True},
                        ],
                        domain=dom,
                        style=style,
                        step_ref=primary_step.step_id if primary_step else None,
                        position=Position2D(x=0.0, y=0.10),
                    )
                )

            # Bottom on-screen summary note card
            if beat.on_screen_summary:
                elements.append(
                    TextPrimitive(
                        id=f"{beat.beat_id}_note",
                        content=beat.on_screen_summary[:140],
                        font_size=20 if not is_vertical else 18,
                        color=style.text_primary,
                        badge_style=True,
                        rtl=is_rtl,
                        zone=LayoutZone.BOTTOM,
                        position=Position2D(x=0.0, y=-0.68),
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                    )
                )

        # Choose concise show-don't-tell narration when visual props are on screen
        final_narration = (
            sb_visuals.narration_override
            if (sb_visuals and sb_visuals.narration_override)
            else (
                condense_visual_narration(beat.teacher_narration, lang_enum)
                if (sb_visuals and sb_visuals.elements)
                else beat.teacher_narration
            )
        )

        # Estimate initial duration (later replaced by actual probed audio duration in Phase 5!)
        word_count = max(1, len(final_narration.split()))
        est_dur = max(beat.min_duration_sec, round(word_count / 2.4 + beat.pause_after_sec + 0.8, 2))

        return SceneDefinition(
            scene_id=f"scene_{order:02d}_{beat.beat_id}",
            order=order,
            title=beat.title,
            phase_label=phase_label,
            duration_sec=min(est_dur, 30.0),
            min_duration_sec=beat.min_duration_sec,
            max_duration_sec=60.0,
            elements=elements,
            narration=NarrationCue(
                text=final_narration,
                language=language,  # type: ignore[arg-type]
                pause_after_sec=beat.pause_after_sec,
            ),
            layout=LayoutConfig(
                template=layout_template,  # type: ignore[arg-type]
                show_header=(beat.beat_type != PedagogicalBeatType.INTRO),
                show_progress_bar=True,
                show_step_badge=True,
                rtl=is_rtl,
            ),
            renderer=SceneRendererConfig(
                backend=backend,
                fallback_backend=RendererBackend.MANIM,
            ),
            transition_in=TransitionConfig(type=TransitionType.FADE, duration=0.35),
            transition_out=TransitionConfig(type=TransitionType.FADE, duration=0.35),
            step_refs=list(beat.referenced_step_ids),
            metadata={"beat_type": beat.beat_type.value, "beat_id": beat.beat_id},
        )
