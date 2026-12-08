"""
Procedural Manim CE Vector Illustrations for QED Solve Video Engine.

Renders crisp, self-contained vector props (apples, oranges, mislabeled crates,
cars, tracks, falling balls, rockets, force blocks, circuits, waves, springs,
pendulums, array cells with pointers, hash maps, stacks, balance scales,
ladders, coins, price tags, clocks, tanks, knights) driven purely by validated
`VisualPropPrimitive` DSL nodes.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np
from manim import (
    Arc,
    Arrow,
    BOLD,
    Circle,
    DOWN,
    DashedLine,
    Dot,
    Ellipse,
    ImageMobject,
    LEFT,
    Line,
    Mobject,
    ORIGIN,
    Polygon,
    RIGHT,
    Rectangle,
    RoundedRectangle,
    SVGMobject,
    Text,
    Triangle,
    UP,
    VGroup,
    VMobject,
)

from ..models.scene_schema import LayoutZone, StylePalette, VisualPropPrimitive
from .manim_components import fit_to_bounds, norm_to_manim, pick_font, pick_mono_font

try:
    from engine.assets_dataset import get_illustration_dataset
except ImportError:
    try:
        from ...assets_dataset import get_illustration_dataset
    except ImportError:
        get_illustration_dataset = None  # type: ignore

# Props whose vector illustration is loaded directly from the SVG/PNG dataset
_DATASET_ICON_PROPS = {
    "apple", "orange", "fruit_mix", "car", "train", "rocket", "bicycle",
    "airplane", "boat", "runner", "bus",
    "ball", "spring", "pendulum", "wave", "coin", "clock", "tank",
    "knight", "lightbulb", "beaker", "magnet",
    "pulley", "inclined_plane", "gear", "thermometer", "atom",
    "right_triangle", "rectangle_plot", "cylinder_3d", "parabola_graph", "matrix_grid",
    "circle_compass", "sphere_3d", "cone_3d", "cube_3d", "ladder_wall",
    "dice", "playing_card", "bar_chart", "bell_curve", "piggy_bank",
    "ticket", "pizza_fraction", "house_building",
    "binary_tree", "graph_network", "linked_list",
}


def _load_dataset_mobject(prop_type: str, target_height: float = 1.45) -> Optional[Mobject]:
    """Loads a crisp vector SVGMobject (or ImageMobject for PNG) from the illustration dataset."""
    if get_illustration_dataset is None:
        return None
    try:
        ds = get_illustration_dataset()
        asset = ds.get_asset_for_prop(prop_type)
        if asset is None or not asset.file_path:
            return None
        if asset.file_path.lower().endswith(".svg"):
            mob: Mobject = SVGMobject(asset.file_path)
        else:
            mob = ImageMobject(asset.file_path)
        if mob.height > 1e-6:
            mob.scale_to_fit_height(target_height)
        return mob
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Individual Vector Icon / Prop Builders (normalized ~1.2–2.4 Manim units)
# ─────────────────────────────────────────────────────────────────────────────

def _draw_apple(scale: float = 1.0) -> VGroup:
    """Crisp vector illustration of a red apple with glossy highlight, stem, and leaf."""
    left_lobe = Ellipse(width=0.68, height=0.80, fill_color="#DC2626", fill_opacity=1.0, stroke_color="#991B1B", stroke_width=2.0).shift(LEFT * 0.16)
    right_lobe = Ellipse(width=0.68, height=0.80, fill_color="#EF4444", fill_opacity=1.0, stroke_color="#991B1B", stroke_width=2.0).shift(RIGHT * 0.16)
    core_fill = Circle(radius=0.33, fill_color="#E11D48", fill_opacity=1.0, stroke_width=0).shift(DOWN * 0.03)
    gloss = Arc(radius=0.22, start_angle=math.radians(115), angle=math.radians(60), stroke_color="#FCA5A5", stroke_width=4.0).shift(LEFT * 0.18 + UP * 0.06)
    stem = Line([0.0, 0.30, 0], [0.06, 0.56, 0], stroke_color="#78350F", stroke_width=5.0)
    leaf = Ellipse(width=0.34, height=0.16, fill_color="#22C55E", fill_opacity=1.0, stroke_color="#15803D", stroke_width=1.5).rotate(math.radians(28)).move_to([0.22, 0.46, 0])
    return VGroup(left_lobe, right_lobe, core_fill, gloss, stem, leaf).scale(scale)


def _draw_orange(scale: float = 1.0) -> VGroup:
    """Crisp vector illustration of a bright orange with dimples, calyx, and leaf."""
    body = Circle(radius=0.44, fill_color="#F97316", fill_opacity=1.0, stroke_color="#C2410C", stroke_width=2.2)
    highlight = Arc(radius=0.31, start_angle=math.radians(110), angle=math.radians(55), stroke_color="#FDBA74", stroke_width=3.8)
    dimples = VGroup(
        Dot([0.16, -0.14, 0], radius=0.025, color="#EA580C"),
        Dot([0.24, -0.02, 0], radius=0.025, color="#EA580C"),
        Dot([0.08, -0.24, 0], radius=0.022, color="#EA580C"),
        Dot([-0.14, -0.18, 0], radius=0.022, color="#EA580C"),
    )
    calyx = Dot([0.0, 0.42, 0], radius=0.065, color="#15803D")
    leaf = Ellipse(width=0.34, height=0.15, fill_color="#22C55E", fill_opacity=1.0, stroke_color="#15803D", stroke_width=1.4).rotate(math.radians(-22)).move_to([-0.20, 0.48, 0])
    return VGroup(body, highlight, dimples, calyx, leaf).scale(scale)


def _draw_fruit_mix(scale: float = 1.0) -> VGroup:
    """Side-by-side miniature Apple & Orange icon."""
    a = _draw_apple(scale=0.68).shift(LEFT * 0.34)
    o = _draw_orange(scale=0.68).shift(RIGHT * 0.34)
    return VGroup(a, o).scale(scale)


def _draw_mini_icon(token: str) -> Optional[Mobject]:
    low = (token or "").strip().lower()
    if "apple" in low and "orange" in low or low in ("both", "mix", "mixed"):
        return _draw_fruit_mix(0.45)
    if "apple" in low:
        return _draw_apple(0.42)
    if "orange" in low:
        return _draw_orange(0.42)
    if "coin" in low or "$" in low:
        return _draw_coin(0.38)
    return None


def _draw_box(
    label: Optional[str],
    crossed_out: bool,
    items: List[str],
    style: StylePalette,
    font: str,
) -> VGroup:
    """3D-styled crate/box with optional fruit peeking out and crossed-out label tag."""
    group = VGroup()

    # Optional peeking contents rendered behind the front face
    if items:
        peeking = VGroup()
        for tok in items[:3]:
            mini = _draw_mini_icon(tok)
            if mini is not None:
                peeking.add(mini)
        if len(peeking) > 0:
            peeking.arrange(RIGHT, buff=0.08).move_to([0, 0.72, 0])
            group.add(peeking)

    # Top lid trapezoid for subtle 3D depth
    lid = Polygon(
        [-0.95, 0.55, 0],
        [0.95, 0.55, 0],
        [0.72, 0.85, 0],
        [-0.72, 0.85, 0],
        fill_color="#92400E",
        fill_opacity=0.90,
        stroke_color="#D97706",
        stroke_width=2.0,
    )
    front = RoundedRectangle(
        corner_radius=0.10,
        width=1.90,
        height=1.18,
        fill_color="#B45309",
        fill_opacity=0.92,
        stroke_color="#F59E0B",
        stroke_width=2.2,
    ).move_to([0, -0.04, 0])
    # Subtle wood slat lines
    slat = Line([-0.88, 0.25, 0], [0.88, 0.25, 0], stroke_color="#78350F", stroke_width=1.6, stroke_opacity=0.65)
    group.add(lid, front, slat)

    # Front label plate
    tag_bg = RoundedRectangle(
        corner_radius=0.08,
        width=1.56,
        height=0.52,
        fill_color=style.surface,
        fill_opacity=0.96,
        stroke_color="#EF4444" if crossed_out else style.primary,
        stroke_width=2.0,
    ).move_to([0, -0.10, 0])
    group.add(tag_bg)

    if label:
        lbl = Text(label[:20], font_size=17, color=style.text_primary, weight=BOLD, font=font)
        fit_to_bounds(lbl, 1.40, 0.42)
        lbl.move_to(tag_bg)
        group.add(lbl)

    if crossed_out:
        x1 = Line(tag_bg.get_corner(UP + LEFT) + [0.12, -0.06, 0], tag_bg.get_corner(DOWN + RIGHT) + [-0.12, 0.06, 0], stroke_color="#EF4444", stroke_width=4.0)
        x2 = Line(tag_bg.get_corner(UP + RIGHT) + [-0.12, -0.06, 0], tag_bg.get_corner(DOWN + LEFT) + [0.12, 0.06, 0], stroke_color="#EF4444", stroke_width=4.0)
        group.add(x1, x2)

    return group


def _attach_vectors(target: Mobject, vectors: List[Dict[str, str]], style: StylePalette, font: str) -> VGroup:
    out = VGroup(target)
    for vec in vectors[:4]:
        direction = str(vec.get("dir", "right")).lower()
        color = vec.get("color") or style.accent
        v_lbl = str(vec.get("label") or "")[:18]
        if direction == "right":
            start = target.get_right() + RIGHT * 0.08
            end = start + RIGHT * 1.05
            lbl_dir = UP
        elif direction == "left":
            start = target.get_left() + LEFT * 0.08
            end = start + LEFT * 1.05
            lbl_dir = UP
        elif direction == "up":
            start = target.get_top() + UP * 0.08
            end = start + UP * 0.95
            lbl_dir = RIGHT
        else:
            start = target.get_bottom() + DOWN * 0.08
            end = start + DOWN * 0.95
            lbl_dir = RIGHT
        arr = Arrow(start, end, color=color, buff=0.02, stroke_width=3.5, max_tip_length_to_length_ratio=0.25)
        out.add(arr)
        if v_lbl:
            t = Text(v_lbl, font_size=15, color=color, weight=BOLD, font=font)
            t.next_to(arr, lbl_dir, buff=0.08)
            out.add(t)
    return out


def _draw_car(style: StylePalette, vectors: List[Dict[str, str]], font: str) -> VGroup:
    chassis = RoundedRectangle(corner_radius=0.14, width=1.80, height=0.52, fill_color=style.primary, fill_opacity=0.95, stroke_color="#93C5FD", stroke_width=2.0)
    cabin = Polygon(
        [-0.55, 0.24, 0],
        [-0.28, 0.62, 0],
        [0.34, 0.62, 0],
        [0.62, 0.24, 0],
        fill_color="#1E3A8A",
        fill_opacity=0.92,
        stroke_color="#93C5FD",
        stroke_width=1.8,
    )
    window = Polygon(
        [-0.42, 0.29, 0],
        [-0.22, 0.54, 0],
        [0.26, 0.54, 0],
        [0.46, 0.29, 0],
        fill_color="#BAE6FD",
        fill_opacity=0.80,
        stroke_width=0,
    )
    headlight = Dot([0.88, 0.04, 0], radius=0.08, color="#FDE047")
    w_left = VGroup(Circle(radius=0.22, fill_color="#111827", fill_opacity=1.0, stroke_color="#94A3B8", stroke_width=2.5), Dot(ORIGIN, radius=0.07, color="#E2E8F0")).move_to([-0.52, -0.28, 0])
    w_right = VGroup(Circle(radius=0.22, fill_color="#111827", fill_opacity=1.0, stroke_color="#94A3B8", stroke_width=2.5), Dot(ORIGIN, radius=0.07, color="#E2E8F0")).move_to([0.52, -0.28, 0])
    car = VGroup(chassis, cabin, window, headlight, w_left, w_right)
    return _attach_vectors(car, vectors, style, font)


def _draw_track(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    road = Rectangle(width=9.2, height=0.26, fill_color="#1E293B", fill_opacity=0.90, stroke_color=style.surface_border, stroke_width=1.6)
    dash = DashedLine([-4.4, 0, 0], [4.4, 0, 0], stroke_color=style.accent, stroke_width=2.0, dash_length=0.28)
    ticks = VGroup(*[Line([x, -0.18, 0], [x, -0.32, 0], stroke_color=style.text_muted, stroke_width=1.5) for x in (-4.0, -2.0, 0.0, 2.0, 4.0)])
    grp = VGroup(road, dash, ticks)
    if label:
        t = Text(label[:36], font_size=16, color=style.text_muted, font=font).next_to(road, DOWN, buff=0.24)
        grp.add(t)
    return grp


def _draw_ball(style: StylePalette, vectors: List[Dict[str, str]], font: str) -> VGroup:
    sphere = Circle(radius=0.40, fill_color=style.primary, fill_opacity=0.95, stroke_color="#BAE6FD", stroke_width=2.2)
    shine = Dot([-0.14, 0.14, 0], radius=0.09, color="#FFFFFF").set_opacity(0.65)
    return _attach_vectors(VGroup(sphere, shine), vectors, style, font)


def _draw_rocket(style: StylePalette, vectors: List[Dict[str, str]], font: str) -> VGroup:
    body = RoundedRectangle(corner_radius=0.14, width=0.52, height=1.10, fill_color="#E2E8F0", fill_opacity=0.96, stroke_color=style.primary, stroke_width=2.0)
    nose = Polygon([-0.26, 0.52, 0], [0.26, 0.52, 0], [0.0, 0.96, 0], fill_color="#EF4444", fill_opacity=1.0, stroke_color="#991B1B", stroke_width=1.6)
    fin_l = Polygon([-0.26, -0.22, 0], [-0.52, -0.56, 0], [-0.26, -0.54, 0], fill_color="#EF4444", fill_opacity=1.0, stroke_width=0)
    fin_r = Polygon([0.26, -0.22, 0], [0.52, -0.56, 0], [0.26, -0.54, 0], fill_color="#EF4444", fill_opacity=1.0, stroke_width=0)
    porthole = Circle(radius=0.13, fill_color="#38BDF8", fill_opacity=1.0, stroke_color="#0F172A", stroke_width=2.0).move_to([0, 0.14, 0])
    flame = Polygon([-0.16, -0.56, 0], [0.16, -0.56, 0], [0.0, -1.02, 0], fill_color="#F59E0B", fill_opacity=0.95, stroke_width=0)
    return _attach_vectors(VGroup(flame, fin_l, fin_r, body, nose, porthole), vectors, style, font)


def _draw_block_force(label: Optional[str], style: StylePalette, vectors: List[Dict[str, str]], font: str) -> VGroup:
    block = RoundedRectangle(corner_radius=0.10, width=1.35, height=1.05, fill_color=style.surface, fill_opacity=0.96, stroke_color=style.primary, stroke_width=2.6)
    floor = Line([-2.2, -0.56, 0], [2.2, -0.56, 0], stroke_color=style.text_muted, stroke_width=2.2)
    core = VGroup(floor, block)
    if label:
        t = Text(label[:14], font_size=18, color=style.text_primary, weight=BOLD, font=font).move_to(block)
        core.add(t)
    return _attach_vectors(core, vectors, style, font)


def _draw_spring(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    wall = Line([-2.2, -0.65, 0], [-2.2, 0.65, 0], stroke_color=style.text_muted, stroke_width=4.0)
    pts = [[-2.2, 0.0, 0], [-1.85, 0.0, 0]]
    for k in range(7):
        x_val = -1.65 + k * 0.34
        y_val = 0.28 if k % 2 == 0 else -0.28
        pts.append([x_val, y_val, 0])
    pts.append([0.75, 0.0, 0])
    coil = VMobject(stroke_color=style.secondary, stroke_width=3.0)
    coil.set_points_as_corners([np.array(p) for p in pts])
    mass = RoundedRectangle(corner_radius=0.08, width=0.95, height=0.82, fill_color=style.surface, fill_opacity=0.95, stroke_color=style.primary, stroke_width=2.4).move_to([1.22, 0.0, 0])
    grp = VGroup(wall, coil, mass)
    if label:
        grp.add(Text(label[:14], font_size=16, color=style.text_primary, weight=BOLD, font=font).move_to(mass))
    return grp


def _draw_pendulum(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    pivot_bar = Line([-0.9, 1.0, 0], [0.9, 1.0, 0], stroke_color=style.text_muted, stroke_width=3.5)
    pivot_dot = Dot([0, 1.0, 0], radius=0.07, color=style.accent)
    bob_pos = np.array([0.85, -0.45, 0])
    rod = Line([0, 1.0, 0], bob_pos, stroke_color=style.text_primary, stroke_width=2.6)
    bob = Circle(radius=0.28, fill_color=style.primary, fill_opacity=0.95, stroke_color="#BAE6FD", stroke_width=2.0).move_to(bob_pos)
    arc = Arc(radius=1.68, start_angle=-math.pi / 2 - 0.55, angle=1.1, stroke_color=style.accent, stroke_width=1.6).shift([0, 1.0, 0])
    grp = VGroup(arc, pivot_bar, rod, pivot_dot, bob)
    if label:
        grp.add(Text(label[:18], font_size=15, color=style.accent, font=font).next_to(bob, DOWN, buff=0.18))
    return grp


def _draw_battery(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    lead_l = Line([-0.9, 0, 0], [-0.18, 0, 0], stroke_color=style.text_muted, stroke_width=2.6)
    pos_plate = Line([-0.18, -0.48, 0], [-0.18, 0.48, 0], stroke_color=style.accent, stroke_width=4.0)
    neg_plate = Line([0.18, -0.26, 0], [0.18, 0.26, 0], stroke_color=style.primary, stroke_width=5.5)
    lead_r = Line([0.18, 0, 0], [0.9, 0, 0], stroke_color=style.text_muted, stroke_width=2.6)
    plus_t = Text("+", font_size=16, color=style.accent, weight=BOLD, font=font).move_to([-0.38, 0.34, 0])
    grp = VGroup(lead_l, pos_plate, neg_plate, lead_r, plus_t)
    if label:
        grp.add(Text(label[:18], font_size=16, color=style.text_primary, weight=BOLD, font=font).next_to(grp, DOWN, buff=0.2))
    return grp


def _draw_resistor(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    pts = [[-1.2, 0, 0], [-0.75, 0, 0], [-0.60, 0.26, 0], [-0.36, -0.26, 0], [-0.12, 0.26, 0], [0.12, -0.26, 0], [0.36, 0.26, 0], [0.60, -0.26, 0], [0.75, 0, 0], [1.2, 0, 0]]
    zig = VMobject(stroke_color=style.secondary, stroke_width=3.2)
    zig.set_points_as_corners([np.array(p) for p in pts])
    grp = VGroup(zig)
    if label:
        grp.add(Text(label[:18], font_size=16, color=style.text_primary, weight=BOLD, font=font).next_to(zig, UP, buff=0.2))
    return grp


def _draw_wave(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    axis = DashedLine([-3.2, 0, 0], [3.2, 0, 0], stroke_color=style.text_muted, stroke_width=1.4)
    xs = np.linspace(-3.0, 3.0, 90)
    pts = [np.array([x, 0.65 * math.sin(2.1 * x), 0.0]) for x in xs]
    curve = VMobject(stroke_color=style.primary, stroke_width=3.6)
    curve.set_points_smoothly(pts)
    crest1 = Dot([math.pi / (2 * 2.1), 0.65, 0], radius=0.07, color=style.accent)
    crest2 = Dot([math.pi / (2 * 2.1) - 2 * math.pi / 2.1, 0.65, 0], radius=0.07, color=style.accent)
    lam_line = Arrow(crest2.get_center() + UP * 0.22, crest1.get_center() + UP * 0.22, color=style.accent, buff=0.05, stroke_width=2.2)
    lam_lbl = Text(label[:20] if label else "λ", font_size=16, color=style.accent, weight=BOLD, font=font).next_to(lam_line, UP, buff=0.08)
    return VGroup(axis, curve, crest1, crest2, lam_line, lam_lbl)


def _draw_array_cells(
    items: List[str],
    highlight_indices: List[int],
    pointer_labels: Dict[str, int],
    label: Optional[str],
    style: StylePalette,
    font: str,
    mono: str,
) -> VGroup:
    vals = items[:8] if items else ["2", "7", "11", "15"]
    cells = VGroup()
    hl_set = set(highlight_indices)
    for idx, val in enumerate(vals):
        is_hl = idx in hl_set
        stroke_c = style.accent if is_hl else style.primary
        fill_c = "#1E293B" if not is_hl else "#2D2206"
        box = RoundedRectangle(corner_radius=0.08, width=0.92, height=0.82, fill_color=fill_c, fill_opacity=0.96, stroke_color=stroke_c, stroke_width=2.8 if is_hl else 1.8)
        v_txt = Text(str(val)[:7], font_size=20, color=style.accent if is_hl else style.text_primary, weight=BOLD, font=mono).move_to(box)
        i_txt = Text(str(idx), font_size=12, color=style.text_muted, font=mono).next_to(box, UP, buff=0.08)
        cells.add(VGroup(box, v_txt, i_txt))
    cells.arrange(RIGHT, buff=0.14)

    grp = VGroup(cells)
    # Render pointer arrows under target cells
    for p_name, p_idx in pointer_labels.items():
        if 0 <= p_idx < len(cells):
            target_box = cells[p_idx][0]
            arr = Arrow(target_box.get_bottom() + DOWN * 0.58, target_box.get_bottom() + DOWN * 0.06, color=style.success, buff=0.02, stroke_width=3.0, max_tip_length_to_length_ratio=0.30)
            p_lbl = Text(str(p_name)[:10], font_size=15, color=style.success, weight=BOLD, font=mono).next_to(arr, DOWN, buff=0.06)
            grp.add(arr, p_lbl)

    if label:
        title = Text(label[:36], font_size=16, color=style.secondary, weight=BOLD, font=font).next_to(cells, UP, buff=0.28)
        grp.add(title)
    return grp


def _draw_hash_map(items: List[str], highlight_indices: List[int], label: Optional[str], style: StylePalette, font: str, mono: str) -> VGroup:
    entries = items[:5] if items else ["2 -> 0", "7 -> 1"]
    rows = VGroup()
    hl_set = set(highlight_indices)
    for idx, entry in enumerate(entries):
        is_hl = idx in hl_set
        row_bg = RoundedRectangle(
            corner_radius=0.08,
            width=2.6,
            height=0.46,
            fill_color="#0F291E" if is_hl else style.surface,
            fill_opacity=0.96,
            stroke_color=style.success if is_hl else style.surface_border,
            stroke_width=2.2 if is_hl else 1.2,
        )
        t = Text(str(entry)[:22], font_size=16, color=style.success if is_hl else style.text_primary, weight=BOLD if is_hl else "NORMAL", font=mono).move_to(row_bg)
        rows.add(VGroup(row_bg, t))
    rows.arrange(DOWN, buff=0.09)
    frame = RoundedRectangle(
        corner_radius=0.14,
        width=rows.width + 0.36,
        height=rows.height + 0.42,
        fill_color="#090D16",
        fill_opacity=0.92,
        stroke_color=style.secondary,
        stroke_width=1.8,
    )
    rows.move_to(frame)
    hdr = Text(label[:24] if label else "Hash Map", font_size=15, color=style.secondary, weight=BOLD, font=font).next_to(frame, UP, buff=0.12)
    return VGroup(frame, rows, hdr)


def _draw_stack(items: List[str], highlight_indices: List[int], label: Optional[str], style: StylePalette, font: str, mono: str) -> VGroup:
    vals = items[:5] if items else ["(", "["]
    blocks = VGroup()
    for idx, v in enumerate(vals):
        is_top = (idx == len(vals) - 1) or (idx in highlight_indices)
        b = RoundedRectangle(corner_radius=0.06, width=1.6, height=0.42, fill_color=style.surface, fill_opacity=0.96, stroke_color=style.accent if is_top else style.primary, stroke_width=2.0)
        t = Text(str(v)[:14], font_size=16, color=style.accent if is_top else style.text_primary, font=mono).move_to(b)
        blocks.add(VGroup(b, t))
    blocks.arrange(UP, buff=0.07)
    bucket_h = max(1.6, blocks.height + 0.3)
    left_w = Line([-0.92, bucket_h / 2, 0], [-0.92, -bucket_h / 2, 0], stroke_color=style.text_muted, stroke_width=3.0)
    right_w = Line([0.92, bucket_h / 2, 0], [0.92, -bucket_h / 2, 0], stroke_color=style.text_muted, stroke_width=3.0)
    bot_w = Line([-0.92, -bucket_h / 2, 0], [0.92, -bucket_h / 2, 0], stroke_color=style.text_muted, stroke_width=3.0)
    blocks.align_to(bot_w, DOWN).shift(UP * 0.12)
    grp = VGroup(left_w, right_w, bot_w, blocks)
    if label:
        grp.add(Text(label[:20], font_size=15, color=style.primary, weight=BOLD, font=font).next_to(bot_w, DOWN, buff=0.16))
    return grp


def _draw_balance_scale(items: List[str], style: StylePalette, font: str) -> VGroup:
    fulcrum = Triangle(fill_color=style.accent, fill_opacity=0.9, stroke_color=style.accent, stroke_width=2.0).scale(0.36).move_to([0, -0.45, 0])
    beam = Line([-2.0, 0.0, 0], [2.0, 0.0, 0], stroke_color=style.text_primary, stroke_width=4.0)
    pan_l = RoundedRectangle(corner_radius=0.08, width=1.55, height=0.56, fill_color=style.surface, fill_opacity=0.95, stroke_color=style.primary, stroke_width=2.2).move_to([-1.65, 0.34, 0])
    pan_r = RoundedRectangle(corner_radius=0.08, width=1.55, height=0.56, fill_color=style.surface, fill_opacity=0.95, stroke_color=style.success, stroke_width=2.2).move_to([1.65, 0.34, 0])
    lhs_txt = Text((items[0] if len(items) > 0 else "LHS")[:16], font_size=17, color=style.primary, weight=BOLD, font=font).move_to(pan_l)
    rhs_txt = Text((items[1] if len(items) > 1 else "RHS")[:16], font_size=17, color=style.success, weight=BOLD, font=font).move_to(pan_r)
    return VGroup(fulcrum, beam, pan_l, pan_r, lhs_txt, rhs_txt)


def _draw_ladder_wall(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    wall = Line([-1.2, -0.8, 0], [-1.2, 1.2, 0], stroke_color=style.text_muted, stroke_width=5.0)
    ground = Line([-1.2, -0.8, 0], [1.6, -0.8, 0], stroke_color=style.text_muted, stroke_width=4.0)
    ladder = Line([-1.2, 0.95, 0], [1.15, -0.8, 0], stroke_color=style.accent, stroke_width=4.5)
    rt_angle = Polygon([-1.2, -0.8, 0], [-0.95, -0.8, 0], [-0.95, -0.55, 0], [-1.2, -0.55, 0], stroke_color=style.primary, stroke_width=1.8, fill_opacity=0)
    grp = VGroup(wall, ground, rt_angle, ladder)
    if label:
        grp.add(Text(label[:22], font_size=16, color=style.accent, weight=BOLD, font=font).next_to(ladder, UP + RIGHT, buff=-0.2))
    return grp


def _draw_coin(scale: float = 1.0) -> VGroup:
    outer = Circle(radius=0.38, fill_color="#F59E0B", fill_opacity=1.0, stroke_color="#FDE047", stroke_width=2.6)
    inner = Circle(radius=0.28, stroke_color="#B45309", stroke_width=1.5, fill_opacity=0)
    sym = Text("$", font_size=24, color="#78350F", weight=BOLD)
    return VGroup(outer, inner, sym).scale(scale)


def _draw_price_tag(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    body = Polygon([-0.9, -0.35, 0], [0.65, -0.35, 0], [1.0, 0.0, 0], [0.65, 0.35, 0], [-0.9, 0.35, 0], fill_color=style.surface, fill_opacity=0.96, stroke_color=style.accent, stroke_width=2.4)
    hole = Circle(radius=0.08, fill_color=style.background, fill_opacity=1.0, stroke_color=style.accent, stroke_width=1.6).move_to([0.65, 0, 0])
    lbl = Text((label or "SALE")[:14], font_size=18, color=style.accent, weight=BOLD, font=font).move_to([-0.1, 0, 0])
    return VGroup(body, hole, lbl)


def _draw_knight(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    shield = Polygon([-0.42, 0.45, 0], [0.42, 0.45, 0], [0.38, -0.15, 0], [0.0, -0.55, 0], [-0.38, -0.15, 0], fill_color=style.surface, fill_opacity=0.96, stroke_color=style.primary, stroke_width=2.4)
    visor = Line([-0.24, 0.14, 0], [0.24, 0.14, 0], stroke_color=style.accent, stroke_width=3.2)
    grp = VGroup(shield, visor)
    if label:
        grp.add(Text(label[:14], font_size=16, color=style.text_primary, weight=BOLD, font=font).next_to(shield, DOWN, buff=0.14))
    return grp


def _draw_clock(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    face = Circle(radius=0.48, fill_color=style.surface, fill_opacity=0.96, stroke_color=style.primary, stroke_width=2.6)
    h_hand = Line(ORIGIN, [0.0, 0.26, 0], stroke_color=style.text_primary, stroke_width=3.2)
    m_hand = Line(ORIGIN, [0.24, 0.10, 0], stroke_color=style.accent, stroke_width=2.4)
    pin = Dot(ORIGIN, radius=0.05, color=style.accent)
    grp = VGroup(face, h_hand, m_hand, pin)
    if label:
        grp.add(Text(label[:18], font_size=16, color=style.text_primary, font=font).next_to(face, DOWN, buff=0.15))
    return grp


def _draw_tank(label: Optional[str], style: StylePalette, font: str) -> VGroup:
    vessel = RoundedRectangle(corner_radius=0.10, width=1.45, height=1.25, fill_color=style.surface, fill_opacity=0.90, stroke_color=style.text_muted, stroke_width=2.4)
    water = Rectangle(width=1.35, height=0.72, fill_color="#0284C7", fill_opacity=0.75, stroke_width=0).align_to(vessel, DOWN).shift(UP * 0.05)
    grp = VGroup(vessel, water)
    if label:
        grp.add(Text(label[:18], font_size=16, color=style.text_primary, weight=BOLD, font=font).move_to(water))
    return grp


# ─────────────────────────────────────────────────────────────────────────────
# Unified VisualProp Dispatcher
# ─────────────────────────────────────────────────────────────────────────────

def build_visual_prop_mobject(
    el: VisualPropPrimitive,
    style: StylePalette,
    frame_w: float,
    frame_h: float,
) -> Mobject:
    """Renders any validated `VisualPropPrimitive` into a positioned Manim Mobject."""
    font = pick_font(style.font_family)
    mono = pick_mono_font(style.mono_font_family)
    pt = el.prop_type

    # Try loading from the SVG/PNG illustration dataset first for icon/object props
    dataset_mob: Optional[Mobject] = None
    if pt in _DATASET_ICON_PROPS and not el.vector_arrows and not el.items:
        dataset_mob = _load_dataset_mobject(pt, target_height=1.45)

    if dataset_mob is not None:
        mob: Mobject = dataset_mob
    elif pt == "apple":
        mob = _draw_apple(1.0)
    elif pt == "orange":
        mob = _draw_orange(1.0)
    elif pt == "fruit_mix":
        mob = _draw_fruit_mix(1.0)
    elif pt in ("box", "box_mislabeled"):
        mob = _draw_box(el.label, el.crossed_out or (pt == "box_mislabeled"), el.items, style, font)
    elif pt == "car":
        mob = _draw_car(style, el.vector_arrows, font)
    elif pt == "track":
        mob = _draw_track(el.label, style, font)
    elif pt == "ball":
        mob = _draw_ball(style, el.vector_arrows, font)
    elif pt == "rocket":
        mob = _draw_rocket(style, el.vector_arrows, font)
    elif pt == "block_force":
        mob = _draw_block_force(el.label, style, el.vector_arrows, font)
    elif pt == "spring":
        mob = _draw_spring(el.label, style, font)
    elif pt == "pendulum":
        mob = _draw_pendulum(el.label, style, font)
    elif pt == "battery":
        mob = _draw_battery(el.label, style, font)
    elif pt == "resistor":
        mob = _draw_resistor(el.label, style, font)
    elif pt == "wave":
        mob = _draw_wave(el.label, style, font)
    elif pt == "array_cells":
        mob = _draw_array_cells(el.items, el.highlight_indices, el.pointer_labels, el.label, style, font, mono)
    elif pt == "hash_map":
        mob = _draw_hash_map(el.items, el.highlight_indices, el.label, style, font, mono)
    elif pt == "pointer":
        arr = Arrow([0, -0.55, 0], [0, 0.05, 0], color=el.color or style.success, buff=0, stroke_width=3.5)
        lbl = Text((el.label or "i")[:12], font_size=17, color=el.color or style.success, weight=BOLD, font=mono).next_to(arr, DOWN, buff=0.08)
        mob = VGroup(arr, lbl)
    elif pt == "stack":
        mob = _draw_stack(el.items, el.highlight_indices, el.label, style, font, mono)
    elif pt == "tree_node":
        c = Circle(radius=0.42, fill_color=style.surface, fill_opacity=0.95, stroke_color=el.color or style.primary, stroke_width=2.4)
        t = Text((el.label or "N")[:10], font_size=17, color=style.text_primary, weight=BOLD, font=mono).move_to(c)
        mob = VGroup(c, t)
    elif pt == "balance_scale":
        mob = _draw_balance_scale(el.items, style, font)
    elif pt == "ladder_wall":
        mob = _draw_ladder_wall(el.label, style, font)
    elif pt == "coin":
        mob = _draw_coin(1.0)
    elif pt == "price_tag":
        mob = _draw_price_tag(el.label, style, font)
    elif pt == "knight":
        mob = _draw_knight(el.label, style, font)
    elif pt == "clock":
        mob = _draw_clock(el.label, style, font)
    elif pt == "tank":
        mob = _draw_tank(el.label, style, font)
    else:
        mob = RoundedRectangle(corner_radius=0.14, width=1.6, height=0.9, fill_color=style.surface, stroke_color=style.primary)

    # Optional label under standalone icons (apple, orange, car, ball, rocket, coin)
    if el.label and pt in ("apple", "orange", "fruit_mix", "car", "ball", "rocket", "coin"):
        lbl_m = Text(el.label[:28], font_size=16, color=style.text_primary, weight=BOLD, font=font).next_to(mob, DOWN, buff=0.14)
        mob = VGroup(mob, lbl_m)

    # Optional status badge pill underneath
    if el.badge:
        b_col = el.badge_color or style.accent
        b_txt = Text(el.badge[:28], font_size=14, color=b_col, weight=BOLD, font=font)
        b_pill = RoundedRectangle(
            corner_radius=0.10,
            width=b_txt.width + 0.34,
            height=b_txt.height + 0.18,
            fill_color=style.surface,
            fill_opacity=0.95,
            stroke_color=b_col,
            stroke_width=1.6,
        )
        b_txt.move_to(b_pill)
        badge_grp = VGroup(b_pill, b_txt).next_to(mob, DOWN, buff=0.16)
        mob = VGroup(mob, badge_grp)

    fit_to_bounds(mob, frame_w * 0.84, frame_h * 0.56)
    mob.scale(el.scale * el.size).set_opacity(el.opacity).set_z_index(el.z_index)
    mob.move_to(norm_to_manim(el.position, el.zone, frame_w, frame_h))
    return mob
