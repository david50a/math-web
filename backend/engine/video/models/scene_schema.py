"""
ThetaWise Scene DSL (Domain-Specific Language)
==============================================

Renderer-independent, strictly Pydantic-validated declarative scene specification.
Shared across Manim CE, Remotion, Audio Sync, Subtitle Renderer, and FFmpeg Composer.

Security invariant:
    The Scene DSL contains ONLY declarative visual primitives, coordinates,
    styling tokens, timing, and animation enums. Arbitrary executable Python
    or JavaScript code is strictly forbidden.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ─────────────────────────────────────────────────────────────────────────────
# Core Enums & Value Objects
# ─────────────────────────────────────────────────────────────────────────────

class VideoFormat(str, Enum):
    LANDSCAPE = "landscape"  # 1920x1080 (16:9)
    VERTICAL = "vertical"    # 1080x1920 (9:16)


class RendererBackend(str, Enum):
    MANIM = "manim"
    REMOTION = "remotion"
    HYBRID = "hybrid"


class AnimationType(str, Enum):
    FADE_IN = "fade_in"
    FADE_OUT = "fade_out"
    WRITE = "write"
    TRANSFORM = "transform"
    MOVE = "move"
    SCALE = "scale"
    ROTATE = "rotate"
    HIGHLIGHT = "highlight"
    DRAW = "draw"
    MORPH = "morph"
    CAMERA_MOVE = "camera_move"


class TransitionType(str, Enum):
    NONE = "none"
    FADE = "fade"
    CROSSFADE = "crossfade"
    SLIDE_LEFT = "slide_left"
    SLIDE_RIGHT = "slide_right"
    WIPE = "wipe"
    ZOOM = "zoom"


class LayoutZone(str, Enum):
    CENTER = "center"
    TOP = "top"
    BOTTOM = "bottom"
    LEFT = "left"
    RIGHT = "right"
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"
    FULLSCREEN = "fullscreen"


class Position2D(BaseModel):
    """Normalized canvas coordinates: x in [-1.0, 1.0], y in [-1.0, 1.0]."""

    x: float = Field(default=0.0, ge=-1.5, le=1.5)
    y: float = Field(default=0.0, ge=-1.5, le=1.5)


class StylePalette(BaseModel):
    """Reusable visual theme tokens consumed identically by Manim and Remotion."""

    theme_name: str = Field(default="thetawise_dark")
    background: str = Field(default="#0B0F17")
    surface: str = Field(default="#131A26")
    surface_border: str = Field(default="#243044")
    primary: str = Field(default="#38BDF8")
    secondary: str = Field(default="#A78BFA")
    accent: str = Field(default="#FDE047")
    success: str = Field(default="#4ADE80")
    warning: str = Field(default="#FB923C")
    danger: str = Field(default="#FB7185")
    text_primary: str = Field(default="#F8FAFC")
    text_muted: str = Field(default="#94A3B8")
    font_family: str = Field(default="Inter")
    mono_font_family: str = Field(default="JetBrains Mono")


class AnimationConfig(BaseModel):
    """Declarative animation timing and parameters attached to an element."""

    type: AnimationType
    start_time: float = Field(default=0.0, ge=0.0, le=300.0)
    duration: float = Field(default=0.8, gt=0.0, le=30.0)
    easing: Literal["linear", "ease_in", "ease_out", "ease_in_out", "spring"] = "ease_in_out"
    target_position: Optional[Position2D] = None
    scale_factor: Optional[float] = Field(default=None, gt=0.05, le=10.0)
    rotation_deg: Optional[float] = Field(default=None, ge=-720.0, le=720.0)
    highlight_color: Optional[str] = None


class TransitionConfig(BaseModel):
    """Scene entrance or exit transition."""

    type: TransitionType = TransitionType.FADE
    duration: float = Field(default=0.5, ge=0.0, le=5.0)


class CameraConfig(BaseModel):
    """Virtual 2D camera state for zoom/pan across mathematical diagrams."""

    zoom: float = Field(default=1.0, ge=0.25, le=4.0)
    center: Position2D = Field(default_factory=Position2D)
    pan_duration: float = Field(default=0.8, ge=0.0, le=15.0)


class LayoutConfig(BaseModel):
    """High-level scene layout strategy."""

    template: Literal["centered", "split_horizontal", "split_vertical", "graph_focus", "title_card", "summary"] = "centered"
    padding: float = Field(default=0.06, ge=0.0, le=0.25)
    show_header: bool = True
    show_progress_bar: bool = True
    show_step_badge: bool = True
    rtl: bool = False


class SceneRendererConfig(BaseModel):
    """Renderer routing and quality overrides for a single scene."""

    backend: RendererBackend = RendererBackend.MANIM
    fallback_backend: Optional[RendererBackend] = RendererBackend.MANIM
    transparent_background: bool = False
    use_remotion_overlay: bool = False


class NarrationCue(BaseModel):
    """Teacher narration metadata bound to a scene."""

    text: str = ""
    language: Literal["en", "he"] = "en"
    voice_id: Optional[str] = None
    speaking_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    lead_in_sec: float = Field(default=0.35, ge=0.0, le=5.0)
    pause_after_sec: float = Field(default=0.75, ge=0.0, le=10.0)
    actual_audio_duration_sec: Optional[float] = Field(default=None, ge=0.0)
    word_timestamps: List[Dict[str, Any]] = Field(default_factory=list)


class SubtitleEntry(BaseModel):
    """Single synchronized subtitle cue."""

    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., gt=0.0)
    text: str = Field(..., min_length=1)
    rtl: bool = False

    @model_validator(mode="after")
    def _check_times(self) -> "SubtitleEntry":
        if self.end_sec <= self.start_sec:
            raise ValueError("SubtitleEntry end_sec must be strictly greater than start_sec")
        return self


# ─────────────────────────────────────────────────────────────────────────────
# Base Visual Primitive
# ─────────────────────────────────────────────────────────────────────────────

class BaseVisualPrimitive(BaseModel):
    """Common attributes shared by all 16 ThetaWise Scene DSL primitives."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1, max_length=80)
    position: Position2D = Field(default_factory=Position2D)
    zone: LayoutZone = LayoutZone.CENTER
    z_index: int = Field(default=10, ge=-50, le=200)
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    scale: float = Field(default=1.0, gt=0.05, le=10.0)
    color: Optional[str] = None
    animations: List[AnimationConfig] = Field(default_factory=list)
    step_ref: Optional[str] = Field(default=None, description="Optional VerifiedStep.step_id provenance link.")


# ─────────────────────────────────────────────────────────────────────────────
# The 16 Reusable Visual Primitives
# ─────────────────────────────────────────────────────────────────────────────

class TextPrimitive(BaseVisualPrimitive):
    kind: Literal["Text"] = "Text"
    content: str = Field(..., min_length=1, max_length=2000)
    font_size: int = Field(default=28, ge=10, le=140)
    weight: Literal["normal", "medium", "semibold", "bold"] = "normal"
    align: Literal["left", "center", "right"] = "center"
    max_width: Optional[float] = Field(default=None, gt=0.05, le=2.0)
    rtl: bool = False
    badge_style: bool = False


class EquationPrimitive(BaseVisualPrimitive):
    kind: Literal["Equation"] = "Equation"
    latex: str = Field(..., min_length=1, max_length=2000)
    font_size: int = Field(default=44, ge=14, le=120)
    framed: bool = False
    frame_color: Optional[str] = None
    label: Optional[str] = None


class EquationTransformPrimitive(BaseVisualPrimitive):
    kind: Literal["EquationTransform"] = "EquationTransform"
    from_latex: str = Field(..., min_length=1, max_length=2000)
    to_latex: str = Field(..., min_length=1, max_length=2000)
    rule_label: Optional[str] = None
    font_size: int = Field(default=44, ge=14, le=120)
    transform_style: Literal["morph", "replacement", "stack"] = "morph"
    keep_source_visible: bool = False


class HighlightPrimitive(BaseVisualPrimitive):
    kind: Literal["Highlight"] = "Highlight"
    target_element_id: str = Field(..., min_length=1)
    style: Literal["box", "underline", "glow", "circumscribe", "pulse"] = "box"
    highlight_color: str = "#FDE047"
    label: Optional[str] = None


class ArrowPrimitive(BaseVisualPrimitive):
    kind: Literal["Arrow"] = "Arrow"
    start: Position2D
    end: Position2D
    curved: bool = False
    dashed: bool = False
    stroke_width: float = Field(default=3.0, gt=0.2, le=20.0)
    label: Optional[str] = None


class GraphFunctionCurve(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expression: str = Field(..., min_length=1, max_length=300)
    label_latex: Optional[str] = None
    color: str = "#38BDF8"
    stroke_width: float = Field(default=3.0, gt=0.5, le=12.0)
    dashed: bool = False


class GraphPointMarker(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: float
    y: float
    label: Optional[str] = None
    color: str = "#FDE047"


class GraphPrimitive(BaseVisualPrimitive):
    kind: Literal["Graph"] = "Graph"
    x_range: Tuple[float, float] = (-5.0, 5.0)
    y_range: Tuple[float, float] = (-5.0, 5.0)
    x_step: float = Field(default=1.0, gt=0.0)
    y_step: float = Field(default=1.0, gt=0.0)
    x_label: str = "x"
    y_label: str = "y"
    show_grid: bool = True
    curves: List[GraphFunctionCurve] = Field(default_factory=list)
    points: List[GraphPointMarker] = Field(default_factory=list)
    shade_area: Optional[Dict[str, Any]] = None

    @model_validator(mode="after")
    def _validate_ranges(self) -> "GraphPrimitive":
        if self.x_range[0] >= self.x_range[1]:
            raise ValueError("Graph x_range[0] must be < x_range[1]")
        if self.y_range[0] >= self.y_range[1]:
            raise ValueError("Graph y_range[0] must be < y_range[1]")
        return self


class DiagramNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    position: Position2D = Field(default_factory=Position2D)
    shape: Literal["box", "circle", "pill", "diamond"] = "box"
    color: Optional[str] = None


class DiagramEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(..., min_length=1)
    target_id: str = Field(..., min_length=1)
    label: Optional[str] = None
    directed: bool = True
    dashed: bool = False


class DiagramPrimitive(BaseVisualPrimitive):
    kind: Literal["Diagram"] = "Diagram"
    diagram_type: Literal["flowchart", "geometry", "circuit", "force", "tree", "concept_map", "array"] = "flowchart"
    nodes: List[DiagramNode] = Field(default_factory=list)
    edges: List[DiagramEdge] = Field(default_factory=list)
    title: Optional[str] = None


class ShapePrimitive(BaseVisualPrimitive):
    kind: Literal["Shape"] = "Shape"
    shape_type: Literal["rectangle", "rounded_rectangle", "circle", "triangle", "polygon", "line", "arc"] = "rounded_rectangle"
    width: float = Field(default=0.4, gt=0.0, le=2.0)
    height: float = Field(default=0.25, gt=0.0, le=2.0)
    radius: Optional[float] = Field(default=None, gt=0.0, le=1.5)
    vertices: List[Position2D] = Field(default_factory=list)
    fill_color: Optional[str] = None
    fill_opacity: float = Field(default=0.2, ge=0.0, le=1.0)
    stroke_color: str = "#38BDF8"
    stroke_width: float = Field(default=2.0, ge=0.0, le=20.0)
    label: Optional[str] = None


class MatrixPrimitive(BaseVisualPrimitive):
    kind: Literal["Matrix"] = "Matrix"
    rows: List[List[str]] = Field(..., min_length=1)
    bracket_type: Literal["pmatrix", "bmatrix", "vmatrix"] = "bmatrix"
    label: Optional[str] = None
    highlight_cells: List[Tuple[int, int]] = Field(default_factory=list)
    highlight_rows: List[int] = Field(default_factory=list)
    highlight_cols: List[int] = Field(default_factory=list)

    @field_validator("rows")
    @classmethod
    def _validate_rectangular(cls, rows: List[List[str]]) -> List[List[str]]:
        if not rows or not rows[0]:
            raise ValueError("Matrix must contain at least one non-empty row")
        expected_cols = len(rows[0])
        for row in rows:
            if len(row) != expected_cols:
                raise ValueError("All matrix rows must have identical column counts")
        return rows


class CodeBlockPrimitive(BaseVisualPrimitive):
    kind: Literal["CodeBlock"] = "CodeBlock"
    language: str = "python"
    code: str = Field(..., min_length=1, max_length=4000)
    highlight_lines: List[int] = Field(default_factory=list)
    title: Optional[str] = None
    font_size: int = Field(default=20, ge=10, le=48)


class TimelineEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(..., min_length=1)
    description: str = ""
    active: bool = False
    completed: bool = False


class TimelinePrimitive(BaseVisualPrimitive):
    kind: Literal["Timeline"] = "Timeline"
    entries: List[TimelineEntry] = Field(..., min_length=1)
    orientation: Literal["horizontal", "vertical"] = "horizontal"


class CameraPrimitive(BaseVisualPrimitive):
    kind: Literal["Camera"] = "Camera"
    zoom: float = Field(default=1.0, ge=0.25, le=4.0)
    target: Position2D = Field(default_factory=Position2D)
    duration: float = Field(default=0.8, gt=0.0, le=15.0)


class NarrationPrimitive(BaseVisualPrimitive):
    kind: Literal["Narration"] = "Narration"
    text: str = Field(..., min_length=1, max_length=4000)
    language: Literal["en", "he"] = "en"
    voice_id: Optional[str] = None
    start_offset_sec: float = Field(default=0.0, ge=0.0)


class SubtitlePrimitive(BaseVisualPrimitive):
    kind: Literal["Subtitle"] = "Subtitle"
    entries: List[SubtitleEntry] = Field(default_factory=list)
    rtl: bool = False
    font_size: int = Field(default=28, ge=14, le=72)


class ImagePrimitive(BaseVisualPrimitive):
    kind: Literal["Image"] = "Image"
    asset_key: str = Field(..., min_length=1, max_length=256, description="Validated relative key inside VideoStorage.")
    width: float = Field(default=0.5, gt=0.05, le=2.0)
    height: Optional[float] = Field(default=None, gt=0.05, le=2.0)
    caption: Optional[str] = None


class TransitionPrimitive(BaseVisualPrimitive):
    kind: Literal["Transition"] = "Transition"
    transition_type: TransitionType = TransitionType.FADE
    duration: float = Field(default=0.5, ge=0.0, le=5.0)
    direction: Literal["in", "out"] = "out"


VisualPropType = Literal[
    # Logic / Puzzle / Real-world objects
    "apple",
    "orange",
    "fruit_mix",
    "box",
    "box_mislabeled",
    "coin",
    "price_tag",
    "knight",
    "clock",
    "tank",
    # Physics / Motion / Electricity / Waves
    "car",
    "track",
    "ball",
    "rocket",
    "block_force",
    "spring",
    "pendulum",
    "battery",
    "resistor",
    "wave",
    # Coding / Data Structures
    "array_cells",
    "hash_map",
    "pointer",
    "stack",
    "tree_node",
    # Math / Geometry / Word Problems
    "balance_scale",
    "ladder_wall",
]


class VisualPropPrimitive(BaseVisualPrimitive):
    """
    Declarative animated vector illustration / visual storytelling prop
    (apples, oranges, crates, moving cars, falling balls, force blocks,
    circuits, waves, array cells with pointers, hash maps, balance scales, etc.).
    """

    kind: Literal["VisualProp"] = "VisualProp"
    prop_type: VisualPropType
    label: Optional[str] = Field(default=None, max_length=64)
    crossed_out: bool = False
    badge: Optional[str] = Field(default=None, max_length=48)
    badge_color: Optional[str] = None
    items: List[str] = Field(default_factory=list, max_length=12)
    highlight_indices: List[int] = Field(default_factory=list)
    pointer_labels: Dict[str, int] = Field(default_factory=dict)
    vector_arrows: List[Dict[str, str]] = Field(default_factory=list)
    size: float = Field(default=1.0, gt=0.2, le=2.5)


SceneElement = Annotated[
    Union[
        TextPrimitive,
        EquationPrimitive,
        EquationTransformPrimitive,
        HighlightPrimitive,
        ArrowPrimitive,
        GraphPrimitive,
        DiagramPrimitive,
        ShapePrimitive,
        MatrixPrimitive,
        CodeBlockPrimitive,
        TimelinePrimitive,
        CameraPrimitive,
        NarrationPrimitive,
        SubtitlePrimitive,
        ImagePrimitive,
        TransitionPrimitive,
        VisualPropPrimitive,
    ],
    Field(discriminator="kind"),
]


# ─────────────────────────────────────────────────────────────────────────────
# Scene & Full SceneScript Containers
# ─────────────────────────────────────────────────────────────────────────────

class SceneDefinition(BaseModel):
    """Single renderer-agnostic educational scene."""

    model_config = ConfigDict(extra="forbid")

    scene_id: str = Field(..., min_length=1, max_length=80)
    order: int = Field(..., ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    phase_label: str = Field(default="")
    duration_sec: float = Field(default=5.0, gt=0.2, le=120.0)
    min_duration_sec: float = Field(default=2.0, gt=0.2, le=120.0)
    max_duration_sec: float = Field(default=60.0, gt=0.2, le=180.0)
    start_time_sec: float = Field(default=0.0, ge=0.0)

    elements: List[SceneElement] = Field(default_factory=list)
    narration: NarrationCue = Field(default_factory=NarrationCue)
    subtitles: List[SubtitleEntry] = Field(default_factory=list)
    layout: LayoutConfig = Field(default_factory=LayoutConfig)
    camera: CameraConfig = Field(default_factory=CameraConfig)
    renderer: SceneRendererConfig = Field(default_factory=SceneRendererConfig)
    transition_in: TransitionConfig = Field(default_factory=lambda: TransitionConfig(type=TransitionType.FADE, duration=0.4))
    transition_out: TransitionConfig = Field(default_factory=lambda: TransitionConfig(type=TransitionType.FADE, duration=0.4))
    step_refs: List[str] = Field(
        default_factory=list,
        description="VerifiedStep.step_id values upon which this scene depends.",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_scene_bounds(self) -> "SceneDefinition":
        if self.min_duration_sec > self.max_duration_sec:
            raise ValueError("min_duration_sec cannot exceed max_duration_sec")
        elem_ids = set()
        for el in self.elements:
            if el.id in elem_ids:
                raise ValueError(f"Duplicate element id '{el.id}' in scene '{self.scene_id}'")
            elem_ids.add(el.id)
        return self


class SceneScript(BaseModel):
    """Complete declarative timeline of scenes for a ThetaWise video lesson."""

    model_config = ConfigDict(extra="forbid")

    dsl_version: str = Field(default="1.0")
    script_id: str = Field(..., min_length=1, max_length=80)
    lesson_id: str = Field(..., min_length=1, max_length=80)
    solution_id: str = Field(..., min_length=1, max_length=80)
    title: str = Field(..., min_length=1, max_length=240)
    domain: str = Field(default="algebra")
    language: Literal["en", "he"] = "en"
    video_format: VideoFormat = VideoFormat.LANDSCAPE
    width: int = Field(default=1920, ge=320, le=3840)
    height: int = Field(default=1080, ge=320, le=3840)
    fps: int = Field(default=30, ge=15, le=60)
    style: StylePalette = Field(default_factory=StylePalette)
    scenes: List[SceneDefinition] = Field(..., min_length=1)
    background_music_volume: float = Field(default=0.12, ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_script(self) -> "SceneScript":
        scene_ids = set()
        for scene in self.scenes:
            if scene.scene_id in scene_ids:
                raise ValueError(f"Duplicate scene_id '{scene.scene_id}' in SceneScript")
            scene_ids.add(scene.scene_id)
        return self

    @property
    def total_duration_sec(self) -> float:
        return round(sum(scene.duration_sec for scene in self.scenes), 3)

    def recalculate_timeline(self) -> "SceneScript":
        """Recomputes sequential scene start_time_sec values from scene durations."""
        cursor = 0.0
        for idx, scene in enumerate(self.scenes, start=1):
            scene.order = idx
            scene.start_time_sec = round(cursor, 3)
            cursor += scene.duration_sec
        return self

    def to_json(self, indent: int = 2) -> str:
        return self.model_dump_json(indent=indent)

    @classmethod
    def from_json(cls, raw_json: str) -> "SceneScript":
        return cls.model_validate_json(raw_json)
