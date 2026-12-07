"""
Manim CE Scene Runner for the ThetaWise Scene DSL.

Invoked via subprocess by `ManimRenderer`. Reads a strictly validated
`SceneScript` JSON payload from `THETAWISE_SCENE_JSON` and renders either a
single scene (`THETAWISE_SCENE_INDEX`) or the full script using reusable
components in `manim_components.py`.

Never executes any LLM-generated code.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

_THIS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _THIS_DIR.parents[2]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from manim import (
    FadeIn,
    FadeOut,
    Mobject,
    MovingCameraScene,
    ReplacementTransform,
    TransformMatchingTex,
    VGroup,
    Write,
    config,
)

from engine.video.config import get_video_config
from engine.video.models.scene_schema import (
    AnimationType,
    ArrowPrimitive,
    CameraPrimitive,
    CodeBlockPrimitive,
    DiagramPrimitive,
    EquationPrimitive,
    EquationTransformPrimitive,
    GraphPrimitive,
    HighlightPrimitive,
    ImagePrimitive,
    MatrixPrimitive,
    NarrationPrimitive,
    SceneDefinition,
    SceneScript,
    ShapePrimitive,
    SubtitlePrimitive,
    TextPrimitive,
    TimelinePrimitive,
    TransitionPrimitive,
    TransitionType,
    VisualPropPrimitive,
)
from engine.video.renderers.manim_props import build_visual_prop_mobject
from engine.video.renderers.manim_components import (
    build_arrow_mobject,
    build_background_chrome,
    build_code_block_mobject,
    build_diagram_mobject,
    build_entrance_animation,
    build_equation_mobject,
    build_equation_transform_parts,
    build_graph_mobject,
    build_header_chrome,
    build_highlight_effect,
    build_image_mobject,
    build_matrix_mobject,
    build_secondary_animation,
    build_shape_mobject,
    build_text_mobject,
    build_timeline_mobject,
    norm_to_manim,
)
from engine.video.models.scene_schema import LayoutZone


class ThetaWiseDSLScene(MovingCameraScene):
    """Component-based Manim CE scene driven purely by validated Scene DSL JSON."""

    def construct(self) -> None:
        json_path = os.environ.get("THETAWISE_SCENE_JSON", "").strip()
        if not json_path or not os.path.isfile(json_path):
            raise FileNotFoundError(f"Scene DSL JSON file not found: '{json_path}'")

        raw_json = Path(json_path).read_text(encoding="utf-8")
        script = SceneScript.from_json(raw_json)
        storage_root = Path(os.environ.get("THETAWISE_STORAGE_ROOT", str(get_video_config().storage_root)))

        scene_idx_env = os.environ.get("THETAWISE_SCENE_INDEX", "").strip()
        if scene_idx_env != "":
            idx = int(scene_idx_env)
            scenes_to_render = [script.scenes[idx]]
        else:
            scenes_to_render = list(script.scenes)

        frame_w = float(config.frame_width)
        frame_h = float(config.frame_height)
        self.camera.background_color = script.style.background

        bg_chrome = build_background_chrome(script.style, frame_w, frame_h)
        self.add(bg_chrome)

        total_scenes = len(script.scenes)
        for scene in scenes_to_render:
            self._render_single_scene(scene, script, total_scenes, storage_root, frame_w, frame_h)

    def _render_single_scene(
        self,
        scene: SceneDefinition,
        script: SceneScript,
        total_scenes: int,
        storage_root: Path,
        frame_w: float,
        frame_h: float,
    ) -> None:
        elapsed = 0.0
        active_mobjects: List[Mobject] = []
        registry: Dict[str, Mobject] = {}

        # Reset camera frame for each scene
        self.camera.frame.move_to([0.0, 0.0, 0.0])
        self.camera.frame.set(width=frame_w)

        # Header chrome
        if scene.layout.show_header:
            header = build_header_chrome(
                title=scene.title,
                phase_label=scene.phase_label,
                scene_order=scene.order,
                total_scenes=total_scenes,
                style=script.style,
                frame_w=frame_w,
                frame_h=frame_h,
                show_progress_bar=scene.layout.show_progress_bar,
                show_step_badge=scene.layout.show_step_badge,
                rtl=scene.layout.rtl,
            )
            rt = min(0.4, max(0.15, scene.transition_in.duration))
            self.play(FadeIn(header, run_time=rt))
            elapsed += rt
            active_mobjects.append(header)

        # Render each element declaratively
        for el in scene.elements:
            if isinstance(el, (NarrationPrimitive, SubtitlePrimitive, TransitionPrimitive)):
                continue

            if isinstance(el, CameraPrimitive):
                dest = norm_to_manim(el.target, LayoutZone.CENTER, frame_w, frame_h)
                rt = max(0.2, min(el.duration, 3.0))
                self.play(
                    self.camera.frame.animate(run_time=rt).set(width=frame_w / max(0.3, el.zoom)).move_to(dest)
                )
                elapsed += rt
                continue

            if isinstance(el, EquationTransformPrimitive):
                from_mob, to_mob, badge = build_equation_transform_parts(el, script.style, frame_w, frame_h)
                if badge is not None:
                    self.play(FadeIn(badge, run_time=0.35))
                    elapsed += 0.35
                    active_mobjects.append(badge)

                self.play(Write(from_mob, run_time=0.65))
                elapsed += 0.65
                self.wait(0.25)
                elapsed += 0.25

                if el.transform_style == "stack" or el.keep_source_visible:
                    self.play(FadeIn(to_mob, run_time=0.75))
                    elapsed += 0.75
                    active_mobjects.extend([from_mob, to_mob])
                else:
                    try:
                        self.play(TransformMatchingTex(from_mob, to_mob, run_time=0.9))
                    except Exception:
                        self.play(ReplacementTransform(from_mob, to_mob, run_time=0.9))
                    elapsed += 0.9
                    active_mobjects.append(to_mob)

                registry[el.id] = to_mob
                continue

            if isinstance(el, HighlightPrimitive):
                target = registry.get(el.target_element_id)
                if target is not None:
                    anim_fx, added = build_highlight_effect(el, target)
                    self.play(anim_fx)
                    elapsed += 0.8
                    if added is not None:
                        active_mobjects.append(added)
                        registry[el.id] = added
                continue

            mob: Optional[Mobject] = None
            if isinstance(el, TextPrimitive):
                mob = build_text_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, EquationPrimitive):
                mob = build_equation_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, ArrowPrimitive):
                mob = build_arrow_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, GraphPrimitive):
                mob = build_graph_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, DiagramPrimitive):
                mob = build_diagram_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, ShapePrimitive):
                mob = build_shape_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, MatrixPrimitive):
                mob = build_matrix_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, CodeBlockPrimitive):
                mob = build_code_block_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, TimelinePrimitive):
                mob = build_timeline_mobject(el, script.style, frame_w, frame_h)
            elif isinstance(el, ImagePrimitive):
                mob = build_image_mobject(el, storage_root, frame_w, frame_h)
            elif isinstance(el, VisualPropPrimitive):
                mob = build_visual_prop_mobject(el, script.style, frame_w, frame_h)

            if mob is None:
                continue

            first_anim = el.animations[0] if el.animations else None
            ent_anim = build_entrance_animation(mob, first_anim)
            ent_rt = float(getattr(ent_anim, "run_time", 0.6))
            self.play(ent_anim)
            elapsed += ent_rt

            # Play any additional declarative animations (move, scale, rotate, highlight, fade_out)
            for extra_anim in el.animations[1:]:
                sec = build_secondary_animation(mob, extra_anim, frame_w, frame_h)
                if sec is not None:
                    self.play(sec)
                    elapsed += max(0.15, min(extra_anim.duration, 6.0))

            active_mobjects.append(mob)
            registry[el.id] = mob

        # Apply scene-level camera zoom/pan if requested
        if abs(scene.camera.zoom - 1.0) > 1e-3 or abs(scene.camera.center.x) > 1e-3 or abs(scene.camera.center.y) > 1e-3:
            dest = norm_to_manim(scene.camera.center, LayoutZone.CENTER, frame_w, frame_h)
            rt = max(0.25, min(scene.camera.pan_duration, 3.0))
            self.play(
                self.camera.frame.animate(run_time=rt)
                .set(width=frame_w / max(0.3, scene.camera.zoom))
                .move_to(dest)
            )
            elapsed += rt

        # Exact duration padding so audio sync aligns accurately with scene boundaries
        exit_dur = min(0.45, max(0.0, scene.transition_out.duration)) if scene.transition_out.type != TransitionType.NONE else 0.0
        remaining = max(0.2, scene.duration_sec - elapsed - exit_dur)
        self.wait(remaining)

        if active_mobjects and exit_dur > 0.0:
            self.play(FadeOut(VGroup(*active_mobjects), run_time=exit_dur))
        elif active_mobjects:
            self.remove(*active_mobjects)
