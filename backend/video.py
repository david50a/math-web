"""
video.py - Manim renderer for the math-solver videos.

Every scene shares the same "chrome": an animated title card that settles into
a header, a step counter pill, a glowing progress bar, a glassmorphic caption
strip, and a highlighted fade-out outro.
Public API (unchanged): UniversalMathAnimation, MathStepsScene,
GeometrySolverScene, WordProblemManimScene, generate_solver_video,
render_word_problem_manim.
"""
import sys
import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(BASE_DIR, "engine")
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)
if ENGINE_DIR not in sys.path:
    sys.path.append(ENGINE_DIR)

from manim import *
import re
import math
import ast
import subprocess
import tempfile
import shutil
import traceback
from math_models import MathStep, Node, Const, Var, Add, Mul, Pow, Sin, Cos, Exp, Ln, to_latex as ml_to_latex, to_string
from typing import List
import textwrap
import numpy as np


# ══════════════════════════════════════════════════════════════════════════════
# THEME
# ══════════════════════════════════════════════════════════════════════════════

B3_BG         = "#0B0F17"  # Deep obsidian chalkboard
B3_CARD       = "#131A26"  # Translucent card surface
B3_CARD_EDGE  = "#243044"  # Subtle card border
B3_BLUE       = "#58C4DD"  # Sky blue
B3_DARK_BLUE  = "#29ABCA"  # Deep blue accent
B3_TEAL       = "#5CD0B3"  # Mint teal
B3_GREEN      = "#83C167"  # Emerald green
B3_YELLOW     = "#F5D547"  # Notation yellow
B3_GOLD       = "#E8C15A"  # Warm gold
B3_RED        = "#FC6255"  # Coral red
B3_MAROON     = "#C55F73"  # Rose maroon
B3_PURPLE     = "#9A72AC"  # Purple
B3_WHITE      = "#ECEFF4"  # Chalkboard white
B3_DIM        = "#94A3B8"  # Subtle grey
B3_GRID       = "#1E293B"  # Muted grid

RULE_COLORS = {
    "Power Rule":    B3_YELLOW,
    "Product Rule":  B3_PURPLE,
    "Sum Rule":      B3_BLUE,
    "Chain Rule":    B3_RED,
    "Constant Rule": B3_TEAL,
    "Quotient Rule": B3_MAROON,
    "Difference":    B3_TEAL,
    "Substitution":  B3_PURPLE,
    "Integration":   B3_GREEN,
    "Quadratic":     B3_GOLD,
    "Factoring":     B3_TEAL,
    "Elimination":   B3_BLUE,
}

# Layout (frame is 14.22 x 8 units)
CAPTION_Y   = -3.05            # centre line of the caption strip
PANEL_X     = 3.85             # centre x of the right-hand panel
PANEL_W     = 5.4
PANEL_H     = 2.3
AXES_CENTER = np.array([-3.35, -0.05, 0.0])


def _pick_font() -> str:
    """Use a clean sans-serif if one is installed; otherwise Manim's default."""
    try:
        import manimpango
        available = set(manimpango.list_fonts())
    except Exception:
        return ""
    for name in ("Inter", "SF Pro Display", "Segoe UI", "Helvetica Neue",
                 "Helvetica", "Arial", "DejaVu Sans"):
        if name in available:
            return name
    return ""


def _pick_mono_font() -> str:
    """Use a clean monospace font if installed; otherwise fall back to FONT."""
    try:
        import manimpango
        available = set(manimpango.list_fonts())
    except Exception:
        return ""
    for name in ("Consolas", "Fira Code", "JetBrains Mono", "DejaVu Sans Mono", "Courier New"):
        if name in available:
            return name
    return ""


FONT = _pick_font()
MONO_FONT = _pick_mono_font() or FONT


def T(text, font_size=24, color=B3_WHITE, **kwargs):
    """Text with the project font applied."""
    return Text(str(text), font_size=font_size, color=color, font=FONT, **kwargs)


def _log_error(context: str):
    print(f"[video] {context} failed:", file=sys.stderr)
    traceback.print_exc()


# ══════════════════════════════════════════════════════════════════════════════
# COMPATIBILITY STUB
# ══════════════════════════════════════════════════════════════════════════════

class PiCreature(VGroup):
    """Backwards-compatibility stub (character removed)."""
    def __init__(self, *args, **kwargs):
        super().__init__()

    def look_at(self, *args, **kwargs):
        return Wait(0.01)

    def blink(self, *args, **kwargs):
        return Wait(0.01)

    def cheer(self, *args, **kwargs):
        return Wait(0.01)


# ══════════════════════════════════════════════════════════════════════════════
# RICH TEXT: plain words + inline LaTeX, so no raw "\Delta x" ever hits the screen
# ══════════════════════════════════════════════════════════════════════════════

_UNICODE_TO_TEX = {
    "→": r"$\rightarrow$", "≠": r"$\neq$", "≤": r"$\leq$", "≥": r"$\geq$",
    "×": r"$\times$", "·": r"$\cdot$", "±": r"$\pm$", "π": r"$\pi$",
    "∞": r"$\infty$", "θ": r"$\theta$", "Δ": r"$\Delta$", "∫": r"$\int$",
    "∑": r"$\sum$", "²": r"$^2$", "³": r"$^3$", "−": "-", "–": "--", "—": "---",
}
_TEX_TO_UNICODE = {
    r"\Delta": "Δ", r"\to": "→", r"\rightarrow": "→", r"\sum": "Σ", r"\int": "∫",
    r"\cdot": "·", r"\times": "×", r"\pi": "π", r"\infty": "∞", r"\theta": "θ",
    r"\leq": "≤", r"\geq": "≥", r"\neq": "≠", r"\pm": "±", r"\det": "det",
    r"\hat": "", r"\imath": "i", r"\jmath": "j", r"\dfrac": "", r"\frac": "",
}
_FUNC_TOKEN = re.compile(r"^[A-Za-z]'?\([^)]*\)[,.;:]*$")


_SHORT_WORDS = frozenset(
    "a i an as at be by do go if in is it me my no of on or so to up us we and are but can for "
    "has the was you not use get set let put add try see".split())


def _is_mathy_short(tok: str) -> bool:
    """Short token that reads as math (x, 0, dx, =, +) rather than an English word."""
    core = tok.rstrip(",.;:")
    return (0 < len(core) <= 3 and core.lower() not in _SHORT_WORDS
            and re.fullmatch(r"[A-Za-z0-9=+\-*/]+", core) is not None)


def _mark_math(text: str) -> str:
    """Wrap math-looking tokens of an unmarked sentence in $...$."""
    toks = text.split()
    flags = [any(c in t for c in "\\^_{}") or bool(_FUNC_TOKEN.match(t)) for t in toks]
    bridged = flags[:]
    for i in range(1, len(toks)):
        prev_is_math = bridged[i - 1]
        if not flags[i] and prev_is_math and _is_mathy_short(toks[i]) and not toks[i - 1].endswith((",", ".", ";", ":")):
            bridged[i] = True
    out, run = [], []

    def flush():
        if run:
            out.append("$" + " ".join(run) + "$")
            run.clear()

    for tok, is_math in zip(toks, bridged):
        if is_math:
            m = re.match(r"^(.*?)([,.;:]*)$", tok)
            run.append(m.group(1))
            if m.group(2):
                flush()
                out[-1] += m.group(2)
        else:
            flush()
            out.append(tok)
    flush()
    return " ".join(out)


def _wrap_marked(marked: str, width: int) -> List[str]:
    """Word-wrap without ever splitting inside a $...$ run."""
    protected = re.sub(r"\$[^$]*\$", lambda m: m.group(0).replace(" ", "\u00a0"), marked)
    lines = textwrap.wrap(protected, width=width, break_long_words=False, break_on_hyphens=False)
    return [ln.replace("\u00a0", " ") for ln in lines]


def _escape_plain(s: str) -> str:
    for k, v in _UNICODE_TO_TEX.items():
        s = s.replace(k, v)
    return (s.replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")
             .replace("<", "$<$").replace(">", "$>$").replace("~", r"\textasciitilde{}"))


def _line_to_tex(line: str) -> str:
    parts = re.split(r"(\$[^$]*\$)", line)
    out = []
    for p in parts:
        if len(p) > 1 and p.startswith("$") and p.endswith("$"):
            out.append(p)
        elif p.strip():
            out.append(r"\textsf{" + _escape_plain(p) + "}")
        elif p:
            out.append(r"\ ")
    return "".join(out)


def _strip_tex(s: str) -> str:
    for k in sorted(_TEX_TO_UNICODE, key=len, reverse=True):
        s = s.replace(k, _TEX_TO_UNICODE[k])
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = s.replace("$", "").replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def rich_line(line: str, color=B3_WHITE, font_size=24):
    try:
        return Tex(_line_to_tex(line), color=color, font_size=font_size)
    except Exception:
        return T(_strip_tex(line), font_size=int(font_size * 0.85), color=color)


def rich_text(text: str, color=B3_WHITE, font_size=24, width_chars=78, line_buff=0.14):
    text = " ".join(str(text).split())
    marked = text if "$" in text else _mark_math(text)
    lines = _wrap_marked(marked, width_chars) or [" "]
    return VGroup(*[rich_line(ln, color, font_size) for ln in lines]).arrange(
        DOWN, aligned_edge=LEFT, buff=line_buff)


def reading_time(text: str, lo=1.8, hi=6.5) -> float:
    """How long a viewer needs to read a caption."""
    words = len(re.findall(r"\w+", str(text)))
    return min(hi, max(lo, 1.0 + 0.3 * words))


def _truncate(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def fit(mob, max_w=None, max_h=None):
    if max_w and mob.width > max_w:
        mob.scale_to_fit_width(max_w)
    if max_h and mob.height > max_h:
        mob.scale_to_fit_height(max_h)
    return mob


def safe_mathtex(latex, color=B3_WHITE, scale=1.0, font_size=48):
    try:
        m = MathTex(latex, color=color, font_size=font_size)
    except Exception:
        _log_error(f"MathTex({latex!r})")
        return T(_strip_tex(str(latex)), font_size=30, color=color)
    return m.scale(scale) if scale != 1 else m


def _nice_step(span: float, target: int = 5) -> float:
    raw = max(span, 1e-9) / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def _fmt_num(v) -> str:
    try:
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return f"{v:.2f}".rstrip("0").rstrip(".")
    except Exception:
        return str(v)


# ══════════════════════════════════════════════════════════════════════════════
# VISUAL POLISH HELPERS: BACKGROUND, CARDS, GLOW, TITLE, CAPTION
# ══════════════════════════════════════════════════════════════════════════════

def _hex_to_rgb(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _get_cached_background_path(w: int, h: int, fw: float, fh: float) -> str:
    """Renders and caches the static chalkboard + glow + dot-lattice background PNG once per resolution."""
    cache_dir = os.path.join(BASE_DIR, "media", "bg_cache")
    bg_path = os.path.join(cache_dir, f"bg_{w}x{h}.png")
    if os.path.exists(bg_path) and os.path.getsize(bg_path) > 0:
        return bg_path

    from PIL import Image
    os.makedirs(cache_dir, exist_ok=True)
    canvas = np.empty((h, w, 3), dtype=np.float32)
    canvas[:, :] = _hex_to_rgb(B3_BG)

    xs = np.linspace(-fw / 2.0, fw / 2.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(fh / 2.0, -fh / 2.0, h, dtype=np.float32)[:, None]

    glow_specs = (
        (-5.5, 2.8, 4.8, B3_BLUE, 0.035),
        (5.8, -2.5, 5.2, B3_PURPLE, 0.03),
        (0.0, 0.5, 3.8, B3_TEAL, 0.025),
    )
    for cx, cy, r, col_hex, alpha in glow_specs:
        mask = ((xs - cx) ** 2 + (ys - cy) ** 2) <= (r * r)
        rgb = np.array(_hex_to_rgb(col_hex), dtype=np.float32)
        canvas[mask] = canvas[mask] * (1.0 - alpha) + rgb * alpha

    dot_rgb = np.array(_hex_to_rgb(B3_GRID), dtype=np.float32)
    dot_alpha = 0.85
    dot_r_px = max(1.0, (0.016 / fw) * w)
    for xi in np.arange(-7.0, 7.5, 1.2):
        px_c = (xi / fw + 0.5) * (w - 1)
        x0, x1 = max(0, int(math.floor(px_c - dot_r_px - 1))), min(w, int(math.ceil(px_c + dot_r_px + 2)))
        for yi in np.arange(-4.0, 4.5, 1.2):
            py_c = (0.5 - yi / fh) * (h - 1)
            y0, y1 = max(0, int(math.floor(py_c - dot_r_px - 1))), min(h, int(math.ceil(py_c + dot_r_px + 2)))
            if x0 >= x1 or y0 >= y1:
                continue
            gx = np.arange(x0, x1, dtype=np.float32)[None, :] - px_c
            gy = np.arange(y0, y1, dtype=np.float32)[:, None] - py_c
            d2 = gx * gx + gy * gy
            cov = np.clip(1.0 - (np.sqrt(d2) - dot_r_px + 0.5), 0.0, 1.0) * dot_alpha
            sub = canvas[y0:y1, x0:x1]
            canvas[y0:y1, x0:x1] = sub * (1.0 - cov[:, :, None]) + dot_rgb * cov[:, :, None]

    img = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), mode="RGB")
    tmp_path = os.path.join(cache_dir, f"bg_{w}x{h}.{os.getpid()}.tmp.png")
    img.save(tmp_path, format="PNG", optimize=False)
    os.replace(tmp_path, bg_path)
    return bg_path


def make_3b1b_background(scene: Scene):
    """Deep obsidian chalkboard with subtle ambient corner glows and dot lattice."""
    scene.camera.background_color = B3_BG
    try:
        bg_path = _get_cached_background_path(
            int(config.pixel_width), int(config.pixel_height),
            float(config.frame_width), float(config.frame_height),
        )
        bg_img = ImageMobject(bg_path)
        bg_img.set(width=config.frame_width, height=config.frame_height).move_to(ORIGIN).set_z_index(-30)
        scene.add(bg_img)
        return bg_img, None
    except Exception:
        pass

    bg = Rectangle(
        width=config.frame_width + 0.5, height=config.frame_height + 0.5,
        fill_color=B3_BG, fill_opacity=1, stroke_width=0,
    ).set_z_index(-30)

    # Soft radial ambient glows for depth
    glows = VGroup(
        Circle(radius=4.8, fill_color=B3_BLUE, fill_opacity=0.035, stroke_width=0).move_to([-5.5, 2.8, 0]),
        Circle(radius=5.2, fill_color=B3_PURPLE, fill_opacity=0.03, stroke_width=0).move_to([5.8, -2.5, 0]),
        Circle(radius=3.8, fill_color=B3_TEAL, fill_opacity=0.025, stroke_width=0).move_to([0.0, 0.5, 0]),
    ).set_z_index(-25)

    dots = VGroup(*[
        Dot(point=[xi, yi, 0], radius=0.016, color=B3_GRID, fill_opacity=0.85)
        for xi in np.arange(-7.0, 7.5, 1.2)
        for yi in np.arange(-4.0, 4.5, 1.2)
    ]).set_z_index(-20)

    scene.add(bg, glows, dots)
    return bg, dots


def make_card(content, accent_color=B3_BLUE, pad_x=0.45, pad_y=0.32,
              min_w=0.0, min_h=0.0, top_accent=True):
    """Glassmorphic dark card with subtle border and optional colored top accent."""
    w = max(content.width + 2 * pad_x, min_w)
    h = max(content.height + 2 * pad_y, min_h)
    box = RoundedRectangle(
        corner_radius=0.18, width=w, height=h,
        fill_color=B3_CARD, fill_opacity=0.86,
        stroke_color=B3_CARD_EDGE, stroke_width=1.4,
    )
    content.move_to(box.get_center())
    elems = [box]
    if top_accent:
        stripe = Line(
            box.get_corner(UL) + RIGHT * 0.24,
            box.get_corner(UR) + LEFT * 0.24,
            stroke_width=2.8, color=accent_color, stroke_opacity=0.85,
        )
        elems.append(stripe)
    elems.append(content)
    return VGroup(*elems)


def add_curve_glow(curve_group: VGroup, color, glow_width=9.5, glow_opacity=0.22):
    """Return a soft glow duplicate behind a plotted curve VGroup."""
    glow = curve_group.copy()
    for sub in glow:
        sub.set_stroke(color=color, width=glow_width, opacity=glow_opacity)
    return VGroup(glow, curve_group)


def make_3b1b_title(text: str, font_size=32, max_width=None):
    """Title with a gradient accent underline and decorative end-dots."""
    is_tex = ("$" in text or "\\" in text)
    try:
        if is_tex:
            lbl = Tex(text, font_size=font_size, color=B3_WHITE)
        else:
            lbl = T(text, font_size=font_size, color=B3_WHITE, weight=BOLD)
    except Exception:
        lbl = T(_strip_tex(text), font_size=font_size, color=B3_WHITE, weight=BOLD)
    if max_width and lbl.width > max_width:
        lbl.scale_to_fit_width(max_width)
    w = min(max(lbl.width + 0.9, 4.0), config.frame_width - 1.5)
    ul = Line(LEFT * (w / 2), RIGHT * (w / 2), stroke_width=2.6).set_color([B3_BLUE, B3_TEAL, B3_PURPLE])
    ul.next_to(lbl, DOWN, buff=0.16)
    d_left = Dot(ul.get_start(), radius=0.032, color=B3_BLUE)
    d_right = Dot(ul.get_end(), radius=0.032, color=B3_PURPLE)
    return VGroup(lbl, VGroup(ul, d_left, d_right))


def make_3b1b_annotation(text: str, color=B3_GOLD, width=12.0):
    """Sleek glassmorphic caption strip: dark pill backdrop + accent bar + wrapped math text."""
    body = rich_text(text, color=B3_WHITE, font_size=23, width_chars=78)
    fit(body, width - 0.9, 1.25)
    bar = Line(UP * (body.height / 2 + 0.06), DOWN * (body.height / 2 + 0.06),
               stroke_width=4.5, color=color)
    inner = VGroup(bar, body).arrange(RIGHT, buff=0.28)
    bg = RoundedRectangle(
        corner_radius=0.16,
        width=max(inner.width + 0.65, 5.2),
        height=max(inner.height + 0.34, 0.72),
        fill_color=B3_CARD, fill_opacity=0.88,
        stroke_color=color, stroke_width=1.1, stroke_opacity=0.45,
    )
    inner.move_to(bg.get_center())
    return VGroup(bg, inner).move_to([0, CAPTION_Y, 0]).set_z_index(10)


def swap(old, new):
    """Clean cross-fade (instead of letter-morphing ReplacementTransform)."""
    return [FadeTransform(old, new)]


def place_panel(mob, y=-0.1):
    return fit(mob, PANEL_W, PANEL_H).move_to([PANEL_X, y, 0])


def detect_rule(description: str):
    for rule in RULE_COLORS:
        if rule.lower() in description.lower():
            return rule
    return None


def _is_human_readable_step(step: MathStep, idx: int, total: int) -> bool:
    if idx == 0 or idx == total - 1:
        return True
    desc_lower = step.description.lower()
    for rule in RULE_COLORS:
        if rule.lower() in desc_lower:
            return True
    if any(w in desc_lower for w in ["derivative", "applying", "result", "factor", "formula", "matrix", "integral"]):
        return True
    return False


def filter_derivative_steps(steps: List[MathStep]) -> List[MathStep]:
    n = len(steps)
    kept = [s for i, s in enumerate(steps) if _is_human_readable_step(s, i, n)]
    if steps and steps[0] not in kept:
        kept.insert(0, steps[0])
    if steps and steps[-1] not in kept:
        kept.append(steps[-1])
    return kept


def build_step_mobject(step: MathStep, color):
    """Equation mobject for one step (matrix / text / LaTeX)."""
    if step.type == "matrix":
        try:
            data = step.data or [[0]]
            fmt = [[_fmt_num(v) for v in row] for row in data]
            m = Matrix(fmt, h_buff=1.4, v_buff=0.9).scale(0.95)
            m.set_color(B3_WHITE)
            m.get_brackets().set_color(color)
            return m
        except Exception:
            _log_error("matrix step")
    if step.type == "text":
        return T(step.latex.replace("\\\\", "\n"), font_size=30, color=B3_WHITE, line_spacing=1.2)
    return safe_mathtex(step.latex, color=B3_WHITE, scale=1.25)


def rule_badge(rule: str, color):
    """Tinted pill badge with a glowing indicator dot."""
    dot = Dot(radius=0.045, color=color)
    label = T(rule.upper(), font_size=15, color=color, weight=BOLD)
    inner = VGroup(dot, label).arrange(RIGHT, buff=0.14)
    box = RoundedRectangle(
        corner_radius=0.16,
        width=inner.width + 0.44,
        height=inner.height + 0.24,
        stroke_color=color, stroke_width=1.4, stroke_opacity=0.8,
        fill_color=color, fill_opacity=0.14,
    )
    inner.move_to(box)
    return VGroup(box, inner)


# ══════════════════════════════════════════════════════════════════════════════
# CHROME: title card -> header, step counter pill, glowing progress bar, outro
# ══════════════════════════════════════════════════════════════════════════════

class Chrome:
    def __init__(self, scene: Scene, title_str: str, total_steps: int, subtitle: str = "STEP-BY-STEP VISUALIZATION"):
        self.scene = scene
        self.title_str = title_str
        self.subtitle = subtitle
        self.total = max(int(total_steps), 1)
        W = config.frame_width
        self._x0 = -W / 2
        self._W = W
        self._y = -config.frame_height / 2 + 0.08
        self.title = make_3b1b_title(title_str, 29, max_width=W - 4.8).to_edge(UP, buff=0.32).set_z_index(10)
        self._track = Line([-W / 2, self._y, 0], [W / 2, self._y, 0], stroke_width=4, color=B3_GRID).set_z_index(10)
        self._fill = Line([-W / 2, self._y, 0], [-W / 2 + 0.02, self._y, 0],
                          stroke_width=4.5, color=B3_BLUE).set_z_index(11)
        self._head = Dot([-W / 2 + 0.02, self._y, 0], radius=0.055, color=B3_TEAL).set_z_index(12)
        self._counter = None

    def play_intro(self):
        s = self.scene
        big = make_3b1b_title(self.title_str, 52, max_width=self._W - 2.0).move_to(ORIGIN).set_z_index(10)
        eyebrow = T(self.subtitle, font_size=16, color=B3_TEAL, weight=BOLD).next_to(big, UP, buff=0.35).set_z_index(10)
        s.play(FadeIn(eyebrow, shift=DOWN * 0.15), FadeIn(big[0], shift=UP * 0.25), Create(big[1]), run_time=1.15)
        s.wait(0.75)
        s.play(
            FadeOut(eyebrow, shift=UP * 0.2),
            ReplacementTransform(big, self.title),
            FadeIn(self._track), FadeIn(self._fill), FadeIn(self._head),
            run_time=1.0,
        )

    def _build_step_pill(self, idx: int):
        idx = max(0, min(idx, self.total - 1))
        txt = T(f"STEP {idx + 1} / {self.total}", font_size=15, color=B3_DIM, weight=BOLD)
        pill = RoundedRectangle(
            corner_radius=0.14, width=txt.width + 0.36, height=txt.height + 0.22,
            fill_color=B3_CARD, fill_opacity=0.85, stroke_color=B3_CARD_EDGE, stroke_width=1.2,
        )
        txt.move_to(pill)
        end_x = max(self._x0 + self._W * (idx + 1) / self.total, self._x0 + 0.05)
        return VGroup(pill, txt).to_corner(UR, buff=0.38).set_z_index(10), end_x

    def set_step(self, idx: int):
        """Immediately sets the progress bar and step pill to idx without animation."""
        label, end_x = self._build_step_pill(idx)
        self._fill.put_start_and_end_on([self._x0, self._y, 0], [end_x, self._y, 0])
        self._head.move_to([end_x, self._y, 0])
        if self._counter is not None:
            self.scene.remove(self._counter)
        self._counter = label
        self.scene.add(self._counter)

    def step(self, idx: int):
        """Animations that move the 'Step i of n' pill and glowing progress bar."""
        label, end_x = self._build_step_pill(idx)
        anims = [
            self._fill.animate.put_start_and_end_on([self._x0, self._y, 0], [end_x, self._y, 0]),
            self._head.animate.move_to([end_x, self._y, 0]),
        ]
        if self._counter is None:
            anims.append(FadeIn(label))
        else:
            anims.append(FadeTransform(self._counter, label))
        self._counter = label
        return anims

    def outro(self, focus=None, label="Result", color=B3_GREEN, hold=2.0, exclude=()):
        s = self.scene
        if focus is not None:
            glow_box = SurroundingRectangle(focus, color=color, buff=0.25, corner_radius=0.16,
                                            stroke_width=8, stroke_opacity=0.22).set_z_index(9)
            box = SurroundingRectangle(focus, color=color, buff=0.22, corner_radius=0.14,
                                       stroke_width=2.6).set_z_index(10)
            tag = rule_badge(label, color).next_to(box, UP, buff=0.14).align_to(box, LEFT).set_z_index(11)
            s.play(FadeIn(glow_box), Create(box), FadeIn(tag, shift=DOWN * 0.1), run_time=0.95)
        s.wait(hold)
        for m in s.mobjects:
            m.clear_updaters()
        targets = [m for m in s.mobjects if m not in exclude]
        if targets:
            s.play(FadeOut(Group(*targets)), run_time=0.9)


def _message_card(scene: Scene, headline: str, detail: str = ""):
    make_3b1b_background(scene)
    head = T(headline, font_size=36, color=B3_WHITE, weight=BOLD)
    grp = VGroup(head)
    if detail:
        grp.add(rich_text(detail, color=B3_DIM, font_size=24, width_chars=70))
    grp.arrange(DOWN, buff=0.4)
    card = make_card(grp, accent_color=B3_BLUE, pad_x=0.7, pad_y=0.5).move_to(ORIGIN)
    scene.play(FadeIn(card, shift=UP * 0.2), run_time=0.8)
    scene.wait(2.5)


# ══════════════════════════════════════════════════════════════════════════════
# NODE -> CALLABLE, PLOTTING
# ══════════════════════════════════════════════════════════════════════════════

def node_to_function(node):
    if isinstance(node, Const):
        v = node.value
        return lambda x, _v=v: float(_v)
    if isinstance(node, Var):
        return lambda x: float(x)
    if isinstance(node, Add):
        l = node_to_function(node.left)
        r = node_to_function(node.right)
        return lambda x, _l=l, _r=r: _l(x) + _r(x)
    if isinstance(node, Mul):
        l = node_to_function(node.left)
        r = node_to_function(node.right)
        return lambda x, _l=l, _r=r: _l(x) * _r(x)
    if isinstance(node, Pow):
        b = node_to_function(node.base)
        exp = node.exp
        return lambda x, _b=b, _e=exp: float(_b(x)) ** _e
    if isinstance(node, Sin):
        i = node_to_function(node.inner)
        return lambda x, _i=i: np.sin(_i(x))
    if isinstance(node, Cos):
        i = node_to_function(node.inner)
        return lambda x, _i=i: np.cos(_i(x))
    if isinstance(node, Exp):
        i = node_to_function(node.inner)
        return lambda x, _i=i: np.exp(_i(x))
    if isinstance(node, Ln):
        i = node_to_function(node.inner)
        return lambda x, _i=i: np.log(max(float(_i(x)), 1e-9))
    return lambda x: 0.0


def _safe_eval(func, x, default=0.0):
    try:
        y = float(func(x))
        return y if np.isfinite(y) else default
    except Exception:
        return default


def _auto_y_range(func, x_lo=-3.5, x_hi=3.5, samples=160):
    xs = np.linspace(x_lo, x_hi, samples)
    ys = []
    for x in xs:
        try:
            y = float(func(x))
            if np.isfinite(y):
                ys.append(y)
        except Exception:
            pass
    if not ys:
        return -5.0, 9.0
    y_arr = np.array(ys)
    lo = float(np.percentile(y_arr, 5))
    hi = float(np.percentile(y_arr, 95))
    margin = max((hi - lo) * 0.25, 1.2)
    return lo - margin, hi + margin


def safe_plot(axes, func, x_range=(-3.0, 3.0), color=B3_BLUE, stroke_width=3.5, y_clip=None, samples=200):
    """
    Plot func and cut the curve where it leaves the visible y-range
    (no flat 'clamped' lines along the top/bottom of the axes).
    """
    if y_clip is None:
        y_clip = _auto_y_range(func, x_range[0], x_range[1])
    lo, hi = y_clip
    runs, cur = [], []
    for x in np.linspace(x_range[0], x_range[1], samples):
        y = _safe_eval(func, x, default=float("nan"))
        if np.isfinite(y) and lo <= y <= hi:
            cur.append(axes.c2p(x, y))
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)
    group = VGroup()
    for pts in runs:
        seg = VMobject(stroke_color=color, stroke_width=stroke_width, fill_opacity=0)
        seg.set_points_smoothly(pts)
        group.add(seg)
    if not len(group):
        group.add(VMobject())
    group.underlying_function = func
    return group


def build_axes(x_min, x_max, y_lo, y_hi, x_length=6.4, y_length=4.3):
    """Axes with clean numbering and axis labels; the y-range always contains 0."""
    y_lo, y_hi = min(y_lo, 0.0), max(y_hi, 0.0)
    step = _nice_step(y_hi - y_lo)
    y_min = math.floor(y_lo / step) * step
    y_max = math.ceil(y_hi / step) * step
    places = 0 if step >= 1 else 1
    axes = Axes(
        x_range=[x_min, x_max, 1], y_range=[y_min, y_max, step],
        x_length=x_length, y_length=y_length,
        axis_config={"color": B3_DIM, "stroke_width": 2.0, "include_tip": True,
                     "tip_length": 0.16, "include_numbers": True, "font_size": 17},
        x_axis_config={"numbers_to_exclude": [0], "decimal_number_config": {"num_decimal_places": 0}},
        y_axis_config={"numbers_to_exclude": [0], "decimal_number_config": {"num_decimal_places": places}},
    )
    return axes, y_min, y_max


# ══════════════════════════════════════════════════════════════════════════════
# MAIN SCENE
# ══════════════════════════════════════════════════════════════════════════════

class UniversalMathAnimation(Scene):
    _played = False

    def play(self, *args, **kwargs):
        self._played = True
        return super().play(*args, **kwargs)

    def construct(self):
        try:
            self._dispatch()
        except Exception:
            _log_error("scene")
        if not self._played:
            _message_card(self, "We couldn't visualize this one",
                          "Check the expression and try again.")

    def _dispatch(self):
        input_str    = os.environ.get("MATH_EXPR", "x^2 + 3*x")
        problem_type = os.environ.get("MATH_OP", "derivative")
        method_id    = os.environ.get("MATH_METHOD_ID", "").strip()
        method_name  = os.environ.get("MATH_METHOD_NAME", "").strip()

        if method_id:
            try:
                import algebra
                steps = None
                title_str = method_name or f"Solving: {input_str}"

                if method_id == "quad-formula":
                    *_, steps = algebra.quadratic_equation_solver(input_str)
                    title_str = method_name or f"Quadratic Formula: {input_str}"
                elif method_id == "quad-factor":
                    *_, steps = algebra.factoring_quadratic(input_str)
                    title_str = method_name or f"Factoring Method: {input_str}"
                elif method_id == "quad-complete-square":
                    *_, steps = algebra.completing_the_square(input_str)
                    title_str = method_name or f"Completing the Square: {input_str}"
                elif method_id in ["quad-rational-roots", "cubic-rational-root"]:
                    *_, steps = algebra.rational_root_theorem_solver(input_str)
                    title_str = method_name or f"Rational Root Theorem: {input_str}"
                elif method_id == "cubic-cardano":
                    c_res = algebra.cubic_equation_solver(input_str)
                    steps = c_res[-1]
                    title_str = method_name or f"Cardano's Method: {input_str}"
                elif method_id == "integral-symbolic":
                    import integral
                    from main import parse_expr
                    clean_expr = input_str
                    if clean_expr.lower().startswith('integrate(') and clean_expr.endswith(')'):
                        clean_expr = clean_expr[10:-1]
                    node = parse_expr(clean_expr)
                    _, steps = integral.integrate_node(node)
                    title_str = method_name or "Symbolic Integration"
                elif method_id in ["integral-simpson", "integral-trapezoid", "integral-midpoint"]:
                    import integral
                    from main import parse_expr
                    clean_expr = input_str
                    if clean_expr.lower().startswith('integrate(') and clean_expr.endswith(')'):
                        clean_expr = clean_expr[10:-1]
                    node = parse_expr(clean_expr)
                    rule_type = "simpson" if "simpson" in method_id else ("trapezoid" if "trapezoid" in method_id else "midpoint")
                    _, steps = integral.integrate_numerical(node, 0, 1, 6, rule_type)
                    title_str = method_name or f"{rule_type.capitalize()} Rule Quadrature"
                elif method_id == "derive-rules":
                    import derivative
                    from main import parse_expr
                    clean_expr = input_str
                    if clean_expr.lower().startswith('derive(') and clean_expr.endswith(')'):
                        clean_expr = clean_expr[7:-1]
                    node = parse_expr(clean_expr)
                    _, steps = derivative.derive(node)
                    title_str = method_name or "Differentiation Rules"
                elif method_id in ["linear-rref", "matrix-rref"]:
                    import linear_algebra_solver as solvers
                    matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
                    if matrices:
                        matrix = ast.literal_eval(matrices[0])
                        if len(matrix) > 0 and len(matrix[0]) == len(matrix) + 1:
                            A = [row[:-1] for row in matrix]
                            b = [row[-1] for row in matrix]
                            _, steps = solvers.solve_linear_system(A, b)
                        else:
                            _, steps = solvers.reduced_row_echelon(matrix)
                    title_str = method_name or "Gaussian Elimination (RREF)"
                elif method_id == "linear-cramer":
                    import linear_algebra_solver as solvers
                    matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
                    if matrices:
                        matrix = ast.literal_eval(matrices[0])
                        A = [row[:-1] for row in matrix]
                        b = [row[-1] for row in matrix]
                        _, steps = solvers.cremer(A, b)
                    title_str = method_name or "Cramer's Rule"
                elif method_id == "linear-inverse":
                    import linear_algebra_solver as solvers
                    matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
                    if matrices:
                        matrix = ast.literal_eval(matrices[0])
                        A = [row[:-1] for row in matrix] if len(matrix[0]) == len(matrix) + 1 else matrix
                        _, steps = solvers.inverse(A)
                    title_str = method_name or "Matrix Inverse"
                else:
                    from main import solve_algebra
                    _, steps = solve_algebra(input_str)
                    title_str = method_name or f"Solving: {input_str}"

                if steps:
                    self.render_math_steps(steps, title_str)
                    return
            except Exception:
                _log_error(f"method '{method_id}'")

        if problem_type == "matrix":
            self.render_linear_algebra_3b1b(input_str)
        elif problem_type == "derivative":
            self.render_derivative_3b1b(input_str)
        elif problem_type == "integral":
            self.render_integral_3b1b(input_str)
        elif problem_type == "trigonometry":
            import trigonometry
            title_str, steps = trigonometry.solve_trigonometry(input_str)
            self.render_math_steps(steps, title_str)
        elif problem_type == "statistics":
            import stats_engine
            title_str, steps = stats_engine.solve_statistics(input_str)
            self.render_math_steps(steps, title_str)
        elif problem_type == "geometry":
            import geometry
            title_str, steps = geometry.solve_geometry(input_str)
            self.render_geometry(steps, title_str)
        else:
            from main import solve_algebra
            _, steps = solve_algebra(input_str)
            self.render_math_steps(steps, f"Solving: {input_str}")

    # ══════════════════════════════════════════════════════════════════════════
    # DERIVATIVE
    # ══════════════════════════════════════════════════════════════════════════

    def render_derivative_3b1b(self, input_str: str):
        """
        Glowing curve f(x), live tangent line with slope triangle & projection line,
        HUD card tracking x and slope, framed symbolic steps, and traced f'(x).
        """
        import derivative
        from main import parse_expr
        try:
            node = parse_expr(input_str)
            orig_node = node
            soln_node, steps = derivative.derive(node)
            steps = filter_derivative_steps(steps)
        except Exception:
            _log_error("derivative parse")
            return

        make_3b1b_background(self)
        chrome = Chrome(self, "The Derivative: Rate of Change", len(steps) + 1, subtitle="CALCULUS • DIFFERENTIATION")
        chrome.play_intro()

        func = node_to_function(orig_node)
        dfunc = node_to_function(soln_node)

        lo_f, hi_f = _auto_y_range(func, -3.0, 3.0)
        lo_d, hi_d = _auto_y_range(dfunc, -3.0, 3.0)
        y_lo, y_hi = lo_f, hi_f
        if (max(hi_f, hi_d) - min(lo_f, lo_d)) <= 3 * (hi_f - lo_f):
            y_lo, y_hi = min(lo_f, lo_d), max(hi_f, hi_d)

        X_MIN, X_MAX = -3.2, 3.2
        axes, y_min, y_max = build_axes(X_MIN, X_MAX, y_lo, y_hi)
        axes.move_to(AXES_CENTER)
        clip = (y_min, y_max)

        curve_f_raw = safe_plot(axes, func, (-3.0, 3.0), B3_BLUE, 3.6, y_clip=clip)
        curve_f = add_curve_glow(curve_f_raw, B3_BLUE)
        f_label = fit(MathTex(rf"f(x) = {ml_to_latex(orig_node)}", font_size=28, color=B3_BLUE), 3.1, 0.55)
        f_label.move_to([0, 2.65, 0]).align_to(axes, LEFT)

        self.play(Create(axes), run_time=0.8)
        self.play(Create(curve_f), FadeIn(f_label, shift=DOWN * 0.1), run_time=1.3)

        # ── live tangent geometry ────────────────────────────────────────────
        x_t = ValueTracker(1.0)

        def slope(x):
            return (_safe_eval(func, x + 1e-3) - _safe_eval(func, x - 1e-3)) / 2e-3

        _geom_cache = {"x": None, "val": None}

        def geom():
            x = x_t.get_value()
            if _geom_cache["x"] == x and _geom_cache["val"] is not None:
                return _geom_cache["val"]
            y = _safe_eval(func, x)
            m = slope(x)
            h = 1.2
            if abs(m) > 1e-6:
                h = min(h, abs(min(y_max - y, y - y_min) / m))
            h = min(h, X_MAX - x, x - X_MIN)
            visible = (y_min <= y <= y_max) and h > 0.12
            dx = max(min(0.6, X_MAX - x - 0.1), 0.15)
            res = (x, y, m, max(h, 0.12), dx, visible)
            _geom_cache["x"] = x
            _geom_cache["val"] = res
            return res

        def vis(mob, v):
            return mob if v else mob.set_opacity(0)

        def make_tangent():
            x, y, m, h, dx, v = geom()
            return vis(Line(axes.c2p(x - h, y - m * h), axes.c2p(x + h, y + m * h),
                            color=B3_YELLOW, stroke_width=3.5), v)

        def make_dot():
            x, y, m, h, dx, v = geom()
            halo = Dot(axes.c2p(x, y), radius=0.14, color=B3_YELLOW, fill_opacity=0.25)
            core = Dot(axes.c2p(x, y), radius=0.065, color=B3_YELLOW)
            return vis(VGroup(halo, core), v)

        def make_drop_line():
            x, y, m, h, dx, v = geom()
            return vis(DashedLine(axes.c2p(x, 0), axes.c2p(x, y), color=B3_DIM, stroke_width=1.6, dash_length=0.08), v)

        def make_dx_line():
            x, y, m, h, dx, v = geom()
            ok = v and y_min <= y + m * dx <= y_max
            return vis(Line(axes.c2p(x, y), axes.c2p(x + dx, y), color=B3_TEAL, stroke_width=3), ok)

        def make_df_line():
            x, y, m, h, dx, v = geom()
            ok = v and y_min <= y + m * dx <= y_max
            return vis(Line(axes.c2p(x + dx, y), axes.c2p(x + dx, y + m * dx), color=B3_RED, stroke_width=3), ok)

        tangent = always_redraw(make_tangent)
        pt_dot = always_redraw(make_dot)
        drop_line = always_redraw(make_drop_line)
        dx_line = always_redraw(make_dx_line)
        df_line = always_redraw(make_df_line)

        dx_lbl = MathTex(r"dx", font_size=23, color=B3_TEAL)
        df_lbl = MathTex(r"df", font_size=23, color=B3_RED)

        def upd_dx(lbl):
            x, y, m, h, dx, v = geom()
            lbl.move_to(axes.c2p(x + dx / 2, y) + DOWN * 0.24)
            lbl.set_opacity(1 if (v and y_min <= y + m * dx <= y_max) else 0)

        def upd_df(lbl):
            x, y, m, h, dx, v = geom()
            lbl.move_to(axes.c2p(x + dx, y + m * dx / 2) + RIGHT * 0.3)
            lbl.set_opacity(1 if (v and y_min <= y + m * dx <= y_max) else 0)

        dx_lbl.add_updater(upd_dx)
        df_lbl.add_updater(upd_df)

        # Live HUD card: x and slope side by side
        x_lbl = MathTex(r"x =", font_size=28, color=B3_DIM)
        x_num = DecimalNumber(1.0, num_decimal_places=2, font_size=30, color=B3_WHITE)
        x_num.add_updater(lambda d: d.set_value(x_t.get_value()).next_to(x_lbl, RIGHT, buff=0.14))
        x_row = VGroup(x_lbl, x_num).arrange(RIGHT, buff=0.14)

        slope_lbl = MathTex(r"\text{slope} =", font_size=30, color=B3_YELLOW)
        slope_num = DecimalNumber(slope(1.0), num_decimal_places=2, font_size=34, color=B3_YELLOW)
        slope_num.add_updater(lambda d: d.set_value(slope(x_t.get_value())).next_to(slope_lbl, RIGHT, buff=0.14))
        slope_row = VGroup(slope_lbl, slope_num).arrange(RIGHT, buff=0.14)

        hud_content = VGroup(x_row, slope_row).arrange(RIGHT, buff=0.55)
        hud_card = make_card(hud_content, accent_color=B3_YELLOW, pad_x=0.38, pad_y=0.22, min_w=PANEL_W)
        hud_card.move_to([PANEL_X, 2.05, 0])

        cap = make_3b1b_annotation(
            r"At each point, the derivative is the slope of the tangent line: $\dfrac{df}{dx}$", color=B3_YELLOW)
        self.play(
            *chrome.step(0), FadeIn(cap, shift=UP * 0.1), Create(drop_line), Create(tangent),
            FadeIn(pt_dot), Create(dx_line), Create(df_line), FadeIn(dx_lbl), FadeIn(df_lbl),
            FadeIn(hud_card, shift=LEFT * 0.15), run_time=1.3,
        )
        self.wait(1.0)

        for target, rt in ((-1.5, 1.6), (2.2, 2.6), (1.0, 1.2)):
            self.play(x_t.animate.set_value(target), run_time=rt, rate_func=smooth)
        self.wait(0.4)

        # ── symbolic steps in a framed card in the right panel ───────────────
        panel_cur, cap_cur = None, cap
        for i, step in enumerate(steps):
            rule = detect_rule(step.description)
            color = RULE_COLORS.get(rule, B3_GOLD) if rule else B3_GOLD
            eq = build_step_mobject(step, color)
            fit(eq, PANEL_W - 0.8, 1.45)
            inner_parts = [rule_badge(rule, color), eq] if rule else [eq]
            inner = VGroup(*inner_parts).arrange(DOWN, buff=0.28)
            card = make_card(inner, accent_color=color, pad_x=0.4, pad_y=0.3, min_w=PANEL_W, min_h=1.75)
            card.move_to([PANEL_X, -0.25, 0])

            new_cap = make_3b1b_annotation(step.description, color=color)
            anims = chrome.step(i + 1) + swap(cap_cur, new_cap)
            anims += swap(panel_cur, card) if panel_cur is not None else [FadeIn(card, shift=UP * 0.15)]
            self.play(*anims, run_time=0.9)
            if rule:
                self.play(Indicate(eq, color=color, scale_factor=1.04), run_time=0.6)
            self.wait(reading_time(step.description))
            panel_cur, cap_cur = card, new_cap

        # ── reveal f'(x) and let a glowing dot ride on it ────────────────────
        curve_fp_raw = safe_plot(axes, dfunc, (-3.0, 3.0), B3_YELLOW, 3.6, y_clip=clip)
        curve_fp = add_curve_glow(curve_fp_raw, B3_YELLOW)
        fp_label = fit(MathTex(rf"f'(x) = {ml_to_latex(soln_node)}", font_size=28, color=B3_YELLOW), 3.1, 0.55)
        fp_label.move_to([0, 2.65, 0]).align_to(axes, RIGHT)
        final_cap = make_3b1b_annotation(
            r"Plotting the slope at every $x$ traces out a new function: $f'(x)$.", color=B3_GREEN)

        def make_rider():
            x = x_t.get_value()
            y = _safe_eval(dfunc, x)
            halo = Dot(axes.c2p(x, y), radius=0.14, color=B3_YELLOW, fill_opacity=0.28)
            core = Dot(axes.c2p(x, y), radius=0.07, color=B3_YELLOW)
            g = VGroup(halo, core)
            return g if y_min <= y <= y_max else g.set_opacity(0)

        rider = always_redraw(make_rider)
        self.play(Create(curve_fp), FadeIn(fp_label, shift=DOWN * 0.1), *swap(cap_cur, final_cap), run_time=1.6)
        self.add(rider)
        for target, rt in ((-1.8, 2.0), (2.2, 3.0)):
            self.play(x_t.animate.set_value(target), run_time=rt, rate_func=smooth)
        chrome.outro(focus=panel_cur, label="f′(x)")

    # ══════════════════════════════════════════════════════════════════════════
    # INTEGRAL
    # ══════════════════════════════════════════════════════════════════════════

    def render_integral_3b1b(self, input_str: str):
        """Riemann rectangles -> thinner rectangles -> exact area, then framed symbolic steps."""
        import integral
        from main import parse_expr
        try:
            clean_expr = input_str
            if clean_expr.lower().startswith('integrate(') and clean_expr.endswith(')'):
                clean_expr = clean_expr[10:-1]
            node = parse_expr(clean_expr)
            soln_node, steps = integral.integrate_node(node)
            steps = filter_derivative_steps(steps) if steps else []
        except Exception:
            _log_error("integral parse")
            return

        make_3b1b_background(self)
        chrome = Chrome(self, "Integration: Accumulating Area", 3 + len(steps), subtitle="CALCULUS • INTEGRATION")
        chrome.play_intro()

        func = node_to_function(node)
        F = node_to_function(soln_node)
        y_lo, y_hi = _auto_y_range(func, -1.0, 3.2)
        axes, y_min, y_max = build_axes(-1.0, 3.2, y_lo, y_hi, x_length=6.2)
        axes.move_to(AXES_CENTER)
        clip = (y_min, y_max)

        curve_raw = safe_plot(axes, func, (-0.9, 3.2), B3_BLUE, 3.6, y_clip=clip)
        curve = add_curve_glow(curve_raw, B3_BLUE)
        f_label = fit(MathTex(rf"f(x) = {ml_to_latex(node)}", font_size=28, color=B3_BLUE), 5.4, 0.55)
        f_label.move_to([0, 2.65, 0]).align_to(axes, LEFT)
        self.play(Create(axes), run_time=0.8)
        self.play(Create(curve), FadeIn(f_label, shift=DOWN * 0.1), run_time=1.3)

        a, b = 0.0, 2.0

        def clamp_y(y):
            return min(max(y, y_min), y_max)

        # Boundary markers at x = a and x = b
        bound_a = DashedLine(axes.c2p(a, 0), axes.c2p(a, clamp_y(_safe_eval(func, a))), color=B3_TEAL, stroke_width=2)
        bound_b = DashedLine(axes.c2p(b, 0), axes.c2p(b, clamp_y(_safe_eval(func, b))), color=B3_TEAL, stroke_width=2)
        dot_a = Dot(axes.c2p(a, clamp_y(_safe_eval(func, a))), radius=0.06, color=B3_TEAL)
        dot_b = Dot(axes.c2p(b, clamp_y(_safe_eval(func, b))), radius=0.06, color=B3_TEAL)

        def rectangles(dx, color, opacity):
            n = max(int(round((b - a) / dx)), 1)
            w = (b - a) / n
            rects, total = VGroup(), 0.0
            for k in range(n):
                xk = a + k * w
                h = _safe_eval(func, xk)
                total += h * w
                rect = Polygon(axes.c2p(xk, 0), axes.c2p(xk + w, 0),
                               axes.c2p(xk + w, clamp_y(h)), axes.c2p(xk, clamp_y(h)),
                               fill_color=color, fill_opacity=opacity,
                               stroke_color=B3_WHITE, stroke_width=1.0)
                rects.add(rect)
            return rects, total

        def area_shape():
            xs = np.linspace(a, b, 90)
            pts = [axes.c2p(a, 0)] + [axes.c2p(x, clamp_y(_safe_eval(func, x))) for x in xs] + [axes.c2p(b, 0)]
            return Polygon(*pts, fill_color=B3_BLUE, fill_opacity=0.45, stroke_color=B3_BLUE, stroke_width=1.5)

        def sum_card(badge_txt, eq_tex, color):
            badge = rule_badge(badge_txt, color)
            eq = fit(MathTex(eq_tex, font_size=36, color=B3_WHITE), PANEL_W - 0.8, 1.1)
            inner = VGroup(badge, eq).arrange(DOWN, buff=0.28)
            return make_card(inner, accent_color=color, pad_x=0.4, pad_y=0.3, min_w=PANEL_W).move_to([PANEL_X, 0.35, 0])

        brace = BraceBetweenPoints(axes.c2p(a, 0), axes.c2p(b, 0), DOWN, buff=0.35, color=B3_TEAL)
        brace_lbl = MathTex(r"[0,\,2]", font_size=24, color=B3_TEAL).next_to(brace, DOWN, buff=0.08)

        # phase 1
        rects1, s1 = rectangles(0.5, B3_TEAL, 0.55)
        card1 = sum_card("Δx = 0.50 (4 rects)", rf"\sum f(x_i)\,\Delta x \approx {s1:.3f}", B3_TEAL)
        cap1 = make_3b1b_annotation(r"Approximate the area with rectangles: $\sum f(x_i)\,\Delta x$", color=B3_TEAL)
        self.play(
            *chrome.step(0), Create(rects1), Create(bound_a), Create(bound_b), FadeIn(dot_a), FadeIn(dot_b),
            FadeIn(brace), FadeIn(brace_lbl), FadeIn(cap1, shift=UP * 0.1), FadeIn(card1, shift=LEFT * 0.15),
            run_time=1.4,
        )
        self.wait(2.0)

        # phase 2
        rects2, s2 = rectangles(0.1, B3_GREEN, 0.6)
        card2 = sum_card("Δx = 0.10 (20 rects)", rf"\sum f(x_i)\,\Delta x \approx {s2:.3f}", B3_GREEN)
        cap2 = make_3b1b_annotation(r"Thinner rectangles: as $\Delta x \to 0$ the sum approaches the exact area.",
                                    color=B3_GREEN)
        self.play(*chrome.step(1), *swap(rects1, rects2), *swap(card1, card2), *swap(cap1, cap2), run_time=1.2)
        self.wait(2.0)

        # phase 3
        area = area_shape()
        try:
            exact = F(b) - F(a)
            res_tex = rf"\int_{{0}}^{{2}} f(x)\,dx = {exact:.3f}"
        except Exception:
            res_tex = r"\int_{0}^{2} f(x)\,dx"
        card3 = sum_card("Exact Limit (Δx → 0)", res_tex, B3_YELLOW)
        cap3 = make_3b1b_annotation(r"In the limit, the sum is the definite integral $\int_a^b f(x)\,dx$.",
                                    color=B3_YELLOW)
        self.play(*chrome.step(2), *swap(rects2, area), *swap(card2, card3), *swap(cap2, cap3), run_time=1.2)
        self.wait(2.0)

        # symbolic steps
        panel_cur, cap_cur = card3, cap3
        for i, step in enumerate(steps):
            rule = detect_rule(step.description)
            color = RULE_COLORS.get(rule, B3_GREEN) if rule else B3_GREEN
            eq = fit(build_step_mobject(step, color), PANEL_W - 0.8, 1.4)
            inner_parts = [rule_badge(rule, color), eq] if rule else [eq]
            card = make_card(VGroup(*inner_parts).arrange(DOWN, buff=0.25),
                             accent_color=color, pad_x=0.4, pad_y=0.3, min_w=PANEL_W).move_to([PANEL_X, 0.2, 0])
            new_cap = make_3b1b_annotation(step.description, color=color)
            self.play(*chrome.step(3 + i), *swap(panel_cur, card), *swap(cap_cur, new_cap), run_time=0.9)
            self.wait(reading_time(step.description))
            panel_cur, cap_cur = card, new_cap

        chrome.outro(focus=panel_cur, label="Result")

    # ══════════════════════════════════════════════════════════════════════════
    # LINEAR ALGEBRA
    # ══════════════════════════════════════════════════════════════════════════

    def render_linear_algebra_3b1b(self, input_str: str):
        """
        Basis vectors and a unit square ride a grid that is warped by A, with a dashed
        ghost of the original unit square and framed matrix/determinant cards.
        """
        make_3b1b_background(self)

        matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
        a, b, c, d = 1.5, 0.5, 0.5, 1.2
        if matrices:
            try:
                raw = ast.literal_eval(matrices[0])
                if len(raw) >= 2 and len(raw[0]) >= 2:
                    a, b, c, d = float(raw[0][0]), float(raw[0][1]), float(raw[1][0]), float(raw[1][1])
            except Exception:
                pass
        det_val = a * d - b * c
        M = [[a, b], [c, d]]

        chrome = Chrome(self, "Linear Transformations: How Space Warps", 4, subtitle="LINEAR ALGEBRA • GEOMETRY")
        chrome.play_intro()

        # viewport + masks (so warped grid lines are cropped cleanly)
        VW, VH = 7.0, 4.9
        VC = np.array([-3.15, 0.1, 0.0])
        left, right = VC[0] - VW / 2, VC[0] + VW / 2
        top, bottom = VC[1] + VH / 2, VC[1] - VH / 2
        W, H = config.frame_width, config.frame_height
        masks = VGroup(
            Rectangle(width=W + 2, height=3, fill_color=B3_BG, fill_opacity=1, stroke_width=0).move_to([0, top + 1.5, 0]),
            Rectangle(width=W + 2, height=3, fill_color=B3_BG, fill_opacity=1, stroke_width=0).move_to([0, bottom - 1.5, 0]),
            Rectangle(width=3, height=H + 2, fill_color=B3_BG, fill_opacity=1, stroke_width=0).move_to([left - 1.5, 0, 0]),
            Rectangle(width=8, height=H + 2, fill_color=B3_BG, fill_opacity=1, stroke_width=0).move_to([right + 4, 0, 0]),
        ).set_z_index(1)
        border = RoundedRectangle(
            corner_radius=0.12, width=VW, height=VH,
            stroke_color=B3_CARD_EDGE, stroke_width=2.0, fill_opacity=0,
        ).move_to(VC).set_z_index(2)
        self.add(masks, border)

        pts = [(1, 0), (0, 1), (1, 1), (a, c), (b, d), (a + b, c + d)]
        X = max(abs(p[0]) for p in pts)
        Y = max(abs(p[1]) for p in pts)
        u = min(VW / 2 / (X + 0.7), VH / 2 / (Y + 0.7), 0.95)
        N = 14

        def make_plane(line_color, opacity, width):
            return NumberPlane(
                x_range=[-N, N, 1], y_range=[-N, N, 1], x_length=2 * N * u, y_length=2 * N * u,
                faded_line_ratio=0,
                background_line_style={"stroke_color": line_color, "stroke_width": width, "stroke_opacity": opacity},
                axis_config={"color": B3_DIM, "stroke_width": 2.2, "stroke_opacity": min(1.0, opacity + 0.35)},
            ).move_to(VC)

        ghost = make_plane(B3_DIM, 0.16, 1.0)
        plane = make_plane(B3_BLUE, 0.6, 1.6)
        O = plane.c2p(0, 0)

        def arrow(end, color):
            end_pt = plane.c2p(*end)
            if np.linalg.norm(end_pt - O) < 1e-3:
                return Dot(O, color=color, radius=0.06)
            return Arrow(O, end_pt, buff=0, color=color, stroke_width=5)

        i_vec, j_vec = arrow((1, 0), B3_GREEN), arrow((0, 1), B3_RED)
        i_lbl = MathTex(r"\hat{\imath}", font_size=30, color=B3_GREEN).next_to(plane.c2p(1, 0), DR, buff=0.08)
        j_lbl = MathTex(r"\hat{\jmath}", font_size=30, color=B3_RED).next_to(plane.c2p(0, 1), UL, buff=0.08)

        unit_sq = Polygon(plane.c2p(0, 0), plane.c2p(1, 0), plane.c2p(1, 1), plane.c2p(0, 1),
                          fill_color=B3_YELLOW, fill_opacity=0.35, stroke_color=B3_YELLOW, stroke_width=2.2)
        ghost_sq = DashedVMobject(
            Polygon(plane.c2p(0, 0), plane.c2p(1, 0), plane.c2p(1, 1), plane.c2p(0, 1),
                    stroke_color=B3_DIM, stroke_width=1.5, fill_opacity=0),
            num_dashes=20,
        )

        mat = Matrix([[_fmt_num(a), _fmt_num(b)], [_fmt_num(c), _fmt_num(d)]], h_buff=1.2, v_buff=0.9)
        mat.get_columns()[0].set_color(B3_GREEN)
        mat.get_columns()[1].set_color(B3_RED)
        mat_lbl = MathTex("A =", font_size=44, color=B3_WHITE)
        mat_inner = VGroup(mat_lbl, mat).arrange(RIGHT, buff=0.3).scale(0.9)
        mat_card = make_card(mat_inner, accent_color=B3_BLUE, pad_x=0.45, pad_y=0.3, min_w=PANEL_W)
        mat_card.move_to([PANEL_X, 1.35, 0]).set_z_index(10)

        # step 1: the basis
        cap1 = make_3b1b_annotation(
            r"The plane is built from two basis vectors: $\hat{\imath}$ (green) and $\hat{\jmath}$ (red). "
            r"The unit square has area 1.", color=B3_BLUE)
        self.play(*chrome.step(0), FadeIn(ghost), FadeIn(plane), run_time=1.0)
        self.play(
            Create(ghost_sq), Create(unit_sq),
            GrowArrow(i_vec) if isinstance(i_vec, Arrow) else FadeIn(i_vec),
            GrowArrow(j_vec) if isinstance(j_vec, Arrow) else FadeIn(j_vec),
            FadeIn(i_lbl), FadeIn(j_lbl), FadeIn(cap1, shift=UP * 0.1), run_time=1.2,
        )
        self.wait(3.0)

        # step 2: the matrix
        cap2 = make_3b1b_annotation(r"Each column of $A$ records where a basis vector will land.", color=B3_GREEN)
        self.play(*chrome.step(1), FadeIn(mat_card, shift=LEFT * 0.2), *swap(cap1, cap2), run_time=1.0)
        self.play(Indicate(mat.get_columns()[0], color=B3_GREEN), Indicate(mat.get_columns()[1], color=B3_RED),
                  run_time=1.0)
        self.wait(1.2)

        # step 3: warp space
        new_i, new_j = arrow((a, c), B3_GREEN), arrow((b, d), B3_RED)
        cap3 = make_3b1b_annotation(
            "The whole grid follows: lines stay parallel and evenly spaced, and the origin stays fixed.",
            color=B3_YELLOW)
        self.play(
            *chrome.step(2),
            plane.animate.apply_matrix(M, about_point=O),
            unit_sq.animate.apply_matrix(M, about_point=O),
            Transform(i_vec, new_i), Transform(j_vec, new_j),
            i_lbl.animate.next_to(plane.c2p(a, c), DR, buff=0.08),
            j_lbl.animate.next_to(plane.c2p(b, d), UL, buff=0.08),
            *swap(cap2, cap3),
            run_time=2.4, rate_func=smooth,
        )
        self.wait(1.5)

        # step 4: determinant card
        det_eq = MathTex(
            rf"\det(A) = ({_fmt_num(a)})({_fmt_num(d)}) - ({_fmt_num(b)})({_fmt_num(c)}) = {det_val:.2f}",
            font_size=32, color=B3_YELLOW)
        fit(det_eq, PANEL_W - 0.8, 0.85)
        area_badge = rule_badge(f"Area Scale × {abs(det_val):.2f}", B3_YELLOW)
        det_card = make_card(VGroup(area_badge, det_eq).arrange(DOWN, buff=0.25),
                             accent_color=B3_YELLOW, pad_x=0.4, pad_y=0.28, min_w=PANEL_W)
        det_card.next_to(mat_card, DOWN, buff=0.45).set_z_index(10)

        if abs(det_val) < 1e-9:
            msg = r"$\det(A)=0$: the plane collapses onto a line, so $A$ has no inverse."
        elif det_val < 0:
            msg = (r"$\det(A)<0$: space is flipped (orientation reverses) and areas scale by "
                   rf"$|\det A| = {abs(det_val):.2f}$.")
        else:
            msg = rf"The unit square's area becomes $\det(A) = {det_val:.2f}$: areas scale by this factor."
        cap4 = make_3b1b_annotation(msg, color=B3_YELLOW)
        self.play(*chrome.step(3), FadeIn(det_card, shift=UP * 0.15), *swap(cap3, cap4), run_time=1.0)
        self.wait(reading_time(msg))
        chrome.outro(focus=det_card, label="Determinant", exclude=list(masks))

    # ══════════════════════════════════════════════════════════════════════════
    # STEP-BY-STEP DERIVATIONS
    # ══════════════════════════════════════════════════════════════════════════

    def render_math_steps(self, steps, title_str):
        """Framed active step card with a dimmed previous-step breadcrumb above it."""
        if not steps:
            return
        make_3b1b_background(self)
        n = len(steps)
        chrome = Chrome(self, title_str, n)
        chrome.play_intro()

        cur_card, cur_cap, cur_prev, last_card = None, None, None, None
        prev_eq_raw = None

        for i, step in enumerate(steps):
            rule = detect_rule(step.description)
            is_final = (i == n - 1)
            color = B3_GREEN if is_final else (RULE_COLORS.get(rule, B3_BLUE) if rule else B3_BLUE)

            eq = build_step_mobject(step, color)
            fit(eq, config.frame_width - 3.2, 2.0)
            parts = [eq]
            if rule and not is_final:
                parts.insert(0, rule_badge(rule, color))
            inner = VGroup(*parts).arrange(DOWN, buff=0.35)
            card = make_card(inner, accent_color=color, pad_x=0.65, pad_y=0.4, min_w=6.2)
            card.move_to([0, -0.05 if prev_eq_raw is not None else 0.3, 0])

            # Dimmed previous-step breadcrumb
            new_prev = None
            if prev_eq_raw is not None:
                ghost_eq = prev_eq_raw.copy().set_opacity(0.42)
                fit(ghost_eq, config.frame_width - 5.0, 0.72)
                arr = MathTex(r"\downarrow", font_size=26, color=B3_DIM).set_opacity(0.6)
                new_prev = VGroup(ghost_eq, arr).arrange(DOWN, buff=0.14).next_to(card, UP, buff=0.16)

            cap = make_3b1b_annotation(step.description, color=color)
            anims = chrome.step(i)
            anims += swap(cur_cap, cap) if cur_cap is not None else [FadeIn(cap, shift=UP * 0.1)]
            anims += swap(cur_card, card) if cur_card is not None else [FadeIn(card, shift=UP * 0.15, scale=0.96)]
            if new_prev is not None:
                anims += swap(cur_prev, new_prev) if cur_prev is not None else [FadeIn(new_prev, shift=DOWN * 0.1)]

            self.play(*anims, run_time=0.9)
            if rule and not is_final:
                self.play(Indicate(eq, color=color, scale_factor=1.04), run_time=0.6)

            self.wait(reading_time(step.description))
            cur_card, cur_cap, cur_prev, last_card = card, cap, new_prev, card
            prev_eq_raw = eq

        chrome.outro(focus=last_card, label="Result")

    # ══════════════════════════════════════════════════════════════════════════
    # GEOMETRY
    # ══════════════════════════════════════════════════════════════════════════

    def render_geometry(self, steps, title_str):
        """Shapes with vertex/center dots, auto-fitted with one shared stage transform."""
        if not steps:
            return
        make_3b1b_background(self)
        chrome = Chrome(self, title_str, len(steps), subtitle="GEOMETRY • VISUAL PROOF")
        chrome.play_intro()

        COLOR_MAP = {"blue": B3_BLUE, "green": B3_GREEN, "teal": B3_TEAL, "purple": B3_PURPLE,
                     "gold": B3_GOLD, "coral": B3_RED, "red": B3_RED, "yellow": B3_YELLOW,
                     "white": B3_WHITE}

        def p3(p):
            p = list(p)
            return np.array([p[0], p[1], p[2] if len(p) > 2 else 0.0], dtype=float)

        built = []
        for step in steps:
            mobs = VGroup()
            if step.type == "geometry" and isinstance(step.data, dict):
                for sd in step.data.get("shapes", []):
                    col = COLOR_MAP.get(str(sd.get("color", "blue")).lower(), B3_BLUE)
                    kind = sd.get("type")
                    try:
                        if kind == "polygon" and len(sd.get("points", [])) >= 3:
                            pts = [p3(p) for p in sd["points"]]
                            poly = Polygon(*pts, color=col, stroke_width=3.2)
                            poly.set_fill(col, opacity=sd.get("fill_opacity", 0.2))
                            verts = VGroup(*[Dot(pt, radius=0.055, color=B3_WHITE, stroke_color=col, stroke_width=1.5) for pt in pts])
                            mobs.add(VGroup(poly, verts))
                        elif kind == "circle":
                            ctr = p3(sd.get("center", ORIGIN))
                            circ = Circle(radius=sd.get("radius", 1.0), color=col, stroke_width=3.2)
                            circ.move_to(ctr).set_fill(col, opacity=0.16)
                            mobs.add(VGroup(circ, Dot(ctr, radius=0.05, color=col)))
                        elif kind == "line":
                            p1 = sd.get("p1", sd.get("start", ORIGIN))
                            p2 = sd.get("p2", sd.get("end", RIGHT))
                            mobs.add(Line(p3(p1), p3(p2), stroke_width=3.2, color=col))
                    except Exception:
                        _log_error(f"geometry shape {kind}")
            built.append(mobs)

        stage_c, stage_w, stage_h = np.array([0.0, 0.1, 0.0]), config.frame_width - 2.6, 4.2
        filled = [m for m in built if len(m)]
        if filled:
            allg = VGroup(*filled)
            c = allg.get_center()
            bw, bh = max(allg.width, 1e-6), max(allg.height, 1e-6)
            s = min(stage_w / bw, stage_h / bh, 2.5)
            for m in filled:
                m.shift(stage_c - c)
                m.scale(s, about_point=stage_c)

        cur_mobs, cur_cap = None, None
        for i, step in enumerate(steps):
            cap = make_3b1b_annotation(step.description, color=B3_BLUE)
            new_mobs = built[i]
            anims = chrome.step(i)
            anims += swap(cur_cap, cap) if cur_cap is not None else [FadeIn(cap, shift=UP * 0.1)]
            if len(new_mobs):
                if cur_mobs is not None and len(cur_mobs):
                    if len(cur_mobs) == len(new_mobs):
                        anims.append(ReplacementTransform(cur_mobs, new_mobs))
                    else:
                        anims += swap(cur_mobs, new_mobs)
                else:
                    anims.append(Create(new_mobs))
                cur_mobs = new_mobs
            self.play(*anims, run_time=1.1)
            self.wait(reading_time(step.description))
            cur_cap = cap

        chrome.outro(focus=cur_mobs if cur_mobs is not None and len(cur_mobs) else None, label="Result")


# ══════════════════════════════════════════════════════════════════════════════
# STANDALONE SCENE WRAPPERS
# ══════════════════════════════════════════════════════════════════════════════

class MathStepsScene(UniversalMathAnimation):
    def __init__(self, steps: List[MathStep], title_str: str, **kwargs):
        self.steps = steps
        self.title_str = title_str
        super().__init__(**kwargs)

    def construct(self):
        try:
            self.render_math_steps(self.steps, self.title_str)
        except Exception:
            _log_error("MathStepsScene")
        if not self._played:
            _message_card(self, "Nothing to show", "No steps were produced for this problem.")


class GeometrySolverScene(UniversalMathAnimation):
    def __init__(self, steps: List[MathStep], title_str: str, **kwargs):
        self.steps = steps
        self.title_str = title_str
        super().__init__(**kwargs)

    def construct(self):
        try:
            self.render_geometry(self.steps, self.title_str)
        except Exception:
            _log_error("GeometrySolverScene")
        if not self._played:
            _message_card(self, "Nothing to show", "No steps were produced for this problem.")


_QUALITY = {"low": (854, 480, 15), "medium": (1280, 720, 30),
            "high": (1920, 1080, 30), "production": (1920, 1080, 60)}


def _prepare_output(output_path: str, quality: str = None):
    output_dir = os.path.dirname(output_path)
    output_file = os.path.basename(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    config.media_dir = output_dir
    config.output_file = output_file
    config.max_files_cached = 500
    q = (quality or os.environ.get("MATH_VIDEO_QUALITY", "medium")).lower()
    w, h, fps = _QUALITY.get(q, _QUALITY["medium"])
    config.pixel_width, config.pixel_height, config.frame_rate = w, h, fps


def generate_solver_video(
    steps: List[MathStep],
    title: str,
    output_path: str,
    scene_class=MathStepsScene,
    quality: str = None,
):
    _prepare_output(output_path, quality)
    scene = scene_class(steps, title)
    scene.render()


# ══════════════════════════════════════════════════════════════════════════════
# WORD PROBLEMS
# ══════════════════════════════════════════════════════════════════════════════

def _build_wp_scene_mobjects(sc: dict):
    """Builds (group, caption, math_mob, narr) for a single word-problem scene dict."""
    parts = []
    phase = sc.get("phase_label", "")
    if phase:
        parts.append(rule_badge(phase, B3_BLUE))
    title_txt = sc.get("title", "")
    if title_txt:
        parts.append(fit(T(title_txt, font_size=34, color=B3_WHITE, weight=BOLD), 11.0, 0.9))

    vt = sc.get("visual_type")
    vp = sc.get("visual_params") or {}

    if vt == "extremum_graph" and isinstance(vp, dict):
        try:
            a3 = float(vp.get("a3", 0.0))
            a = float(vp.get("a", 0.0 if a3 != 0.0 else 1.0))
            b = float(vp.get("b", 8.0))
            c = float(vp.get("c", 0.0))
            x_crit = float(vp.get("x_crit", -4.0))
            y_crit = float(vp.get("y_crit", -16.0))
            is_min = vp.get("is_min", True)

            x_span = max(abs(x_crit) * 1.8, 6.0)
            y_span = max(abs(y_crit) * 1.5, 12.0)
            y_low = y_crit - 2.0 if is_min else y_crit - y_span
            y_high = y_crit + y_span if is_min else y_crit + 2.0

            ax = Axes(
                x_range=[x_crit - x_span, x_crit + x_span, max(1.0, round(x_span / 3))],
                y_range=[y_low, y_high, max(2.0, round(y_span / 3))],
                x_length=5.8,
                y_length=2.45,
                axis_config={"include_numbers": False, "color": B3_DIM, "stroke_width": 2},
            )
            curve = ax.plot(lambda x: a3 * x**3 + a * x**2 + b * x + c, color=B3_BLUE, stroke_width=3.5)
            curve_glow = curve.copy().set_stroke(color=B3_BLUE, width=9, opacity=0.22)
            g_items = [ax, curve_glow, curve]

            if vp.get("show_derivative", True):
                d_line = ax.plot(lambda x: 3 * a3 * x**2 + 2 * a * x + b, color=B3_GOLD, stroke_width=2.4)
                g_items.append(d_line)

            if vp.get("show_critical_point", True):
                pt = ax.c2p(x_crit, y_crit)
                halo = Dot(pt, color=B3_RED, radius=0.16, fill_opacity=0.25)
                dot = Dot(pt, color=B3_RED, radius=0.08)
                drop = DashedLine(ax.c2p(x_crit, y_low), pt, color=B3_DIM, stroke_width=1.5)
                t_seg = Line(
                    ax.c2p(x_crit - x_span * 0.35, y_crit),
                    ax.c2p(x_crit + x_span * 0.35, y_crit),
                    color=B3_GREEN, stroke_width=3,
                )
                coord_lbl = MathTex(
                    rf"({_fmt_num(x_crit)},\,{_fmt_num(y_crit)})",
                    font_size=22, color=B3_RED,
                ).next_to(dot, DOWN if is_min else UP, buff=0.14)
                g_items.extend([drop, t_seg, halo, dot, coord_lbl])

            parts.append(VGroup(*g_items))
        except Exception as e:
            _log_error(f"Manim extremum graph: {e}")

    elif vt == "truth_table" and isinstance(vp, dict):
        try:
            headers = [str(h)[:18] for h in vp.get("headers", [])]
            rows = vp.get("rows", [])[:5]
            if headers and rows:
                col_w = max(1.1, min(10.0 / max(len(headers), 1), 2.2))
                table_rows = []
                hdr_cells = VGroup(*[
                    T(h, font_size=18, color=B3_BLUE, weight=BOLD).move_to([c * col_w, 0, 0])
                    for c, h in enumerate(headers)
                ])
                table_rows.append(hdr_cells)
                for r_idx, row in enumerate(rows):
                    r_cells = VGroup(*[
                        T(
                            str(cell),
                            font_size=18,
                            color=B3_GREEN if str(cell) == "T" else (B3_RED if str(cell) == "F" else B3_WHITE),
                        ).move_to([c * col_w, 0, 0])
                        for c, cell in enumerate(row[:len(headers)])
                    ])
                    table_rows.append(r_cells)
                tbl = VGroup(*table_rows).arrange(DOWN, buff=0.18, aligned_edge=LEFT)
                fit(tbl, 10.6, 2.8)
                parts.append(make_card(tbl, accent_color=B3_BLUE, pad_x=0.45, pad_y=0.25))
        except Exception as e:
            _log_error(f"Manim truth table: {e}")

    elif vt == "test_table" and isinstance(vp, dict):
        try:
            results = vp.get("results", [])[:5]
            passed_cnt = vp.get("passed_count", 0)
            total_cnt = vp.get("total_count", 0)
            lines = [T(f"Tests Passed: {passed_cnt} / {total_cnt}", font_size=22,
                       color=B3_GREEN if passed_cnt == total_cnt and total_cnt > 0 else B3_YELLOW, weight=BOLD)]
            for r in results:
                ok = bool(r.get("passed"))
                lbl = _truncate(str(r.get("label", "case")), 26)
                out_str = _truncate(str(r.get("actual")), 22)
                row_grp = VGroup(
                    T("PASS" if ok else "FAIL", font_size=17, color=B3_GREEN if ok else B3_RED, weight=BOLD),
                    T(f"{lbl}: -> {out_str}", font_size=17, color=B3_WHITE),
                ).arrange(RIGHT, buff=0.25)
                lines.append(row_grp)
            tbl = VGroup(*lines).arrange(DOWN, buff=0.16, aligned_edge=LEFT)
            fit(tbl, 10.6, 2.8)
            parts.append(make_card(tbl, accent_color=B3_GREEN if passed_cnt == total_cnt else B3_YELLOW, pad_x=0.45, pad_y=0.25))
        except Exception as e:
            _log_error(f"Manim test table: {e}")

    math_mob = None
    latex_callout = sc.get("latex_callout")
    code_callout = sc.get("code_callout")
    text_callout = sc.get("text_callout")
    if latex_callout:
        eq = safe_mathtex(latex_callout, color=B3_GOLD, scale=1.15)
        fit(eq, 9.8, 1.8)
        math_mob = make_card(eq, accent_color=B3_GOLD, pad_x=0.5, pad_y=0.26)
        parts.append(math_mob)
    elif code_callout:
        code_txt = Text(str(code_callout), font_size=17, color=B3_TEAL, font=MONO_FONT, line_spacing=1.15)
        fit(code_txt, 10.6, 2.75)
        math_mob = make_card(code_txt, accent_color=B3_TEAL, pad_x=0.45, pad_y=0.25)
        parts.append(math_mob)
    elif text_callout:
        txt_mob = rich_text(str(text_callout), color=B3_GOLD, font_size=24, width_chars=60)
        fit(txt_mob, 10.2, 2.0)
        math_mob = make_card(txt_mob, accent_color=B3_GOLD, pad_x=0.45, pad_y=0.26)
        parts.append(math_mob)
    if not parts:
        parts.append(T(" "))
    group = VGroup(*parts).arrange(DOWN, buff=0.38).move_to([0, 0.18, 0])
    fit(group, 11.6, 4.45)

    narr = _truncate(sc.get("narration", ""), 220)
    cap = make_3b1b_annotation(narr or " ", color=B3_BLUE)
    return group, cap, math_mob, narr


def _wp_wait_time(narr: str, scene_durations, idx: int) -> float:
    if scene_durations and idx < len(scene_durations):
        return max(scene_durations[idx] - 0.5, 2.0)
    return reading_time(narr, lo=2.0)


class WordProblemManimScene(Scene):

    def __init__(self, scenes_data, title_str, scene_durations=None, **kwargs):
        self.scenes_data = scenes_data
        self.title_str = title_str
        self.scene_durations = scene_durations
        super().__init__(**kwargs)

    def construct(self):
        if not self.scenes_data:
            _message_card(self, "Nothing to show", "No scenes were produced for this problem.")
            return

        make_3b1b_background(self)
        n = len(self.scenes_data)
        chrome = Chrome(self, self.title_str, n, subtitle="GUIDED PROBLEM SOLUTION")
        chrome.play_intro()

        cur_group, cur_cap, last_math = None, None, None
        for i, sc in enumerate(self.scenes_data):
            group, cap, math_mob, narr = _build_wp_scene_mobjects(sc)

            anims = chrome.step(i)
            anims += swap(cur_cap, cap) if cur_cap is not None else [FadeIn(cap, shift=UP * 0.1)]
            anims += swap(cur_group, group) if cur_group is not None else [FadeIn(group, shift=UP * 0.15)]
            self.play(*anims, run_time=1.0)

            self.wait(_wp_wait_time(narr, self.scene_durations, i))
            cur_group, cur_cap = group, cap
            if math_mob is not None:
                last_math = math_mob

        chrome.outro(focus=last_math, label="Verified")


class _WordProblemChunkScene(Scene):
    """Renders a single deterministic slice ('intro', 'step', or 'outro') for parallel assembly."""

    def __init__(self, chunk_type: str, scenes_data, title_str: str,
                 scene_durations=None, step_idx: int = 0, **kwargs):
        self.chunk_type = chunk_type
        self.scenes_data = scenes_data
        self.title_str = title_str
        self.scene_durations = scene_durations
        self.step_idx = step_idx
        super().__init__(**kwargs)

    def construct(self):
        make_3b1b_background(self)
        n = len(self.scenes_data)
        chrome = Chrome(self, self.title_str, n, subtitle="GUIDED PROBLEM SOLUTION")

        if self.chunk_type == "intro":
            chrome.play_intro()
            return

        self.add(chrome.title, chrome._track, chrome._fill, chrome._head)

        if self.chunk_type == "step":
            i = self.step_idx
            prev_group = prev_cap = None
            if i > 0:
                chrome.set_step(i - 1)
                prev_group, prev_cap, _, _ = _build_wp_scene_mobjects(self.scenes_data[i - 1])
                self.add(prev_group, prev_cap)

            group, cap, _, narr = _build_wp_scene_mobjects(self.scenes_data[i])
            anims = chrome.step(i)
            anims += swap(prev_cap, cap) if prev_cap is not None else [FadeIn(cap, shift=UP * 0.1)]
            anims += swap(prev_group, group) if prev_group is not None else [FadeIn(group, shift=UP * 0.15)]
            self.play(*anims, run_time=1.0)
            self.wait(_wp_wait_time(narr, self.scene_durations, i))
            return

        if self.chunk_type == "outro":
            chrome.set_step(n - 1)
            last_group, last_cap, last_math, _ = _build_wp_scene_mobjects(self.scenes_data[-1])
            self.add(last_group, last_cap)
            chrome.outro(focus=last_math, label="Verified")


def _find_rendered_mp4(search_dir: str, scene: Scene = None) -> str:
    if scene is not None:
        fw_path = getattr(getattr(getattr(scene, "renderer", None), "file_writer", None), "movie_file_path", None)
        if fw_path and os.path.exists(str(fw_path)):
            return str(fw_path)
    for root, dirs, files in os.walk(search_dir):
        dirs[:] = [d for d in dirs if d != "partial_movie_files"]
        for f in files:
            if f.endswith(".mp4"):
                return os.path.join(root, f)
    return ""


def _render_wp_chunk_worker(task: dict) -> str:
    """Top-level picklable worker for parallel WordProblemManimScene chunk rendering."""
    chunk_dir = task["chunk_dir"]
    os.makedirs(chunk_dir, exist_ok=True)
    chunk_out = os.path.join(chunk_dir, "chunk.mp4")
    _prepare_output(chunk_out, task["quality"])
    scene = _WordProblemChunkScene(
        chunk_type=task["chunk_type"],
        scenes_data=task["scenes_data"],
        title_str=task["title"],
        scene_durations=task["scene_durations"],
        step_idx=task.get("step_idx", 0),
    )
    scene.render()
    rendered = _find_rendered_mp4(chunk_dir, scene)
    if not rendered or not os.path.exists(rendered) or os.path.getsize(rendered) == 0:
        raise RuntimeError(f"Chunk {task['chunk_type']}:{task.get('step_idx', '')} produced no MP4")
    return rendered


def _concat_mp4_chunks(chunk_files: List[str], output_path: str, work_dir: str) -> bool:
    """Losslessly concatenates Manim chunk MP4s with FFmpeg concat demuxer."""
    list_path = os.path.join(work_dir, "concat_list.txt")
    with open(list_path, "w", encoding="utf-8") as f:
        for p in chunk_files:
            norm = os.path.abspath(p).replace("\\", "/").replace("'", "'\\''")
            f.write(f"file '{norm}'\n")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", list_path,
        "-c", "copy",
        output_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return res.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0


def render_word_problem_manim(scenes_data: list, title: str, output_path: str, quality: str = None, add_voice: bool = True):
    from voice import build_manim_voiceover_and_srt, mux_video_and_audio
    import concurrent.futures
    import multiprocessing

    temp_dir = tempfile.mkdtemp(prefix="manim_voice_")
    scene_durations = None
    master_audio_path = None
    srt_path = None

    if add_voice and scenes_data:
        try:
            master_audio_path, srt_path, scene_durations = build_manim_voiceover_and_srt(
                scenes=scenes_data,
                title=title,
                temp_dir=temp_dir
            )
        except Exception as e:
            print(f"[video] Failed to generate voiceover: {e}", file=sys.stderr)

    raw_video_path = output_path
    needs_mux = bool(master_audio_path and os.path.exists(master_audio_path))
    if needs_mux:
        raw_video_path = os.path.join(temp_dir, "raw_video.mp4")

    rendered_parallel = False
    if scenes_data and len(scenes_data) >= 2:
        try:
            tasks = [{
                "chunk_type": "intro",
                "scenes_data": scenes_data,
                "title": title,
                "scene_durations": scene_durations,
                "quality": quality,
                "chunk_dir": os.path.join(temp_dir, "chunk_intro"),
            }]
            for idx in range(len(scenes_data)):
                tasks.append({
                    "chunk_type": "step",
                    "step_idx": idx,
                    "scenes_data": scenes_data,
                    "title": title,
                    "scene_durations": scene_durations,
                    "quality": quality,
                    "chunk_dir": os.path.join(temp_dir, f"chunk_step_{idx}"),
                })
            tasks.append({
                "chunk_type": "outro",
                "scenes_data": scenes_data,
                "title": title,
                "scene_durations": scene_durations,
                "quality": quality,
                "chunk_dir": os.path.join(temp_dir, "chunk_outro"),
            })

            max_workers = min(len(tasks), max(os.cpu_count() or 2, 2), 6)
            mp_ctx = multiprocessing.get_context("spawn")
            with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers, mp_context=mp_ctx) as pool:
                chunk_files = list(pool.map(_render_wp_chunk_worker, tasks))

            os.makedirs(os.path.dirname(os.path.abspath(raw_video_path)), exist_ok=True)
            rendered_parallel = _concat_mp4_chunks(chunk_files, raw_video_path, temp_dir)
        except Exception as e:
            print(f"[video] Parallel render fallback to sequential: {e}", file=sys.stderr)
            rendered_parallel = False

    if not rendered_parallel:
        _prepare_output(raw_video_path, quality)
        scene = WordProblemManimScene(scenes_data, title, scene_durations=scene_durations)
        scene.render()
        if not os.path.exists(raw_video_path):
            found = _find_rendered_mp4(temp_dir if needs_mux else os.path.dirname(raw_video_path), scene)
            if found:
                raw_video_path = found

    if needs_mux:
        actual_manim_file = raw_video_path if os.path.exists(raw_video_path) else _find_rendered_mp4(temp_dir)
        if actual_manim_file and os.path.exists(actual_manim_file):
            success = mux_video_and_audio(actual_manim_file, master_audio_path, output_path, srt_path=srt_path)
            if not success:
                shutil.copy2(actual_manim_file, output_path)
        else:
            print(f"[video] Manim raw video not found for {raw_video_path}", file=sys.stderr)
    elif not os.path.exists(output_path) and os.path.exists(raw_video_path):
        shutil.copy2(raw_video_path, output_path)

    try:
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass


if __name__ == "__main__":
    UniversalMathAnimation().render()