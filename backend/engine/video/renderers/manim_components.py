"""
Reusable component-based Manim CE builders for the ThetaWise Scene DSL.

Zero arbitrary code execution: every visual element is constructed strictly
from validated Pydantic Scene DSL primitives.
"""

from __future__ import annotations

import ast
import math
import os
import re
import textwrap
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from manim import (
    BOLD,
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UL,
    UP,
    UR,
    Arc,
    Arrow,
    Axes,
    Circle,
    Circumscribe,
    Create,
    CurvedArrow,
    DashedLine,
    Dot,
    FadeIn,
    FadeOut,
    ImageMobject,
    Indicate,
    Line,
    MathTex,
    Mobject,
    Polygon,
    Rectangle,
    ReplacementTransform,
    Rotate,
    RoundedRectangle,
    SurroundingRectangle,
    Text,
    Transform,
    TransformMatchingTex,
    VGroup,
    Write,
    config,
)

try:
    import manimpango
except ImportError:
    manimpango = None

try:
    from bidi.algorithm import get_display as bidi_get_display
except ImportError:
    bidi_get_display = None

from ..models.scene_schema import (
    AnimationConfig,
    AnimationType,
    ArrowPrimitive,
    CodeBlockPrimitive,
    DiagramPrimitive,
    EquationPrimitive,
    EquationTransformPrimitive,
    GraphPrimitive,
    HighlightPrimitive,
    ImagePrimitive,
    LayoutZone,
    MatrixPrimitive,
    Position2D,
    ShapePrimitive,
    StylePalette,
    TextPrimitive,
    TimelinePrimitive,
)


_HEBREW_RE = re.compile(r"[\u0590-\u05FF]")


def pick_font(preferred: str = "Inter") -> str:
    if manimpango is None:
        return ""
    try:
        available = set(manimpango.list_fonts())
    except Exception:
        return ""
    candidates = [preferred, "Segoe UI", "Arial", "DejaVu Sans", "Helvetica", "Noto Sans"]
    for name in candidates:
        if name and name in available:
            return name
    return ""


def pick_mono_font(preferred: str = "JetBrains Mono") -> str:
    if manimpango is None:
        return ""
    try:
        available = set(manimpango.list_fonts())
    except Exception:
        return ""
    candidates = [preferred, "Consolas", "Fira Code", "DejaVu Sans Mono", "Courier New"]
    for name in candidates:
        if name and name in available:
            return name
    return ""


def shape_display_text(text: str, rtl: bool = False) -> str:
    """Applies BiDi shaping for Hebrew text when rendered by Manim Pango."""
    if not text:
        return ""
    needs_rtl = rtl or bool(_HEBREW_RE.search(text))
    if not needs_rtl:
        return text
    if bidi_get_display is not None:
        return bidi_get_display(text)
    # Lightweight fallback: preserve line order while reversing purely-Hebrew lines
    # Note: Pango on Windows already handles Hebrew shaping natively in most builds;
    # keep logical UTF-8 intact so Pango does not double-reverse.
    return text


def norm_to_manim(
    pos: Position2D,
    zone: LayoutZone,
    frame_w: float,
    frame_h: float,
) -> np.ndarray:
    """Converts normalized DSL position + layout zone into Manim world coordinates."""
    zone_anchors = {
        LayoutZone.CENTER: (0.0, 0.0),
        LayoutZone.TOP: (0.0, 0.62),
        LayoutZone.BOTTOM: (0.0, -0.62),
        LayoutZone.LEFT: (-0.45, 0.0),
        LayoutZone.RIGHT: (0.45, 0.0),
        LayoutZone.TOP_LEFT: (-0.45, 0.55),
        LayoutZone.TOP_RIGHT: (0.45, 0.55),
        LayoutZone.BOTTOM_LEFT: (-0.45, -0.55),
        LayoutZone.BOTTOM_RIGHT: (0.45, -0.55),
        LayoutZone.FULLSCREEN: (0.0, 0.0),
    }
    ax, ay = zone_anchors.get(zone, (0.0, 0.0))
    # If explicit non-zero position is given, respect it directly; otherwise use zone anchor
    nx = pos.x if abs(pos.x) > 1e-6 else ax
    ny = pos.y if abs(pos.y) > 1e-6 else ay
    return np.array([nx * (frame_w * 0.44), ny * (frame_h * 0.42), 0.0])


def fit_to_bounds(mob: Mobject, max_w: float, max_h: float) -> Mobject:
    if mob.width > max_w and mob.width > 0:
        mob.scale(max_w / mob.width)
    if mob.height > max_h and mob.height > 0:
        mob.scale(max_h / mob.height)
    return mob


def safe_math_tex(latex: str, font_size: int = 42, color: str = "#F8FAFC") -> Mobject:
    """Creates a crisp MathTex mobject with safe fallback to Text if TeX fails."""
    clean = (latex or "").strip()
    if not clean:
        return Text(" ", font_size=max(16, font_size // 2), color=color)
    try:
        return MathTex(clean, font_size=font_size, color=color)
    except Exception:
        plain = re.sub(r"\\[a-zA-Z]+", " ", clean).replace("{", "").replace("}", "")
        plain = re.sub(r"\s+", " ", plain).strip() or clean
        return Text(plain, font_size=max(18, int(font_size * 0.65)), color=color)


# ─────────────────────────────────────────────────────────────────────────────
# Safe AST Math Function Evaluator (ZERO eval())
# ─────────────────────────────────────────────────────────────────────────────

_SAFE_FUNCS: Dict[str, Callable[[float], float]] = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "exp": math.exp,
    "log": lambda v: math.log(max(v, 1e-9)),
    "ln": lambda v: math.log(max(v, 1e-9)),
    "sqrt": lambda v: math.sqrt(max(v, 0.0)),
    "abs": abs,
}

_SAFE_CONSTS: Dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}


def compile_safe_math_function(expression: str) -> Callable[[float], float]:
    """
    Compiles a mathematical string like `x**2 - 5*x + 6` or `sin(x)` into a
    pure Python callable via AST walking. Validates all nodes eagerly at
    compile time and never calls `eval()`.
    """
    cleaned = expression.strip().replace("^", "**")
    cleaned = re.sub(r"(\d)([a-zA-Z])", r"\1*\2", cleaned)
    tree = ast.parse(cleaned, mode="eval")

    def _validate_node(node: ast.AST) -> None:
        if isinstance(node, ast.Expression):
            _validate_node(node.body)
            return
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return
        if isinstance(node, ast.Name):
            if node.id in _SAFE_CONSTS or re.fullmatch(r"[a-zA-Z]", node.id):
                return
            raise ValueError(f"Disallowed identifier in graph expression: {node.id}")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            _validate_node(node.operand)
            return
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
            _validate_node(node.left)
            _validate_node(node.right)
            return
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id.lower() not in _SAFE_FUNCS or len(node.args) != 1 or node.keywords:
                raise ValueError(f"Unsupported function call in graph expression: {node.func.id}")
            _validate_node(node.args[0])
            return
        raise ValueError(f"Disallowed AST node in graph expression: {type(node).__name__}")

    _validate_node(tree)

    def _eval_node(node: ast.AST, x_val: float) -> float:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body, x_val)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in _SAFE_CONSTS:
                return _SAFE_CONSTS[node.id]
            return float(x_val)
        if isinstance(node, ast.UnaryOp):
            operand = _eval_node(node.operand, x_val)
            if isinstance(node.op, ast.UAdd):
                return +operand
            if isinstance(node.op, ast.USub):
                return -operand
            raise ValueError(f"Unsupported unary op: {type(node.op)}")
        if isinstance(node, ast.BinOp):
            left = _eval_node(node.left, x_val)
            right = _eval_node(node.right, x_val)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right if abs(right) > 1e-9 else float("nan")
            if isinstance(node.op, ast.Pow):
                return math.pow(left, right) if not (left < 0 and not float(right).is_integer()) else float("nan")
            raise ValueError(f"Unsupported binary op: {type(node.op)}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = _SAFE_FUNCS.get(node.func.id.lower())
            if fn is None or len(node.args) != 1:
                raise ValueError(f"Unsupported function: {node.func.id}")
            return float(fn(_eval_node(node.args[0], x_val)))
        raise ValueError(f"Disallowed AST node in graph expression: {type(node)}")

    def _fn(x: float) -> float:
        try:
            y = _eval_node(tree, float(x))
            return y if math.isfinite(y) else 0.0
        except Exception:
            return 0.0

    return _fn


# ─────────────────────────────────────────────────────────────────────────────
# Reusable Chrome (Background, Header, Step Pill, Progress Bar)
# ─────────────────────────────────────────────────────────────────────────────

def build_background_chrome(style: StylePalette, frame_w: float, frame_h: float) -> VGroup:
    bg = Rectangle(
        width=frame_w + 0.4,
        height=frame_h + 0.4,
        fill_color=style.background,
        fill_opacity=1.0,
        stroke_width=0,
    ).set_z_index(-40)

    grid = VGroup()
    step = max(frame_w, frame_h) / 16.0
    for x in np.arange(-frame_w / 2, frame_w / 2 + step, step):
        grid.add(Line([x, -frame_h / 2, 0], [x, frame_h / 2, 0], stroke_width=0.4, stroke_color=style.surface_border, stroke_opacity=0.35))
    for y in np.arange(-frame_h / 2, frame_h / 2 + step, step):
        grid.add(Line([-frame_w / 2, y, 0], [frame_w / 2, y, 0], stroke_width=0.4, stroke_color=style.surface_border, stroke_opacity=0.35))
    grid.set_z_index(-35)

    frame_border = RoundedRectangle(
        corner_radius=0.14,
        width=frame_w - 0.3,
        height=frame_h - 0.3,
        stroke_color=style.surface_border,
        stroke_width=1.0,
        fill_opacity=0.0,
    ).set_z_index(-30)

    return VGroup(bg, grid, frame_border)


def build_header_chrome(
    title: str,
    phase_label: str,
    scene_order: int,
    total_scenes: int,
    style: StylePalette,
    frame_w: float,
    frame_h: float,
    show_progress_bar: bool = True,
    show_step_badge: bool = True,
    rtl: bool = False,
) -> VGroup:
    font = pick_font(style.font_family)
    group = VGroup()
    is_vertical = frame_h > frame_w

    # Progress bar along top edge
    if show_progress_bar and total_scenes > 0:
        bar_w = frame_w * 0.88
        track = RoundedRectangle(
            corner_radius=0.04, width=bar_w, height=0.07,
            fill_color=style.surface, fill_opacity=0.95, stroke_width=0,
        )
        ratio = max(0.05, min(1.0, scene_order / max(1, total_scenes)))
        fill = RoundedRectangle(
            corner_radius=0.04, width=bar_w * ratio, height=0.07,
            fill_color=style.primary, fill_opacity=1.0, stroke_width=0,
        ).align_to(track, LEFT)
        bar = VGroup(track, fill).move_to([0, frame_h / 2 - 0.24, 0]).set_z_index(40)
        group.add(bar)

    # Top title & phase pill
    header_y = frame_h / 2 - (0.72 if is_vertical else 0.68)
    title_fs = 24 if is_vertical else 28
    title_text = Text(
        shape_display_text(title[:64], rtl=rtl),
        font_size=title_fs,
        color=style.text_primary,
        weight=BOLD,
        font=font,
    ).set_z_index(42)
    fit_to_bounds(title_text, frame_w * 0.66, 0.55)
    title_text.move_to([0, header_y, 0])
    if not is_vertical:
        title_text.to_edge(LEFT, buff=0.55).set_y(header_y)

    underline = Line(
        title_text.get_left() + DOWN * 0.24,
        title_text.get_right() + DOWN * 0.24,
        stroke_color=style.primary,
        stroke_width=2.0,
        stroke_opacity=0.75,
    ).set_z_index(41)
    group.add(title_text, underline)

    # Step counter badge
    if show_step_badge and total_scenes > 0:
        badge_label = phase_label.strip() if phase_label else f"Scene {scene_order}/{total_scenes}"
        lbl = Text(badge_label[:24], font_size=15 if is_vertical else 17, color=style.primary, font=font).set_z_index(44)
        pill = RoundedRectangle(
            corner_radius=0.14,
            width=max(lbl.width + 0.45, 1.5),
            height=0.42,
            fill_color=style.surface,
            fill_opacity=0.95,
            stroke_color=style.primary,
            stroke_width=1.4,
        ).set_z_index(43)
        lbl.move_to(pill)
        badge = VGroup(pill, lbl)
        if is_vertical:
            badge.move_to([0, header_y - 0.56, 0])
        else:
            badge.to_corner(UR, buff=0.45).set_y(header_y)
        group.add(badge)

    return group


# ─────────────────────────────────────────────────────────────────────────────
# Primitive Builders
# ─────────────────────────────────────────────────────────────────────────────

def build_text_mobject(el: TextPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    font = pick_font(style.font_family)
    is_vertical = frame_h > frame_w
    wrap_chars = 34 if is_vertical else 56
    wrapped = "\n".join(textwrap.wrap(el.content, width=wrap_chars)) or el.content
    display_txt = shape_display_text(wrapped, rtl=el.rtl)

    scaled_fs = int(el.font_size * (0.82 if is_vertical else 0.92))
    color = el.color or style.text_primary
    weight_arg = BOLD if el.weight in ("semibold", "bold") else None
    kwargs: Dict[str, Any] = {"font_size": max(14, scaled_fs), "color": color, "font": font}
    if weight_arg:
        kwargs["weight"] = weight_arg

    txt = Text(display_txt, **kwargs)
    max_w = (el.max_width * frame_w * 0.45) if el.max_width else frame_w * 0.84
    fit_to_bounds(txt, max_w, frame_h * 0.45)

    if el.badge_style:
        box = RoundedRectangle(
            corner_radius=0.16,
            width=txt.width + 0.7,
            height=txt.height + 0.45,
            fill_color=style.surface,
            fill_opacity=0.92,
            stroke_color=color,
            stroke_width=1.8,
        )
        txt.move_to(box)
        mob: Mobject = VGroup(box, txt)
    else:
        mob = txt

    mob.scale(el.scale).set_opacity(el.opacity).set_z_index(el.z_index)
    mob.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return mob


def build_equation_mobject(el: EquationPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    is_vertical = frame_h > frame_w
    color = el.color or style.text_primary
    fs = int(el.font_size * (0.84 if is_vertical else 1.0))
    eq = safe_math_tex(el.latex, font_size=max(20, fs), color=color)
    fit_to_bounds(eq, frame_w * 0.82, frame_h * 0.28)

    items: List[Mobject] = []
    if el.framed:
        fc = el.frame_color or style.primary
        card = RoundedRectangle(
            corner_radius=0.16,
            width=eq.width + 0.9,
            height=eq.height + 0.62,
            fill_color=style.surface,
            fill_opacity=0.88,
            stroke_color=fc,
            stroke_width=2.2,
        ).move_to(eq)
        glow = card.copy().set_stroke(color=fc, width=8, opacity=0.25).set_fill(opacity=0)
        items.extend([glow, card])

    items.append(eq)
    if el.label:
        lbl = Text(el.label, font_size=16, color=style.accent, font=pick_font(style.font_family))
        lbl.next_to(items[0], UP, buff=0.16)
        items.append(lbl)

    group = VGroup(*items).scale(el.scale).set_z_index(el.z_index)
    group.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return group


def build_equation_transform_parts(
    el: EquationTransformPrimitive,
    style: StylePalette,
    frame_w: float,
    frame_h: float,
) -> Tuple[Mobject, Mobject, Optional[Mobject]]:
    """Returns (from_mob, to_mob, optional_rule_badge) positioned cleanly."""
    is_vertical = frame_h > frame_w
    fs = int(el.font_size * (0.82 if is_vertical else 1.0))
    pos = norm_to_manim(el.position, el.zone, frame_w, frame_h)

    from_mob = safe_math_tex(el.from_latex, font_size=max(20, fs), color=style.text_primary)
    to_mob = safe_math_tex(el.to_latex, font_size=max(20, fs), color=el.color or style.primary)
    fit_to_bounds(from_mob, frame_w * 0.82, frame_h * 0.24)
    fit_to_bounds(to_mob, frame_w * 0.82, frame_h * 0.24)

    if el.transform_style == "stack" or el.keep_source_visible:
        from_mob.move_to(pos + UP * 0.65)
        to_mob.move_to(pos + DOWN * 0.65)
    else:
        from_mob.move_to(pos)
        to_mob.move_to(pos)

    from_mob.scale(el.scale).set_z_index(el.z_index)
    to_mob.scale(el.scale).set_z_index(el.z_index)

    badge: Optional[Mobject] = None
    if el.rule_label:
        lbl = Text(el.rule_label, font_size=18, color=style.accent, weight=BOLD, font=pick_font(style.font_family))
        pill = RoundedRectangle(
            corner_radius=0.12,
            width=lbl.width + 0.5,
            height=lbl.height + 0.26,
            fill_color=style.surface,
            fill_opacity=0.94,
            stroke_color=style.accent,
            stroke_width=1.6,
        )
        lbl.move_to(pill)
        badge = VGroup(pill, lbl).set_z_index(el.z_index + 2)
        badge.next_to(from_mob, UP, buff=0.35)

    return from_mob, to_mob, badge


def build_arrow_mobject(el: ArrowPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    start = norm_to_manim(el.start, LayoutZone.CENTER, frame_w, frame_h)
    end = norm_to_manim(el.end, LayoutZone.CENTER, frame_w, frame_h)
    color = el.color or style.accent
    if el.curved:
        arrow: Mobject = CurvedArrow(start, end, color=color, stroke_width=el.stroke_width)
    elif el.dashed:
        arrow = DashedLine(start, end, color=color, stroke_width=el.stroke_width)
    else:
        arrow = Arrow(start, end, color=color, stroke_width=el.stroke_width, buff=0.1)

    if el.label:
        lbl = Text(el.label, font_size=16, color=color, font=pick_font(style.font_family))
        lbl.next_to(arrow, UP, buff=0.1)
        arrow = VGroup(arrow, lbl)

    return arrow.set_z_index(el.z_index)


def build_graph_mobject(el: GraphPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    is_vertical = frame_h > frame_w
    x_len = frame_w * (0.76 if is_vertical else 0.48)
    y_len = frame_h * (0.36 if is_vertical else 0.54)

    x_lo, x_hi = el.x_range
    y_lo, y_hi = el.y_range
    x_step = el.x_step or max(1.0, round((x_hi - x_lo) / 6.0, 1))
    y_step = el.y_step or max(1.0, round((y_hi - y_lo) / 6.0, 1))

    axes = Axes(
        x_range=[x_lo, x_hi, x_step],
        y_range=[y_lo, y_hi, y_step],
        x_length=x_len,
        y_length=y_len,
        tips=True,
        axis_config={"color": style.text_muted, "stroke_width": 2.0, "include_numbers": False},
    )

    group = VGroup()
    if el.show_grid:
        grid = VGroup()
        for xv in np.arange(math.ceil(x_lo), math.floor(x_hi) + 1, max(1.0, x_step)):
            grid.add(DashedLine(axes.c2p(xv, y_lo), axes.c2p(xv, y_hi), stroke_width=0.5, color=style.surface_border))
        for yv in np.arange(math.ceil(y_lo), math.floor(y_hi) + 1, max(1.0, y_step)):
            grid.add(DashedLine(axes.c2p(x_lo, yv), axes.c2p(x_hi, yv), stroke_width=0.5, color=style.surface_border))
        group.add(grid)

    group.add(axes)
    ax_labels = axes.get_axis_labels(
        x_label=safe_math_tex(el.x_label, font_size=22, color=style.text_muted),
        y_label=safe_math_tex(el.y_label, font_size=22, color=style.text_muted),
    )
    group.add(ax_labels)

    legend_items = VGroup()
    for curve in el.curves:
        fn = compile_safe_math_function(curve.expression)

        def _clipped(x: float, _f=fn, _lo=y_lo, _hi=y_hi) -> float:
            val = _f(x)
            return max(_lo, min(_hi, val))

        plot_obj = axes.plot(
            _clipped,
            x_range=[x_lo, x_hi, max((x_hi - x_lo) / 250.0, 0.02)],
            color=curve.color,
            stroke_width=curve.stroke_width,
        )
        group.add(plot_obj)
        if curve.label_latex:
            swatch = Line(ORIGIN, RIGHT * 0.35, color=curve.color, stroke_width=3.0)
            clbl = safe_math_tex(curve.label_latex, font_size=18, color=curve.color)
            legend_items.add(VGroup(swatch, clbl).arrange(RIGHT, buff=0.12))

    for pt in el.points:
        if x_lo <= pt.x <= x_hi and y_lo <= pt.y <= y_hi:
            dot = Dot(axes.c2p(pt.x, pt.y), radius=0.075, color=pt.color)
            ring = Circle(radius=0.13, color=pt.color, stroke_width=1.8).move_to(dot)
            group.add(ring, dot)
            if pt.label:
                plbl = Text(pt.label, font_size=15, color=pt.color, font=pick_font(style.font_family))
                plbl.next_to(dot, UR, buff=0.08)
                group.add(plbl)

    if len(legend_items) > 0:
        legend_items.arrange(DOWN, aligned_edge=LEFT, buff=0.12)
        legend_bg = RoundedRectangle(
            corner_radius=0.1,
            width=legend_items.width + 0.35,
            height=legend_items.height + 0.25,
            fill_color=style.surface,
            fill_opacity=0.9,
            stroke_color=style.surface_border,
            stroke_width=1.0,
        )
        legend_items.move_to(legend_bg)
        legend = VGroup(legend_bg, legend_items).next_to(axes, UP, buff=0.14).align_to(axes, RIGHT)
        group.add(legend)

    group.scale(el.scale).set_z_index(el.z_index)
    group.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return group


def _wrap_node_label(text: str, width: int = 18) -> str:
    words = (text or "").strip().split()
    if not words:
        return ""
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return "\n".join(lines[:2])


def build_diagram_mobject(el: DiagramPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    font = pick_font(style.font_family)
    is_vertical = frame_h > frame_w
    node_mobs: Dict[str, Mobject] = {}
    group = VGroup()

    n_count = max(1, len(el.nodes))
    for idx, node in enumerate(el.nodes):
        color = node.color or style.primary
        wrapped = _wrap_node_label(node.label[:38], width=18)
        lbl = Text(wrapped, font_size=17, color=style.text_primary, font=font, line_spacing=0.9)
        if node.shape == "circle":
            body: Mobject = Circle(radius=max(0.48, lbl.width * 0.58), fill_color=style.surface, fill_opacity=0.94, stroke_color=color, stroke_width=2.2)
        else:
            body = RoundedRectangle(
                corner_radius=0.28 if node.shape == "pill" else 0.14,
                width=max(lbl.width + 0.65, 1.75),
                height=max(lbl.height + 0.42, 0.82),
                fill_color=style.surface,
                fill_opacity=0.94,
                stroke_color=color,
                stroke_width=2.2,
            )
        glow = body.copy().set_stroke(color=color, width=6, opacity=0.18).set_fill(opacity=0)
        lbl.move_to(body)
        nm = VGroup(glow, body, lbl)
        if abs(node.position.x) > 1e-6 or abs(node.position.y) > 1e-6:
            nm.move_to(norm_to_manim(node.position, LayoutZone.CENTER, frame_w * 0.7, frame_h * 0.6))
        elif is_vertical and n_count >= 3:
            spread_y = min(frame_h * 0.48, n_count * 1.65)
            y_pos = spread_y / 2 - (spread_y * idx / max(1, n_count - 1))
            nm.move_to([0.0, y_pos, 0.0])
        else:
            spread = min(frame_w * 0.76, n_count * 3.1)
            x_pos = -spread / 2 + (spread * idx / max(1, n_count - 1)) if n_count > 1 else 0.0
            nm.move_to([x_pos, 0.0, 0.0])
        node_mobs[node.id] = nm
        group.add(nm)

    for edge in el.edges:
        src = node_mobs.get(edge.source_id)
        dst = node_mobs.get(edge.target_id)
        if src is None or dst is None:
            continue
        dx = dst.get_center()[0] - src.get_center()[0]
        dy = dst.get_center()[1] - src.get_center()[1]
        if abs(dy) > abs(dx):
            p_start = src.get_bottom() if dy < 0 else src.get_top()
            p_end = dst.get_top() if dy < 0 else dst.get_bottom()
        else:
            p_start = src.get_right() if dx >= 0 else src.get_left()
            p_end = dst.get_left() if dx >= 0 else dst.get_right()

        if edge.dashed:
            conn: Mobject = DashedLine(p_start, p_end, color=style.accent, stroke_width=2.2)
        elif edge.directed:
            conn = Arrow(p_start, p_end, color=style.accent, buff=0.14, stroke_width=2.4, max_tip_length_to_length_ratio=0.18)
        else:
            conn = Line(p_start, p_end, color=style.text_muted, stroke_width=2.0)
        group.add(conn)
        if edge.label:
            elbl = Text(edge.label[:20], font_size=14, color=style.accent, weight=BOLD, font=font)
            elbl.next_to(conn, RIGHT if abs(dy) > abs(dx) else UP, buff=0.10)
            group.add(elbl)

    if el.title:
        title_mob = Text(el.title[:52], font_size=16, color=style.text_muted, weight=BOLD, font=font)
        title_mob.next_to(group, UP, buff=0.28)
        group.add(title_mob)

    fit_to_bounds(group, frame_w * 0.86, frame_h * 0.56)
    group.scale(el.scale).set_z_index(el.z_index)
    group.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return group


def build_shape_mobject(el: ShapePrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    w = el.width * frame_w * 0.45
    h = el.height * frame_h * 0.45
    fill_c = el.fill_color or style.surface
    stroke_c = el.color or el.stroke_color

    if el.shape_type == "circle":
        rad = (el.radius or 0.2) * min(frame_w, frame_h) * 0.45
        shape: Mobject = Circle(radius=rad, fill_color=fill_c, fill_opacity=el.fill_opacity, stroke_color=stroke_c, stroke_width=el.stroke_width)
    elif el.shape_type == "polygon" and len(el.vertices) >= 3:
        pts = [norm_to_manim(v, LayoutZone.CENTER, frame_w, frame_h) for v in el.vertices]
        shape = Polygon(*pts, fill_color=fill_c, fill_opacity=el.fill_opacity, stroke_color=stroke_c, stroke_width=el.stroke_width)
    elif el.shape_type == "triangle":
        shape = Polygon([-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [0, h / 2, 0], fill_color=fill_c, fill_opacity=el.fill_opacity, stroke_color=stroke_c, stroke_width=el.stroke_width)
    elif el.shape_type == "line":
        shape = Line([-w / 2, 0, 0], [w / 2, 0, 0], stroke_color=stroke_c, stroke_width=max(2.0, el.stroke_width))
    elif el.shape_type == "arc":
        rad = (el.radius or 0.2) * min(frame_w, frame_h) * 0.45
        shape = Arc(radius=rad, stroke_color=stroke_c, stroke_width=el.stroke_width)
    elif el.shape_type == "rectangle":
        shape = Rectangle(width=w, height=h, fill_color=fill_c, fill_opacity=el.fill_opacity, stroke_color=stroke_c, stroke_width=el.stroke_width)
    else:
        shape = RoundedRectangle(corner_radius=0.14, width=w, height=h, fill_color=fill_c, fill_opacity=el.fill_opacity, stroke_color=stroke_c, stroke_width=el.stroke_width)

    if el.label:
        lbl = Text(el.label, font_size=18, color=style.text_primary, font=pick_font(style.font_family)).move_to(shape)
        shape = VGroup(shape, lbl)

    shape.scale(el.scale).set_z_index(el.z_index)
    if el.shape_type != "polygon":
        shape.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return shape


def build_matrix_mobject(el: MatrixPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    env = el.bracket_type
    row_strs = [" & ".join(str(cell) for cell in row) for row in el.rows]
    body = r" \\ ".join(row_strs)
    prefix = f"{el.label} = " if el.label else ""
    latex = rf"{prefix}\begin{{{env}}} {body} \end{{{env}}}"
    mob = safe_math_tex(latex, font_size=40, color=el.color or style.text_primary)
    fit_to_bounds(mob, frame_w * 0.78, frame_h * 0.48)
    mob.scale(el.scale).set_z_index(el.z_index)
    mob.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return mob


def build_code_block_mobject(el: CodeBlockPrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    mono = pick_mono_font(style.mono_font_family)
    lines = el.code.splitlines()[:14]
    line_mobs = VGroup()
    hl_indices: List[int] = []
    for idx, ln in enumerate(lines, start=1):
        is_hl = idx in el.highlight_lines
        stripped = ln.lstrip()
        if is_hl:
            c = style.accent
            hl_indices.append(idx - 1)
        elif stripped.startswith("#"):
            c = style.text_muted
        elif stripped.startswith(("def ", "return ", "for ", "while ", "if ", "elif ", "else:")):
            c = style.secondary
        else:
            c = style.text_primary
        prefix = f"{idx:2d} | "
        t = Text(prefix + ln[:68], font_size=max(12, el.font_size - 4), color=c, font=mono)
        line_mobs.add(t)
    line_mobs.arrange(DOWN, aligned_edge=LEFT, buff=0.11)

    panel_w = max(line_mobs.width + 0.85, 4.4)
    panel_h = max(line_mobs.height + 0.72, 1.5)
    panel = RoundedRectangle(
        corner_radius=0.14,
        width=panel_w,
        height=panel_h,
        fill_color="#090D16",
        fill_opacity=0.96,
        stroke_color=style.primary,
        stroke_width=1.8,
    )
    line_mobs.move_to(panel)
    group = VGroup(panel)

    # Render subtle glowing highlight bars behind active traced lines
    for hl_i in hl_indices:
        if 0 <= hl_i < len(line_mobs):
            bar = Rectangle(
                width=panel_w - 0.28,
                height=line_mobs[hl_i].height + 0.08,
                fill_color=style.accent,
                fill_opacity=0.14,
                stroke_width=0,
            ).move_to([panel.get_center()[0], line_mobs[hl_i].get_center()[1], 0])
            group.add(bar)

    group.add(line_mobs)
    if el.title:
        title_txt = Text(el.title[:48], font_size=15, color=style.primary, weight=BOLD, font=pick_font(style.font_family))
        title_txt.next_to(panel, UP, buff=0.14).align_to(panel, LEFT)
        group.add(title_txt)

    lang_lbl = Text(el.language.upper()[:10], font_size=12, color=style.accent, weight=BOLD, font=mono)
    lang_pill = RoundedRectangle(
        corner_radius=0.08,
        width=lang_lbl.width + 0.24,
        height=lang_lbl.height + 0.14,
        fill_color=style.surface,
        fill_opacity=0.95,
        stroke_color=style.accent,
        stroke_width=1.0,
    ).next_to(panel, UP, buff=0.12).align_to(panel, RIGHT)
    lang_lbl.move_to(lang_pill)
    group.add(lang_pill, lang_lbl)

    fit_to_bounds(group, frame_w * 0.86, frame_h * 0.58)
    group.scale(el.scale).set_z_index(el.z_index)
    group.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return group


def build_timeline_mobject(el: TimelinePrimitive, style: StylePalette, frame_w: float, frame_h: float) -> Mobject:
    font = pick_font(style.font_family)
    nodes = VGroup()
    for entry in el.entries[:6]:
        dot_color = style.success if entry.completed else (style.accent if entry.active else style.text_muted)
        dot = Dot(radius=0.11, color=dot_color)
        lbl = Text(entry.label[:18], font_size=15, color=dot_color if entry.active else style.text_primary, font=font)
        lbl.next_to(dot, DOWN, buff=0.12)
        nodes.add(VGroup(dot, lbl))

    direction = RIGHT if el.orientation == "horizontal" else DOWN
    nodes.arrange(direction, buff=0.85)
    group = VGroup()
    if len(nodes) >= 2:
        line = Line(nodes[0][0].get_center(), nodes[-1][0].get_center(), stroke_color=style.surface_border, stroke_width=2.5)
        group.add(line)
    group.add(nodes)
    fit_to_bounds(group, frame_w * 0.85, frame_h * 0.25)
    group.scale(el.scale).set_z_index(el.z_index)
    group.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return group


def build_image_mobject(
    el: ImagePrimitive,
    storage_root: Path,
    frame_w: float,
    frame_h: float,
) -> Optional[Mobject]:
    """Loads an image strictly verified to reside within storage_root."""
    norm_root = os.path.abspath(str(storage_root))
    candidate = os.path.abspath(os.path.join(norm_root, el.asset_key))
    try:
        if os.path.commonpath([norm_root, candidate]) != norm_root:
            return None
    except ValueError:
        return None
    if not os.path.isfile(candidate):
        return None
    img = ImageMobject(candidate)
    img.scale_to_fit_width(el.width * frame_w * 0.5)
    img.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return img


# ─────────────────────────────────────────────────────────────────────────────
# Animation Dispatcher
# ─────────────────────────────────────────────────────────────────────────────

def build_entrance_animation(mob: Mobject, anim: Optional[AnimationConfig]) -> Any:
    if anim is None:
        return FadeIn(mob, run_time=0.6)
    rt = max(0.15, min(anim.duration, 6.0))
    atype = anim.type
    if atype == AnimationType.WRITE:
        return Write(mob, run_time=rt)
    if atype == AnimationType.DRAW:
        return Create(mob, run_time=rt)
    if atype == AnimationType.FADE_OUT:
        return FadeOut(mob, run_time=rt)
    if atype == AnimationType.HIGHLIGHT:
        return Indicate(mob, color=anim.highlight_color or "#FDE047", run_time=rt)
    return FadeIn(mob, shift=UP * 0.15, run_time=rt)


def build_secondary_animation(
    mob: Mobject,
    anim: AnimationConfig,
    frame_w: float,
    frame_h: float,
) -> Optional[Any]:
    rt = max(0.15, min(anim.duration, 6.0))
    if anim.type == AnimationType.MOVE and anim.target_position is not None:
        dest = norm_to_manim(anim.target_position, LayoutZone.CENTER, frame_w, frame_h)
        return mob.animate(run_time=rt).move_to(dest)
    if anim.type == AnimationType.SCALE and anim.scale_factor is not None:
        return mob.animate(run_time=rt).scale(anim.scale_factor)
    if anim.type == AnimationType.ROTATE and anim.rotation_deg is not None:
        return Rotate(mob, angle=math.radians(anim.rotation_deg), run_time=rt)
    if anim.type == AnimationType.HIGHLIGHT:
        return Indicate(mob, color=anim.highlight_color or "#FDE047", run_time=rt)
    if anim.type == AnimationType.FADE_OUT:
        return FadeOut(mob, run_time=rt)
    return None


def build_highlight_effect(el: HighlightPrimitive, target: Mobject) -> Tuple[Any, Optional[Mobject]]:
    color = el.highlight_color or "#FDE047"
    if el.style == "circumscribe":
        return Circumscribe(target, color=color, run_time=0.9), None
    if el.style == "pulse":
        return Indicate(target, color=color, scale_factor=1.12, run_time=0.8), None
    if el.style == "underline":
        ul = Line(
            target.get_bottom() + LEFT * (target.width / 2) + DOWN * 0.08,
            target.get_bottom() + RIGHT * (target.width / 2) + DOWN * 0.08,
            color=color,
            stroke_width=3.5,
        ).set_z_index(el.z_index)
        return Create(ul, run_time=0.6), ul
    box = SurroundingRectangle(
        target,
        color=color,
        buff=0.16,
        corner_radius=0.12,
        stroke_width=3.0 if el.style == "glow" else 2.2,
    ).set_z_index(el.z_index)
    return Create(box, run_time=0.7), box
