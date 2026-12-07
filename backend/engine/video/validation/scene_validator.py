r"""
Strict security & structural validator for the ThetaWise Scene DSL.

Enforces:
1. No arbitrary executable code or dangerous LaTeX primitives (\write18, \input, etc.).
2. Every referenced step_id exists in the verified NormalizedSolution.
3. All highlight targets and diagram edges point to valid element/node IDs.
4. No path traversal or absolute paths in ImagePrimitive asset_key.
5. Scene counts, durations, and video dimensions stay within safe resource limits.
"""

from __future__ import annotations

import re
from typing import List, Optional, Set

from pydantic import BaseModel, Field

from ..config import VideoEngineConfig, get_video_config
from ..models.scene_schema import (
    DiagramPrimitive,
    EquationPrimitive,
    EquationTransformPrimitive,
    GraphPrimitive,
    HighlightPrimitive,
    ImagePrimitive,
    SceneScript,
    TextPrimitive,
    VideoFormat,
    VisualPropPrimitive,
)
from ..models.solution_schema import NormalizedSolution


_DANGEROUS_LATEX_RE = re.compile(
    r"\\(?:write18|immediate|openout|openin|read|input|include|catcode|directlua|special|newwrite)\b",
    re.IGNORECASE,
)

_DANGEROUS_CODE_EXEC_RE = re.compile(
    r"(?:__import__\s*\(|os\.system\s*\(|subprocess\.|eval\s*\(|exec\s*\(|<\s*script\b|javascript:)",
    re.IGNORECASE,
)

_SAFE_GRAPH_EXPR_RE = re.compile(r"^[0-9a-zA-Z_+\-*/^().,\s]+$")


class SceneValidationResult(BaseModel):
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


def _check_safe_string(text: str, label: str, errors: List[str], check_latex: bool = False) -> None:
    if "\x00" in text:
        errors.append(f"{label} contains disallowed null byte.")
    if check_latex and _DANGEROUS_LATEX_RE.search(text):
        errors.append(f"{label} contains forbidden LaTeX command.")
    if _DANGEROUS_CODE_EXEC_RE.search(text):
        errors.append(f"{label} contains forbidden executable pattern.")


def validate_scene_script(
    script: SceneScript,
    solution: Optional[NormalizedSolution] = None,
    config: Optional[VideoEngineConfig] = None,
) -> SceneValidationResult:
    """
    Validates a SceneScript for security, schema integrity, resource limits,
    and strict provenance against a verified NormalizedSolution.
    """
    cfg = config or get_video_config()
    errors: List[str] = []
    warnings: List[str] = []

    if len(script.scenes) > cfg.max_scenes_per_lesson:
        errors.append(
            f"Scene count ({len(script.scenes)}) exceeds max_scenes_per_lesson ({cfg.max_scenes_per_lesson})."
        )

    if script.total_duration_sec > cfg.max_lesson_duration_sec:
        errors.append(
            f"Total duration ({script.total_duration_sec:.1f}s) exceeds max_lesson_duration_sec ({cfg.max_lesson_duration_sec:.1f}s)."
        )

    # Check format orientation consistency
    if script.video_format == VideoFormat.LANDSCAPE and script.width < script.height:
        errors.append(f"Landscape format must have width >= height (got {script.width}x{script.height}).")
    if script.video_format == VideoFormat.VERTICAL and script.height < script.width:
        errors.append(f"Vertical format must have height >= width (got {script.width}x{script.height}).")

    valid_step_ids: Optional[Set[str]] = set(solution.get_step_ids()) if solution is not None else None
    if solution is not None and script.solution_id != solution.solution_id:
        errors.append(
            f"SceneScript solution_id '{script.solution_id}' does not match NormalizedSolution '{solution.solution_id}'."
        )

    _check_safe_string(script.title, "SceneScript.title", errors, check_latex=True)

    for scene in script.scenes:
        _check_safe_string(scene.title, f"Scene[{scene.scene_id}].title", errors, check_latex=True)
        if scene.narration.text:
            _check_safe_string(scene.narration.text, f"Scene[{scene.scene_id}].narration", errors)

        # Verify step provenance
        if valid_step_ids is not None:
            for ref in scene.step_refs:
                if ref not in valid_step_ids:
                    errors.append(
                        f"Scene '{scene.scene_id}' references unknown step_id '{ref}' not in verified solution."
                    )

        element_ids = {el.id for el in scene.elements}

        for el in scene.elements:
            if valid_step_ids is not None and el.step_ref and el.step_ref not in valid_step_ids:
                errors.append(
                    f"Element '{el.id}' in scene '{scene.scene_id}' references unknown step_id '{el.step_ref}'."
                )

            if isinstance(el, TextPrimitive):
                _check_safe_string(el.content, f"Element[{el.id}].content", errors)
            elif isinstance(el, EquationPrimitive):
                _check_safe_string(el.latex, f"Element[{el.id}].latex", errors, check_latex=True)
            elif isinstance(el, EquationTransformPrimitive):
                _check_safe_string(el.from_latex, f"Element[{el.id}].from_latex", errors, check_latex=True)
                _check_safe_string(el.to_latex, f"Element[{el.id}].to_latex", errors, check_latex=True)
            elif isinstance(el, HighlightPrimitive):
                if el.target_element_id not in element_ids:
                    errors.append(
                        f"Highlight '{el.id}' in scene '{scene.scene_id}' targets missing element '{el.target_element_id}'."
                    )
            elif isinstance(el, DiagramPrimitive):
                node_ids = {n.id for n in el.nodes}
                for edge in el.edges:
                    if edge.source_id not in node_ids or edge.target_id not in node_ids:
                        errors.append(
                            f"Diagram '{el.id}' edge ({edge.source_id} -> {edge.target_id}) references missing node."
                        )
            elif isinstance(el, GraphPrimitive):
                for curve in el.curves:
                    if not _SAFE_GRAPH_EXPR_RE.match(curve.expression):
                        errors.append(
                            f"Graph '{el.id}' curve expression '{curve.expression}' contains unsafe characters."
                        )
            elif isinstance(el, ImagePrimitive):
                key = el.asset_key.replace("\\", "/")
                if key.startswith("/") or ".." in key.split("/") or ":" in key:
                    errors.append(
                        f"Image '{el.id}' asset_key '{el.asset_key}' violates safe relative storage path rules."
                    )
            elif isinstance(el, VisualPropPrimitive):
                if el.label:
                    _check_safe_string(el.label, f"Element[{el.id}].label", errors)
                if el.badge:
                    _check_safe_string(el.badge, f"Element[{el.id}].badge", errors)
                for it_idx, it in enumerate(el.items):
                    _check_safe_string(it, f"Element[{el.id}].items[{it_idx}]", errors)

        if not scene.elements:
            warnings.append(f"Scene '{scene.scene_id}' has no visual elements.")

    return SceneValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
