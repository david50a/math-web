"""
video.py - Manim renderer for the math-solver videos.

Every scene shares the same "chrome": an animated title card that settles into
a header, a step counter pill, a glowing progress bar, a glassmorphic caption
strip, and a highlighted fade-out outro.
Public API (unchanged): UniversalMathAnimation, MathStepsScene,
GeometrySolverScene, WordProblemManimScene, generate_solver_video,
render_word_problem_manim.
"""
import ast
import concurrent.futures
import json
import math
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import traceback
from typing import List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(BASE_DIR, "engine")
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)
if ENGINE_DIR not in sys.path:
    sys.path.append(ENGINE_DIR)

from manim import *
import numpy as np
from PIL import Image

try:
    import manimpango
except ImportError:
    manimpango = None

import algebra
import derivative
import eigenvalues_and_eigenvector as eigen_mod
import geometry
import integral
import linear_algebra_solver as solvers
import stats_engine
import trigonometry
from math_models import (
    MathStep, Node, Const, Var, Add, Mul, Pow, Sin, Cos, Exp, Ln,
    parse_expr, to_latex as ml_to_latex, to_string,
)
from voice import build_manim_voiceover_and_srt, mux_video_and_audio, synthesize_cached_clip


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

# Beginner-friendly jargon replacements (Rule 5: Eliminate Jargon on Screen)
_JARGON_REPLACEMENTS = {
    "discriminant": "Number of solutions",
    "coefficient": "Multiplier",
    "coefficients": "Multipliers",
    "power rule": "Bring power down",
    "product rule": "Multiply two parts",
    "sum rule": "Split at plus",
    "chain rule": "Outside then inside",
    "constant rule": "Fixed number drops",
    "quotient rule": "Top over bottom",
    "difference": "Subtract parts",
    "substitution": "Plug in value",
    "integration": "Total area",
    "quadratic": "Curved equation",
    "factoring": "Split into factors",
    "elimination": "Cancel a term",
    "determinant": "Area stretch",
    "derivative": "Rate of change",
    "step-by-step visualization": "Visual guide",
    "guided problem solution": "Step-by-step story",
    "kadane's dynamic programming": "Best streak so far",
    "single-pass two-state tracking": "Track top two in one pass",
    "hash map complement lookup": "Remember what we saw",
    "boyer-moore majority voting": "Pair up and cancel",
    "lifo stack bracket matching": "Match last opened first",
    "modus ponens": "If-then chain",
    "modus tollens": "Reverse if-then",
    "hypothetical syllogism": "Link two rules",
    "disjunctive syllogism": "Rule out one choice",
    "de morgan's law": "Flip 'and' / 'or'",
}


def plain_label(text: str) -> str:
    """Replaces technical jargon with plain beginner-friendly phrases and strips raw markdown."""
    raw = str(text or "").replace("`", "").replace("**", "").strip()
    if not raw:
        return ""
    low = raw.lower()
    if low in _JARGON_REPLACEMENTS:
        return _JARGON_REPLACEMENTS[low]
    out = raw
    for jargon, friendly in _JARGON_REPLACEMENTS.items():
        out = re.sub(rf"\b{re.escape(jargon)}\b", friendly, out, flags=re.IGNORECASE)
    return out


# Layout (frame is 14.22 x 8 units)
CAPTION_Y   = -3.05            # centre line of the caption strip
LEFT_STAGE_X = -3.25           # concrete visual intuition (locked left)
RIGHT_STAGE_X = 3.45           # linked formula / code (locked right)
PANEL_X     = 3.85             # centre x of the right-hand panel
PANEL_W     = 5.4
PANEL_H     = 2.3
AXES_CENTER = np.array([-3.35, -0.05, 0.0])


def _pick_font() -> str:
    """Use a clean sans-serif if one is installed; otherwise Manim's default."""
    try:
        available = set(manimpango.list_fonts()) if manimpango is not None else set()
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
        available = set(manimpango.list_fonts()) if manimpango is not None else set()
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
    r"\forall": "∀", r"\exists": "∃", r"\notin": "∉", r"\in": "∈",
    r"\cdots": "…", r"\ldots": "…", r"\dots": "…",
    r"\implies": "⇒", r"\iff": "⇔", r"\rightarrow": "→", r"\to": "→",
    r"\vdash": "⊢", r"\neq": "≠", r"\leq": "≤", r"\geq": "≥",
    r"\approx": "≈", r"\equiv": "≡", r"\pm": "±",
    r"\land": "∧", r"\wedge": "∧", r"\lor": "∨", r"\vee": "∨",
    r"\lnot": "¬", r"\neg": "¬",
    r"\Delta": "Δ", r"\sum": "Σ", r"\int": "∫",
    r"\cdot": "·", r"\times": "×", r"\pi": "π", r"\infty": "∞",
    r"\theta": "θ", r"\lambda": "λ", r"\det": "det",
    r"\hat": "", r"\imath": "i", r"\jmath": "j",
    r"\qquad": " ", r"\quad": " ", r"\;": " ", r"\,": " ",
    r"\{": "{", r"\}": "}", r"\\": " ",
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
    """Word-wrap without splitting inside a $...$ run or stranding '&' / '+' connectors."""
    protected = re.sub(r"\$[^$]*\$", lambda m: m.group(0).replace(" ", "\u00a0"), marked)
    protected = re.sub(r"\s([&+])\s", lambda m: f" {m.group(1)}\u00a0", protected)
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
    s = str(s or "")
    for _ in range(3):
        s = re.sub(r"\\(?:text|mathrm|textbf|mathsf)\{([^{}]*)\}", r"\1", s)
        s = re.sub(r"\\d?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", s)
        s = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", s)
    for k in sorted(_TEX_TO_UNICODE, key=len, reverse=True):
        s = s.replace(k, _TEX_TO_UNICODE[k])
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = s.replace("$", "")
    # Remove grouping braces from LaTeX scripts like x^{2} while keeping set braces like {1, 2}
    s = re.sub(r"\^\{([^{}]+)\}", r"^\1", s)
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)
    return re.sub(r"\s+", " ", s).strip()


_TEX_RUNTIME_BROKEN = False


def _mark_tex_broken_if_fatal(exc: Exception) -> None:
    global _TEX_RUNTIME_BROKEN
    msg = str(exc).lower()
    if any(k in msg for k in ("did not produce a log file", "fresh tex installation", "no such file", "not found", "cannot find")):
        _TEX_RUNTIME_BROKEN = True


def rich_line(line: str, color=B3_WHITE, font_size=24):
    if _TEX_RUNTIME_BROKEN:
        return T(_strip_tex(line), font_size=int(font_size * 0.85), color=color)
    try:
        return Tex(_line_to_tex(line), color=color, font_size=font_size)
    except Exception as exc:
        _mark_tex_broken_if_fatal(exc)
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
    text = " ".join(str(text).replace("`", "").replace("**", "").split())
    if len(text) <= limit:
        return text
    sub = text[:limit]
    for sep in (". ", "! ", "? "):
        idx = sub.rfind(sep)
        if idx >= int(limit * 0.35):
            return sub[: idx + 1].strip()
    cut = sub.rsplit(" ", 1)[0].rstrip(",;:-&")
    return cut or sub


def fit(mob, max_w=None, max_h=None):
    if max_w and mob.width > max_w:
        mob.scale_to_fit_width(max_w)
    if max_h and mob.height > max_h:
        mob.scale_to_fit_height(max_h)
    return mob


def safe_mathtex(latex, color=B3_WHITE, scale=1.0, font_size=48):
    if _TEX_RUNTIME_BROKEN:
        return T(_strip_tex(str(latex)), font_size=30, color=color)
    try:
        m = MathTex(latex, color=color, font_size=font_size)
    except Exception as exc:
        _mark_tex_broken_if_fatal(exc)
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


def make_3b1b_annotation(text: str, color=B3_GOLD, width=12.2):
    """Sleek glassmorphic caption strip: dark pill backdrop + accent bar + wrapped math text."""
    body = rich_text(text, color=B3_WHITE, font_size=22, width_chars=68)
    fit(body, width - 0.7, 1.18)
    bar = Line(UP * (body.height / 2 + 0.05), DOWN * (body.height / 2 + 0.05),
               stroke_width=4.5, color=color)
    inner = VGroup(bar, body).arrange(RIGHT, buff=0.28)
    bg = RoundedRectangle(
        corner_radius=0.16,
        width=max(inner.width + 0.65, 5.2),
        height=max(inner.height + 0.28, 0.68),
        fill_color=B3_CARD, fill_opacity=0.88,
        stroke_color=color, stroke_width=1.1, stroke_opacity=0.45,
    )
    inner.move_to(bg.get_center())
    strip = VGroup(bg, inner).move_to([0, CAPTION_Y, 0]).set_z_index(10)
    min_bottom = -config.frame_height / 2 + 0.24
    if strip.get_bottom()[1] < min_bottom:
        strip.shift(UP * (min_bottom - strip.get_bottom()[1]))
    return strip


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
            raw_data = step.data.get("matrix") if isinstance(step.data, dict) else step.data
            if raw_data:
                fmt = [[_fmt_num(v) for v in row] for row in raw_data]
                try:
                    m = Matrix(fmt, h_buff=1.4, v_buff=0.9).scale(0.95)
                except Exception:
                    m = Matrix(fmt, h_buff=1.2, v_buff=0.8, element_to_mobject=lambda s: T(str(s), font_size=26)).scale(0.95)
                m.set_color(B3_WHITE)
                m.get_brackets().set_color(color)
                return m
        except Exception:
            _log_error("matrix step")
    if step.type == "text":
        return T(step.latex.replace("\\\\", "\n"), font_size=30, color=B3_WHITE, line_spacing=1.2)
    return safe_mathtex(step.latex, color=B3_WHITE, scale=1.25)


def rule_badge(rule: str, color):
    """Tinted pill badge with a glowing indicator dot and plain-English label."""
    dot = Dot(radius=0.045, color=color)
    label = T(plain_label(rule).upper(), font_size=15, color=color, weight=BOLD)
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
# CONCRETE VISUAL INTUITION BUILDERS (Rule 1 & Rule 2)
# ══════════════════════════════════════════════════════════════════════════════

def _build_balance_bars_visual(
    lhs_blocks: list,
    rhs_blocks: list,
    brace_label: str = "",
    pointer_target_idx: int = -1,
):
    """
    Physical bars on a balance beam: e.g. [x] + [3] balanced against [7].
    Each block dict: {'label': str, 'weight': float, 'color': str}.
    """
    def _make_pan(blocks):
        bars = []
        for b in blocks:
            w = max(0.55, min(float(b.get("weight", 1.0)) * 0.45, 2.3))
            col = b.get("color", B3_BLUE)
            rect = RoundedRectangle(
                corner_radius=0.1, width=w, height=0.68,
                fill_color=col, fill_opacity=0.35,
                stroke_color=col, stroke_width=2.4,
            )
            lbl = T(str(b.get("label", "")), font_size=22, color=B3_WHITE, weight=BOLD)
            fit(lbl, w - 0.14, 0.48)
            lbl.move_to(rect)
            bars.append(VGroup(rect, lbl))
        if not bars:
            bars.append(RoundedRectangle(corner_radius=0.08, width=0.6, height=0.4,
                                         stroke_color=B3_DIM, stroke_width=1.5, fill_opacity=0.08))
        row = VGroup(*bars).arrange(RIGHT, buff=0.1)
        pan_line = Line(LEFT * max(row.width / 2 + 0.2, 1.0), RIGHT * max(row.width / 2 + 0.2, 1.0),
                        stroke_width=3.2, color=B3_DIM)
        pan_line.next_to(row, DOWN, buff=0.08)
        return VGroup(row, pan_line), bars

    left_pan, left_bars = _make_pan(lhs_blocks)
    right_pan, _ = _make_pan(rhs_blocks)
    pans = VGroup(left_pan, right_pan).arrange(RIGHT, buff=0.8, aligned_edge=DOWN)

    beam = Line(
        [left_pan.get_bottom()[0], left_pan.get_bottom()[1] - 0.12, 0],
        [right_pan.get_bottom()[0], right_pan.get_bottom()[1] - 0.12, 0],
        stroke_width=4, color=B3_WHITE,
    )
    fulcrum = Triangle(color=B3_GOLD, fill_color=B3_GOLD, fill_opacity=0.35, stroke_width=2.2)
    fulcrum.scale(0.28).next_to(beam, DOWN, buff=0.04)

    elems = [pans, beam, fulcrum]
    if brace_label and left_bars:
        idx = pointer_target_idx if 0 <= pointer_target_idx < len(left_bars) else len(left_bars) - 1
        target_bar = left_bars[idx]
        br = Brace(target_bar, UP, buff=0.1, color=B3_YELLOW)
        br_txt = T(plain_label(brace_label), font_size=18, color=B3_YELLOW, weight=BOLD).next_to(br, UP, buff=0.08)
        elems.extend([br, br_txt])

    grp = VGroup(*elems)
    fit(grp, 5.6, 3.3)
    return grp


def _build_array_bars_visual(items: list, highlight_idx: int = 0, second_idx: int = -1, brace_label: str = ""):
    """Physical labeled blocks representing array items with pointer arrows."""
    cells = []
    for idx, val in enumerate(items[:8]):
        is_hi = idx == highlight_idx
        is_sec = idx == second_idx
        col = B3_YELLOW if is_hi else (B3_TEAL if is_sec else B3_BLUE)
        box = RoundedRectangle(
            corner_radius=0.12, width=0.72, height=0.72,
            fill_color=col, fill_opacity=0.32 if (is_hi or is_sec) else 0.14,
            stroke_color=col, stroke_width=2.8 if (is_hi or is_sec) else 1.8,
        )
        txt = T(str(val), font_size=22, color=B3_WHITE, weight=BOLD).move_to(box)
        cells.append(VGroup(box, txt))
    row = VGroup(*cells).arrange(RIGHT, buff=0.12)
    elems = [row]

    if 0 <= highlight_idx < len(cells):
        arr = Arrow(cells[highlight_idx].get_bottom() + DOWN * 0.55, cells[highlight_idx].get_bottom() + DOWN * 0.08,
                    buff=0, color=B3_YELLOW, stroke_width=3.2, max_tip_length_to_length_ratio=0.25)
        lbl = T(plain_label(brace_label or "Check here"), font_size=17, color=B3_YELLOW, weight=BOLD).next_to(arr, DOWN, buff=0.08)
        elems.extend([arr, lbl])

    grp = VGroup(*elems)
    fit(grp, 5.6, 3.1)
    return grp


def _build_motion_track_visual(start_lbl: str = "0", end_lbl: str = "Target", arrow_label: str = "Moving", show_brace: str = ""):
    """Concrete horizontal track with moving object + force/speed arrow."""
    track = NumberLine(x_range=[0, 4, 1], length=4.8, color=B3_DIM, include_numbers=False, include_tip=True)
    start_dot = Dot(track.n2p(0.4), radius=0.11, color=B3_TEAL)
    end_dot = Dot(track.n2p(3.2), radius=0.14, color=B3_YELLOW)
    halo = Dot(track.n2p(3.2), radius=0.26, color=B3_YELLOW, fill_opacity=0.22)
    vel_arrow = Arrow(track.n2p(0.55), track.n2p(2.95), buff=0.05, color=B3_BLUE, stroke_width=4.0)
    a_lbl = T(plain_label(arrow_label), font_size=18, color=B3_BLUE, weight=BOLD).next_to(vel_arrow, UP, buff=0.12)
    s_lbl = T(start_lbl, font_size=16, color=B3_DIM).next_to(start_dot, DOWN, buff=0.14)
    e_lbl = T(end_lbl, font_size=16, color=B3_YELLOW, weight=BOLD).next_to(end_dot, DOWN, buff=0.14)
    elems = [track, start_dot, halo, end_dot, vel_arrow, a_lbl, s_lbl, e_lbl]
    if show_brace:
        br = Brace(vel_arrow, DOWN, buff=0.42, color=B3_GREEN)
        bt = T(plain_label(show_brace), font_size=17, color=B3_GREEN, weight=BOLD).next_to(br, DOWN, buff=0.08)
        elems.extend([br, bt])
    grp = VGroup(*elems)
    fit(grp, 5.6, 3.2)
    return grp


def _build_logic_gates_visual(boxes: list, conclusion_lbl: str = "", brace_label: str = ""):
    """Concrete cause-and-effect boxes connected by arrows."""
    nodes = []
    for idx, b in enumerate(boxes[:3]):
        col = B3_GREEN if idx == len(boxes[:3]) - 1 else B3_BLUE
        clean_b = _strip_tex(str(b)) if "\\" in str(b) else str(b)
        txt = plain_label(clean_b)
        wrapped_b = "\n".join(textwrap.wrap(txt, width=18, break_long_words=False) or [txt])
        lbl = T(wrapped_b, font_size=18, color=B3_WHITE, weight=BOLD, line_spacing=1.12)
        fit(lbl, 2.45, 0.9)
        card = make_card(lbl, accent_color=col, pad_x=0.28, pad_y=0.2, min_w=1.6)
        nodes.append(card)
    if len(nodes) == 1:
        chain = VGroup(nodes[0])
    else:
        arranged = []
        for idx, nd in enumerate(nodes):
            arranged.append(nd)
            if idx < len(nodes) - 1:
                arranged.append(Arrow(LEFT * 0.25, RIGHT * 0.25, buff=0, color=B3_YELLOW, stroke_width=3.2))
        chain = VGroup(*arranged).arrange(RIGHT, buff=0.18)
    elems = [chain]
    if brace_label:
        br = Brace(chain, DOWN, buff=0.16, color=B3_YELLOW)
        bt = T(plain_label(brace_label), font_size=17, color=B3_YELLOW, weight=BOLD).next_to(br, DOWN, buff=0.08)
        elems.extend([br, bt])
    grp = VGroup(*elems)
    fit(grp, 5.6, 3.1)
    return grp


# ══════════════════════════════════════════════════════════════════════════════
# CHROME: title card -> header, step counter pill, glowing progress bar, outro
# ══════════════════════════════════════════════════════════════════════════════

class Chrome:
    def __init__(self, scene: Scene, title_str: str, total_steps: int, subtitle: str = "VISUAL GUIDE"):
        self.scene = scene
        self.title_str = plain_label(title_str)
        self.subtitle = plain_label(subtitle).upper()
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

    def play_intro(self, extra_wait: float = 0.0):
        s = self.scene
        big = make_3b1b_title(self.title_str, 52, max_width=self._W - 2.0).move_to(ORIGIN).set_z_index(10)
        eyebrow = T(self.subtitle, font_size=16, color=B3_TEAL, weight=BOLD).next_to(big, UP, buff=0.35).set_z_index(10)
        s.play(FadeIn(eyebrow, shift=DOWN * 0.15), FadeIn(big[0], shift=UP * 0.25), Create(big[1]), run_time=1.15)
        s.wait(0.75 + max(0.0, float(extra_wait)))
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
    try:
        axes = Axes(
            x_range=[x_min, x_max, 1], y_range=[y_min, y_max, step],
            x_length=x_length, y_length=y_length,
            axis_config={"color": B3_DIM, "stroke_width": 2.0, "include_tip": True,
                         "tip_length": 0.16, "include_numbers": True, "font_size": 17},
            x_axis_config={"numbers_to_exclude": [0], "decimal_number_config": {"num_decimal_places": 0}},
            y_axis_config={"numbers_to_exclude": [0], "decimal_number_config": {"num_decimal_places": places}},
        )
    except Exception:
        axes = Axes(
            x_range=[x_min, x_max, 1], y_range=[y_min, y_max, step],
            x_length=x_length, y_length=y_length,
            axis_config={"color": B3_DIM, "stroke_width": 2.0, "include_tip": True,
                         "tip_length": 0.16, "include_numbers": False},
        )
    return axes, y_min, y_max


# ══════════════════════════════════════════════════════════════════════════════
# MAIN SCENE
# ══════════════════════════════════════════════════════════════════════════════

class UniversalMathAnimation(Scene):
    _played = False

    def __init__(self, **kwargs):
        self._narration_events = []
        self._narration_file = os.environ.get("MATH_NARRATION_FILE", "").strip()
        super().__init__(**kwargs)

    def play(self, *args, **kwargs):
        self._played = True
        return super().play(*args, **kwargs)

    def _narrate_wait(self, text: str, min_wait: float = 1.4, max_wait: float = 45.0):
        """
        Records a narration event synced to the current Manim timeline and waits
        long enough for the spoken explanation to finish without overlap.
        """
        clean = " ".join(str(text or "").replace("`", "").replace("**", "").split())
        if not clean:
            self.wait(min_wait)
            return

        start_t = float(getattr(self.renderer, "time", 0.0) or 0.0)
        audio_path = ""
        audio_dur = 0.0
        if self._narration_file:
            try:
                audio_path, audio_dur = synthesize_cached_clip(clean)
            except Exception:
                audio_path, audio_dur = "", 0.0

        if audio_dur > 0.0:
            wait_dur = min(max_wait, max(min_wait, audio_dur + 0.3))
        else:
            wait_dur = min(max_wait, max(min_wait, reading_time(clean, lo=min_wait, hi=max_wait)))

        self._narration_events.append({
            "start": round(start_t, 3),
            "end": round(start_t + (audio_dur or wait_dur), 3),
            "text": clean,
            "audio_path": audio_path,
        })
        self.wait(wait_dur)

    def _record_speech(self, text: str, start_t: float) -> float:
        """Synthesizes/records a narration event at `start_t` without waiting, returning audio duration."""
        clean = " ".join(str(text or "").replace("`", "").replace("**", "").split())
        if not clean:
            return 0.0
        audio_path = ""
        audio_dur = 0.0
        if self._narration_file:
            try:
                audio_path, audio_dur = synthesize_cached_clip(clean)
            except Exception:
                audio_path, audio_dur = "", 0.0
        dur = audio_dur if audio_dur > 0.0 else reading_time(clean, lo=1.5, hi=8.0)
        self._narration_events.append({
            "start": round(max(0.0, start_t), 3),
            "end": round(max(0.0, start_t) + dur, 3),
            "text": clean,
            "audio_path": audio_path,
        })
        return dur

    def _narrate_intro(self, chrome: Chrome, spoken_intro: str):
        dur = self._record_speech(spoken_intro, start_t=0.2)
        extra = max(0.0, (dur + 0.35) - 2.9)
        chrome.play_intro(extra_wait=extra)

    def _narrate_outro(self, chrome: Chrome, focus=None, label="Result", outro_text: str = "", exclude=()):
        cur_t = float(getattr(self.renderer, "time", 0.0) or 0.0)
        msg = outro_text or "Solution complete and verified."
        dur = self._record_speech(msg, start_t=cur_t + 0.35)
        hold = max(2.0, dur + 0.4 - 0.9)
        chrome.outro(focus=focus, label=label, hold=hold, exclude=exclude)

    def _flush_narration(self):
        if not self._narration_file or not self._narration_events:
            return
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self._narration_file)), exist_ok=True)
            with open(self._narration_file, "w", encoding="utf-8") as f:
                json.dump(self._narration_events, f, indent=2)
        except Exception as e:
            _log_error(f"narration write: {e}")

    def construct(self):
        try:
            self._dispatch()
        except Exception:
            _log_error("scene")
        finally:
            self._flush_narration()
        if not self._played:
            _message_card(self, "We couldn't visualize this one",
                          "Check the expression and try again.")

    @staticmethod
    def _build_engine_strategy(title_str: str, input_str: str, method_id: str = "", op: str = "") -> str:
        low_title = (title_str or "").lower()
        low_id = (method_id or "").lower()
        if "quad-formula" in low_id or "quadratic formula" in low_title:
            return "The engine parses coefficients a, b, c, evaluates the discriminant b^2 - 4ac, and applies the Quadratic Formula."
        if "quad-factor" in low_id or "factoring" in low_title:
            return "The engine extracts coefficients, searches for factor pairs summing to b and multiplying to a*c, and sets each factor to zero."
        if "complete-square" in low_id or "completing the square" in low_title:
            return "The engine normalizes the x^2 term, adds (b/2)^2 to both sides to form a perfect square, and takes square roots."
        if "rational-root" in low_id or "rational root" in low_title:
            return "The engine lists factors p/q of the constant and leading terms, tests candidate roots, and factors down the polynomial."
        if "cardano" in low_id or "cardano" in low_title:
            return "The engine shifts the cubic to remove the x^2 term (depressed cubic) and solves using Cardano's radical formula."
        if "rref" in low_id or "gaussian" in low_title:
            return "The engine selects non-zero pivots column by column and performs row operations until reduced row echelon form is reached."
        if "cramer" in low_id:
            return "The engine computes the main determinant det(A), swaps each column with b for det(A_i), and divides det(A_i) / det(A)."
        if "inverse" in low_id:
            return "The engine augments [A | I] and applies Gauss-Jordan row operations until the left side becomes I, leaving A^-1 on the right."
        if op == "trigonometry" or "trig" in low_title:
            return "The engine simplifies trig functions using unit-circle identities, isolates the angle, and checks all principal solutions."
        if op == "statistics" or any(w in (input_str or "").lower() for w in ("mean", "median", "variance", "std")):
            return "The engine parses the dataset, orders or sums the values, and applies the statistical formula step-by-step."
        if "simpson" in low_id or "trapezoid" in low_id or "midpoint" in low_id:
            return "The engine splits the interval into equal sub-intervals, samples f(x) at grid points, and sums weighted areas."
        return "The engine parses the input into structured terms, applies exact mathematical transformations step-by-step, and verifies the result."

    def _dispatch(self):
        input_str    = os.environ.get("MATH_EXPR", "x^2 + 3*x")
        problem_type = os.environ.get("MATH_OP", "derivative")
        method_id    = os.environ.get("MATH_METHOD_ID", "").strip()
        method_name  = os.environ.get("MATH_METHOD_NAME", "").strip()

        if method_id:
            try:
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
                    clean_expr = input_str
                    if clean_expr.lower().startswith('integrate(') and clean_expr.endswith(')'):
                        clean_expr = clean_expr[10:-1]
                    node = parse_expr(clean_expr)
                    _, steps = integral.integrate_node(node)
                    title_str = method_name or "Symbolic Integration"
                elif method_id in ["integral-simpson", "integral-trapezoid", "integral-midpoint"]:
                    clean_expr = input_str
                    if clean_expr.lower().startswith('integrate(') and clean_expr.endswith(')'):
                        clean_expr = clean_expr[10:-1]
                    node = parse_expr(clean_expr)
                    rule_type = "simpson" if "simpson" in method_id else ("trapezoid" if "trapezoid" in method_id else "midpoint")
                    _, steps = integral.integrate_numerical(node, 0, 1, 6, rule_type)
                    title_str = method_name or f"{rule_type.capitalize()} Rule Quadrature"
                elif method_id == "derive-rules":
                    clean_expr = input_str
                    if clean_expr.lower().startswith('derive(') and clean_expr.endswith(')'):
                        clean_expr = clean_expr[7:-1]
                    node = parse_expr(clean_expr)
                    _, steps = derivative.derive(node)
                    title_str = method_name or "Differentiation Rules"
                elif method_id in ["linear-rref", "matrix-rref"]:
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
                    matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
                    if matrices:
                        matrix = ast.literal_eval(matrices[0])
                        A = [row[:-1] for row in matrix]
                        b = [row[-1] for row in matrix]
                        _, steps = solvers.cremer(A, b)
                    title_str = method_name or "Cramer's Rule"
                elif method_id == "linear-inverse":
                    matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
                    if matrices:
                        matrix = ast.literal_eval(matrices[0])
                        A = [row[:-1] for row in matrix] if len(matrix[0]) == len(matrix) + 1 else matrix
                        _, steps = solvers.inverse(A)
                    title_str = method_name or "Matrix Inverse"
                else:
                    _, steps = algebra.solve_algebra_pure(input_str, allow_complex=True)
                    title_str = method_name or f"Solving: {input_str}"

                if steps:
                    strat = self._build_engine_strategy(title_str, input_str, method_id=method_id, op=problem_type)
                    self.render_math_steps(steps, title_str, strategy_note=strat)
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
            sol_str, steps = trigonometry.solve_trigonometry(input_str)
            strat = self._build_engine_strategy("Trigonometry", input_str, op="trigonometry")
            self.render_math_steps(steps, f"Trigonometry: {_truncate(input_str, 72)}", strategy_note=strat, final_result=str(sol_str))
        elif problem_type == "statistics":
            sol_str, steps = stats_engine.solve_statistics(input_str)
            strat = self._build_engine_strategy("Statistics", input_str, op="statistics")
            self.render_math_steps(steps, f"Statistics: {_truncate(input_str, 72)}", strategy_note=strat, final_result=str(sol_str))
        elif problem_type == "geometry":
            sol_str, steps = geometry.solve_geometry(input_str)
            self.render_geometry(steps, f"Geometry: {_truncate(input_str, 72)}", final_result=str(sol_str))
        else:
            sol_str, steps = algebra.solve_algebra_pure(input_str, allow_complex=True)
            strat = self._build_engine_strategy("Algebra", input_str, op="algebra")
            self.render_math_steps(steps, f"Solving: {_truncate(input_str, 72)}", strategy_note=strat, final_result=str(sol_str))

    # ══════════════════════════════════════════════════════════════════════════
    # DERIVATIVE
    # ══════════════════════════════════════════════════════════════════════════

    def render_derivative_3b1b(self, input_str: str):
        """
        Glowing curve f(x), live tangent line with slope triangle & projection line,
        HUD card tracking x and slope, framed symbolic steps, and traced f'(x).
        """
        try:
            node = parse_expr(input_str)
            orig_node = node
            soln_node, steps = derivative.derive(node)
            steps = filter_derivative_steps(steps)
        except Exception:
            _log_error("derivative parse")
            return

        make_3b1b_background(self)
        chrome = Chrome(self, "Rate of Change", len(steps) + 1, subtitle="HOW FAST IT CHANGES")
        self._narrate_intro(chrome, f"Let's find the derivative of {to_string(orig_node)} and see how the engine computes it.")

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
        f_label = fit(safe_mathtex(rf"f(x) = {ml_to_latex(orig_node)}", font_size=28, color=B3_BLUE), 3.1, 0.55)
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

        dx_lbl = safe_mathtex(r"dx", font_size=23, color=B3_TEAL)
        df_lbl = safe_mathtex(r"df", font_size=23, color=B3_RED)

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
        x_lbl = safe_mathtex(r"x =", font_size=28, color=B3_DIM)
        x_num = always_redraw(lambda: T(f"{x_t.get_value():.2f}", font_size=24, color=B3_WHITE).next_to(x_lbl, RIGHT, buff=0.14))
        x_row = VGroup(x_lbl, T("0.00", font_size=24, color=B3_WHITE).set_opacity(0)).arrange(RIGHT, buff=0.14)

        slope_lbl = safe_mathtex(r"\text{slope} =", font_size=30, color=B3_YELLOW)
        slope_num = always_redraw(lambda: T(f"{slope(x_t.get_value()):.2f}", font_size=26, color=B3_YELLOW, weight=BOLD).next_to(slope_lbl, RIGHT, buff=0.14))
        slope_row = VGroup(slope_lbl, T("0.00", font_size=26, color=B3_YELLOW).set_opacity(0)).arrange(RIGHT, buff=0.14)

        hud_content = VGroup(x_row, slope_row).arrange(RIGHT, buff=0.55)
        hud_card = make_card(hud_content, accent_color=B3_YELLOW, pad_x=0.38, pad_y=0.22, min_w=PANEL_W)
        hud_card.move_to([PANEL_X, 2.05, 0])
        hud_card.add(x_num, slope_num)

        cap = make_3b1b_annotation(
            r"At each point, the derivative is the slope of the tangent line: $\dfrac{df}{dx}$", color=B3_YELLOW)
        self.play(
            *chrome.step(0), FadeIn(cap, shift=UP * 0.1), Create(drop_line), Create(tangent),
            FadeIn(pt_dot), Create(dx_line), Create(df_line), FadeIn(dx_lbl), FadeIn(df_lbl),
            FadeIn(hud_card, shift=LEFT * 0.15), run_time=1.3,
        )
        self._narrate_wait(
            f"First, let's see what the derivative of {to_string(orig_node)} means visually. "
            "At every x, the derivative measures the slope of the tangent line, df divided by dx.",
            min_wait=1.2,
        )

        for target, rt in ((-1.5, 1.5), (2.2, 2.2), (1.0, 1.0)):
            self.play(x_t.animate.set_value(target), run_time=rt, rate_func=smooth)

        # Engine strategy bridge before symbolic steps
        strat_lbl = rule_badge("HOW THE ENGINE SOLVES IT", B3_TEAL)
        strat_body = rich_text(
            "The engine parses f(x) into an expression tree, differentiates each term using calculus rules, and combines them.",
            color=B3_WHITE, font_size=21, width_chars=38,
        )
        fit(strat_body, PANEL_W - 0.7, 1.45)
        strat_card = make_card(VGroup(strat_lbl, strat_body).arrange(DOWN, buff=0.22),
                               accent_color=B3_TEAL, pad_x=0.38, pad_y=0.28, min_w=PANEL_W, min_h=1.75)
        strat_card.move_to([PANEL_X, -0.25, 0])
        strat_cap = make_3b1b_annotation(
            "The symbolic engine breaks f(x) into smaller pieces, differentiates each branch, and simplifies.",
            color=B3_TEAL,
        )
        self.play(*swap(cap, strat_cap), FadeIn(strat_card, shift=UP * 0.15), run_time=0.7)
        self._narrate_wait(
            "Now here is how the core engine reaches the symbolic derivative. "
            "It parses the expression into an AST tree, applies differentiation rules to each branch from the inside out, and simplifies.",
            min_wait=1.5,
        )

        # ── symbolic steps in a framed card in the right panel ───────────────
        panel_cur, cap_cur = strat_card, strat_cap
        for i, step in enumerate(steps):
            rule = detect_rule(step.description)
            color = RULE_COLORS.get(rule, B3_GOLD) if rule else B3_GOLD
            eq = build_step_mobject(step, color)
            fit(eq, PANEL_W - 0.8, 1.45)
            inner_parts = [rule_badge(rule, color), eq] if rule else [eq]
            inner = VGroup(*inner_parts).arrange(DOWN, buff=0.28)
            card = make_card(inner, accent_color=color, pad_x=0.4, pad_y=0.3, min_w=PANEL_W, min_h=1.75)
            card.move_to([PANEL_X, -0.25, 0])

            new_cap = make_3b1b_annotation(plain_label(step.description), color=color)
            anims = chrome.step(i + 1) + swap(cap_cur, new_cap)
            anims += swap(panel_cur, card) if panel_cur is not None else [FadeIn(card, shift=UP * 0.15)]
            self.play(*anims, run_time=0.6)

            step_spoken = step.description
            if rule == "Power Rule":
                step_spoken = f"{step.description}. Using the Power Rule, bring the exponent down in front and subtract 1 from the power."
            elif rule == "Product Rule":
                step_spoken = f"{step.description}. Using the Product Rule, take first times derivative of second, plus second times derivative of first."
            elif rule == "Sum Rule":
                step_spoken = f"{step.description}. Using the Sum Rule, add the derivatives of each term together."
            elif rule == "Chain Rule":
                step_spoken = f"{step.description}. Using the Chain Rule, differentiate the outside function and multiply by the derivative of the inside."

            if rule:
                why_box = SurroundingRectangle(eq, color=color, buff=0.14, corner_radius=0.1, stroke_width=2.2)
                self.play(Create(why_box), run_time=0.35)
                self._narrate_wait(step_spoken, min_wait=1.8)
                self.play(FadeOut(why_box), run_time=0.25)
            else:
                self._narrate_wait(step_spoken, min_wait=1.4)
            panel_cur, cap_cur = card, new_cap

        # ── reveal f'(x) and let a glowing dot ride on it ────────────────────
        curve_fp_raw = safe_plot(axes, dfunc, (-3.0, 3.0), B3_YELLOW, 3.6, y_clip=clip)
        curve_fp = add_curve_glow(curve_fp_raw, B3_YELLOW)
        fp_label = fit(safe_mathtex(rf"f'(x) = {ml_to_latex(soln_node)}", font_size=28, color=B3_YELLOW), 3.1, 0.55)
        fp_label.move_to([0, 2.65, 0]).align_to(axes, RIGHT)
        final_cap = make_3b1b_annotation(
            r"Plotting the slope at every $x$ traces out the engine's final answer: $f'(x)$.", color=B3_GREEN)

        def make_rider():
            x = x_t.get_value()
            y = _safe_eval(dfunc, x)
            halo = Dot(axes.c2p(x, y), radius=0.14, color=B3_YELLOW, fill_opacity=0.28)
            core = Dot(axes.c2p(x, y), radius=0.07, color=B3_YELLOW)
            g = VGroup(halo, core)
            return g if y_min <= y <= y_max else g.set_opacity(0)

        rider = always_redraw(make_rider)
        self.play(Create(curve_fp), FadeIn(fp_label, shift=DOWN * 0.1), *swap(cap_cur, final_cap), run_time=1.4)
        self.add(rider)
        self._narrate_wait(
            f"Combining all simplified branches, the engine reaches the final derivative: f prime of x equals {to_string(soln_node)}.",
            min_wait=1.6,
        )
        for target, rt in ((-1.8, 1.5), (2.2, 2.0)):
            self.play(x_t.animate.set_value(target), run_time=rt, rate_func=smooth)
        self._narrate_outro(
            chrome,
            focus=panel_cur,
            label="f′(x)",
            outro_text=f"Derivative complete. f prime of x equals {to_string(soln_node)}.",
        )

    # ══════════════════════════════════════════════════════════════════════════
    # INTEGRAL
    # ══════════════════════════════════════════════════════════════════════════

    def render_integral_3b1b(self, input_str: str):
        """Riemann rectangles -> thinner rectangles -> exact area, then framed symbolic steps."""
        a, b, has_explicit_bounds = 0.0, 2.0, False
        try:
            clean_expr = input_str.strip()
            if clean_expr.lower().startswith('integrate(') and clean_expr.endswith(')'):
                clean_expr = clean_expr[10:-1].strip()
            m_b = re.search(r"\s+from\s+([-+]?\d*\.?\d+)\s+to\s+([-+]?\d*\.?\d+)", clean_expr, re.I)
            if m_b:
                a, b = float(m_b.group(1)), float(m_b.group(2))
                has_explicit_bounds = True
                clean_expr = clean_expr[:m_b.start()].strip()
            elif clean_expr.count(",") >= 2:
                parts = [p.strip() for p in clean_expr.split(",")]
                try:
                    a, b = float(parts[-2]), float(parts[-1])
                    has_explicit_bounds = True
                    clean_expr = ",".join(parts[:-2]).strip()
                except Exception:
                    pass
            if b <= a:
                a, b = 0.0, 2.0
            node = parse_expr(clean_expr)
            soln_node, steps = integral.integrate_node(node)
            steps = filter_derivative_steps(steps) if steps else []
        except Exception:
            _log_error("integral parse")
            return

        make_3b1b_background(self)
        chrome = Chrome(self, "Adding Up Area", 4 + len(steps), subtitle="HOW THE ENGINE INTEGRATES")
        self._narrate_intro(chrome, f"Let's see how the engine integrates {to_string(node)}.")

        x_lo = min(-1.0, a - 0.8)
        x_hi = max(3.2, b + 0.8)
        func = node_to_function(node)
        F = node_to_function(soln_node)
        y_lo, y_hi = _auto_y_range(func, x_lo, x_hi)
        axes, y_min, y_max = build_axes(x_lo, x_hi, y_lo, y_hi, x_length=6.2)
        axes.move_to(AXES_CENTER)
        clip = (y_min, y_max)

        curve_raw = safe_plot(axes, func, (x_lo + 0.1, x_hi), B3_BLUE, 3.6, y_clip=clip)
        curve = add_curve_glow(curve_raw, B3_BLUE)
        f_label = fit(safe_mathtex(rf"f(x) = {ml_to_latex(node)}", font_size=28, color=B3_BLUE), 5.4, 0.55)
        f_label.move_to([0, 2.65, 0]).align_to(axes, LEFT)
        self.play(Create(axes), run_time=0.8)
        self.play(Create(curve), FadeIn(f_label, shift=DOWN * 0.1), run_time=1.1)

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
            eq = fit(safe_mathtex(eq_tex, font_size=34, color=B3_WHITE), PANEL_W - 0.8, 1.1)
            inner = VGroup(badge, eq).arrange(DOWN, buff=0.28)
            return make_card(inner, accent_color=color, pad_x=0.4, pad_y=0.3, min_w=PANEL_W).move_to([PANEL_X, 0.35, 0])

        brace = BraceBetweenPoints(axes.c2p(a, 0), axes.c2p(b, 0), DOWN, buff=0.35, color=B3_TEAL)
        interval_txt = rf"[{_fmt_num(a)},\,{_fmt_num(b)}]"
        brace_lbl = safe_mathtex(interval_txt, font_size=24, color=B3_TEAL).next_to(brace, DOWN, buff=0.08)

        # phase 1
        step_big = max((b - a) / 4.0, 0.25)
        rects1, s1 = rectangles(step_big, B3_TEAL, 0.55)
        card1 = sum_card("Coarse Rectangles", rf"\sum f(x_i)\,\Delta x \approx {s1:.3f}", B3_TEAL)
        cap1 = make_3b1b_annotation(r"Approximate the area under $f(x)$ with rectangles: $\sum f(x_i)\,\Delta x$", color=B3_TEAL)
        self.play(
            *chrome.step(0), Create(rects1), Create(bound_a), Create(bound_b), FadeIn(dot_a), FadeIn(dot_b),
            FadeIn(brace), FadeIn(brace_lbl), FadeIn(cap1, shift=UP * 0.1), FadeIn(card1, shift=LEFT * 0.15),
            run_time=1.3,
        )
        self._narrate_wait(
            f"First, picture integration as adding up the area under f of x across the interval {_fmt_num(a)} to {_fmt_num(b)} using rectangles.",
            min_wait=1.5,
        )

        # phase 2
        step_fine = max((b - a) / 20.0, 0.05)
        rects2, s2 = rectangles(step_fine, B3_GREEN, 0.6)
        card2 = sum_card("Thinner Rectangles", rf"\sum f(x_i)\,\Delta x \approx {s2:.3f}", B3_GREEN)
        cap2 = make_3b1b_annotation(r"Thinner rectangles: as $\Delta x \to 0$ the sum approaches the exact area.",
                                    color=B3_GREEN)
        self.play(*chrome.step(1), *swap(rects1, rects2), *swap(card1, card2), *swap(cap1, cap2), run_time=1.0)
        self._narrate_wait(
            "As the rectangles get thinner, the error shrinks and the sum approaches the true curved area.",
            min_wait=1.5,
        )

        # phase 3
        area = area_shape()
        try:
            exact = F(b) - F(a)
            res_tex = rf"\int_{{{_fmt_num(a)}}}^{{{_fmt_num(b)}}} f(x)\,dx = {exact:.3f}"
        except Exception:
            res_tex = rf"\int_{{{_fmt_num(a)}}}^{{{_fmt_num(b)}}} f(x)\,dx"
        card3 = sum_card("Exact Limit (Δx → 0)" if has_explicit_bounds else "Preview Area [0, 2]", res_tex, B3_YELLOW)
        cap3 = make_3b1b_annotation(
            r"In the limit, the sum becomes the integral $\int f(x)\,dx$. Now let's see how the engine solves it.",
            color=B3_YELLOW,
        )
        self.play(*chrome.step(2), *swap(rects2, area), *swap(card2, card3), *swap(cap2, cap3), run_time=1.0)
        self._narrate_wait(
            "To compute the exact formula symbolically, the engine inspects the expression tree and reverses differentiation rules term by term.",
            min_wait=1.6,
        )

        # symbolic steps
        panel_cur, cap_cur = card3, cap3
        for i, step in enumerate(steps):
            rule = detect_rule(step.description)
            color = RULE_COLORS.get(rule, B3_GREEN) if rule else B3_GREEN
            eq = fit(build_step_mobject(step, color), PANEL_W - 0.8, 1.4)
            inner_parts = [rule_badge(rule, color), eq] if rule else [eq]
            card = make_card(VGroup(*inner_parts).arrange(DOWN, buff=0.25),
                             accent_color=color, pad_x=0.4, pad_y=0.3, min_w=PANEL_W).move_to([PANEL_X, 0.2, 0])
            new_cap = make_3b1b_annotation(plain_label(step.description), color=color)
            self.play(*chrome.step(3 + i), *swap(panel_cur, card), *swap(cap_cur, new_cap), run_time=0.8)
            self._narrate_wait(f"Engine step {i + 1}: {step.description}.", min_wait=1.5)
            panel_cur, cap_cur = card, new_cap

        final_txt = to_string(soln_node)
        final_card = sum_card("Final Antiderivative", rf"F(x) = {ml_to_latex(soln_node)} + C", B3_GREEN)
        final_cap = make_3b1b_annotation(rf"Engine reached the result: $F(x) = {ml_to_latex(soln_node)} + C$.", color=B3_GREEN)
        self.play(*chrome.step(3 + len(steps)), *swap(panel_cur, final_card), *swap(cap_cur, final_cap), run_time=0.8)
        self._narrate_wait(f"Putting all integrated terms together, the engine reaches {final_txt} plus C.", min_wait=1.5)
        self._narrate_outro(
            chrome,
            focus=final_card,
            label="Result",
            outro_text=f"Integration complete and verified. Final result: {final_txt} plus C.",
        )

    # ══════════════════════════════════════════════════════════════════════════
    # LINEAR ALGEBRA
    # ══════════════════════════════════════════════════════════════════════════

    def render_linear_algebra_3b1b(self, input_str: str):
        """
        Dispatches matrix/linear algebra queries through the actual core engine
        (eigenvalues, inverse, linear system, Cramer, RREF, determinant), showing
        2x2 geometric intuition when applicable and walking through how the engine
        reaches the final result step-by-step.
        """
        low = (input_str or "").lower()
        matrices = re.findall(r'\[\[.*?\]\]|\[.*?\]', input_str)
        parsed_mats = []
        for m_str in matrices:
            try:
                val = ast.literal_eval(m_str)
                if isinstance(val, list) and val:
                    parsed_mats.append(val)
            except Exception:
                pass

        # Run the actual core linear algebra / eigenvalue engine to get real steps!
        engine_steps = []
        engine_title = "Matrix Engine"
        strategy_note = ""
        final_res_str = ""
        try:
            if parsed_mats and isinstance(parsed_mats[0][0], list):
                mat = parsed_mats[0]
                if "eigen" in low or "char" in low:
                    eq_node, engine_steps = eigen_mod.eigenvalue(mat)
                    engine_title = "Eigenvalues & Characteristic Polynomial"
                    strategy_note = (
                        "The engine subtracts lambda from the diagonal (A - lambda I), expands its determinant "
                        "into the characteristic polynomial, and sets it to zero to find eigenvalues."
                    )
                    final_res_str = to_string(eq_node)
                elif "inv" in low:
                    inv_mat, engine_steps = solvers.inverse(mat)
                    engine_title = "Matrix Inverse (Gauss-Jordan)"
                    strategy_note = (
                        "The engine augments [A | I] and applies row swaps, scaling, and elimination "
                        "until the left half becomes the identity matrix I, leaving A^-1 on the right."
                    )
                    final_res_str = str(inv_mat)
                elif "cramer" in low or "cremer" in low:
                    A = [row[:-1] for row in mat] if len(mat[0]) == len(mat) + 1 else mat
                    b = [row[-1] for row in mat] if len(mat[0]) == len(mat) + 1 else (parsed_mats[1] if len(parsed_mats) > 1 else [0] * len(mat))
                    sol, engine_steps = solvers.cremer(A, b)
                    engine_title = "Cramer's Rule"
                    strategy_note = (
                        "The engine computes det(A), then replaces each column with vector b one at a time "
                        "and divides each sub-determinant by det(A)."
                    )
                    final_res_str = str(sol)
                elif "solve" in low or len(parsed_mats) >= 2 or (len(mat) > 0 and len(mat[0]) == len(mat) + 1):
                    if len(parsed_mats) >= 2 and not isinstance(parsed_mats[1][0], list):
                        A, b = mat, parsed_mats[1]
                    elif len(mat[0]) == len(mat) + 1:
                        A = [row[:-1] for row in mat]
                        b = [row[-1] for row in mat]
                    else:
                        A, b = mat, [0] * len(mat)
                    sol, engine_steps = solvers.solve_linear_system(A, b)
                    engine_title = "Gaussian Elimination (Linear System)"
                    strategy_note = (
                        "The engine forms the augmented matrix [A | b], selects pivots to eliminate entries below, "
                        "and runs back-substitution to solve every unknown."
                    )
                    final_res_str = str(sol)
                elif "det" in low:
                    det_v, engine_steps = solvers.determinant(mat)
                    engine_title = "Matrix Determinant"
                    strategy_note = (
                        "The engine uses partial-pivot Gaussian elimination to turn A into upper-triangular form "
                        "and multiplies the diagonal pivots (accounting for row swaps)."
                    )
                    final_res_str = f"det(A) = {det_v}"
                elif "rref" in low or len(mat) > 2 or len(mat[0]) > 2:
                    rref_m, engine_steps = solvers.reduced_row_echelon(mat)
                    engine_title = "Reduced Row Echelon Form (RREF)"
                    strategy_note = (
                        "The engine scales each pivot row to 1 and eliminates all entries above and below every pivot."
                    )
                    final_res_str = str(rref_m)
        except Exception as e:
            _log_error(f"linear algebra engine dispatch: {e}")

        # If this is an explicit operation (eigen, inv, solve, cramer, rref) or non-2x2,
        # render the actual core engine step-by-step derivation directly!
        is_2x2 = bool(parsed_mats and isinstance(parsed_mats[0][0], list) and len(parsed_mats[0]) == 2 and len(parsed_mats[0][0]) == 2)
        if engine_steps and (not is_2x2 or any(k in low for k in ("eigen", "char", "inv", "solve", "cramer", "cremer", "rref"))):
            self.render_math_steps(engine_steps, engine_title, strategy_note=strategy_note, final_result=final_res_str)
            return

        make_3b1b_background(self)

        a, b, c, d = 1.5, 0.5, 0.5, 1.2
        if is_2x2:
            raw = parsed_mats[0]
            a, b, c, d = float(raw[0][0]), float(raw[0][1]), float(raw[1][0]), float(raw[1][1])
        det_val = a * d - b * c
        M = [[a, b], [c, d]]

        chrome = Chrome(self, "How Space Stretches", 4, subtitle="STRETCHING SPACE")
        self._narrate_intro(chrome, "Let's see how a 2 by 2 matrix transforms space and how the engine computes its determinant.")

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
        i_lbl = safe_mathtex(r"\hat{\imath}", font_size=30, color=B3_GREEN).next_to(plane.c2p(1, 0), DR, buff=0.08)
        j_lbl = safe_mathtex(r"\hat{\jmath}", font_size=30, color=B3_RED).next_to(plane.c2p(0, 1), UL, buff=0.08)

        unit_sq = Polygon(plane.c2p(0, 0), plane.c2p(1, 0), plane.c2p(1, 1), plane.c2p(0, 1),
                          fill_color=B3_YELLOW, fill_opacity=0.35, stroke_color=B3_YELLOW, stroke_width=2.2)
        ghost_sq = DashedVMobject(
            Polygon(plane.c2p(0, 0), plane.c2p(1, 0), plane.c2p(1, 1), plane.c2p(0, 1),
                    stroke_color=B3_DIM, stroke_width=1.5, fill_opacity=0),
            num_dashes=20,
        )

        mat_entries = [[_fmt_num(a), _fmt_num(b)], [_fmt_num(c), _fmt_num(d)]]
        try:
            mat_mob = Matrix(mat_entries, h_buff=1.2, v_buff=0.9)
        except Exception:
            mat_mob = Matrix(mat_entries, h_buff=1.1, v_buff=0.8, element_to_mobject=lambda s: T(str(s), font_size=28))
        mat_mob.get_columns()[0].set_color(B3_GREEN)
        mat_mob.get_columns()[1].set_color(B3_RED)
        mat_lbl = safe_mathtex("A =", font_size=44, color=B3_WHITE)
        mat_inner = VGroup(mat_lbl, mat_mob).arrange(RIGHT, buff=0.3).scale(0.9)
        mat_card = make_card(mat_inner, accent_color=B3_BLUE, pad_x=0.45, pad_y=0.3, min_w=PANEL_W)
        mat_card.move_to([PANEL_X, 1.35, 0]).set_z_index(10)

        # step 1: the basis
        cap1 = make_3b1b_annotation(
            r"The plane is built from two basis vectors: $\hat{\imath}$ (green) and $\hat{\jmath}$ (red). "
            r"The unit square has area 1.", color=B3_BLUE)
        self.play(*chrome.step(0), FadeIn(ghost), FadeIn(plane), run_time=0.9)
        self.play(
            Create(ghost_sq), Create(unit_sq),
            GrowArrow(i_vec) if isinstance(i_vec, Arrow) else FadeIn(i_vec),
            GrowArrow(j_vec) if isinstance(j_vec, Arrow) else FadeIn(j_vec),
            FadeIn(i_lbl), FadeIn(j_lbl), FadeIn(cap1, shift=UP * 0.1), run_time=1.0,
        )
        self._narrate_wait(
            "Before calculating numbers, notice what a 2 by 2 matrix does geometrically. "
            "Space starts with two unit basis vectors forming a square of area 1.",
            min_wait=1.8,
        )

        # step 2: the matrix
        cap2 = make_3b1b_annotation(r"Each column of $A$ records where a basis vector will land.", color=B3_GREEN)
        self.play(*chrome.step(1), FadeIn(mat_card, shift=LEFT * 0.2), *swap(cap1, cap2), run_time=0.9)
        self.play(Indicate(mat_mob.get_columns()[0], color=B3_GREEN), Indicate(mat_mob.get_columns()[1], color=B3_RED),
                  run_time=0.9)
        self._narrate_wait(
            f"The columns of A tell the engine where those two vectors land: ({_fmt_num(a)}, {_fmt_num(c)}) and ({_fmt_num(b)}, {_fmt_num(d)}).",
            min_wait=1.4,
        )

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
            run_time=2.0, rate_func=smooth,
        )
        self._narrate_wait(
            "Warping the entire grid stretches the unit square into a parallelogram.",
            min_wait=1.4,
        )

        # step 4: determinant card
        det_eq = safe_mathtex(
            rf"\det(A) = ({_fmt_num(a)})({_fmt_num(d)}) - ({_fmt_num(b)})({_fmt_num(c)}) = {det_val:.2f}",
            font_size=32, color=B3_YELLOW)
        fit(det_eq, PANEL_W - 0.8, 0.85)
        area_badge = rule_badge(f"Area Scale × {abs(det_val):.2f}", B3_YELLOW)
        det_card = make_card(VGroup(area_badge, det_eq).arrange(DOWN, buff=0.25),
                             accent_color=B3_YELLOW, pad_x=0.4, pad_y=0.28, min_w=PANEL_W)
        det_card.next_to(mat_card, DOWN, buff=0.45).set_z_index(10)

        if abs(det_val) < 1e-9:
            msg = r"$\det(A)=0$: the plane collapses onto a line, so $A$ has no inverse."
            spoken_det = "The engine computes a d minus b c equals 0. The area collapses to zero, so the matrix has no inverse."
        elif det_val < 0:
            msg = (r"$\det(A)<0$: space is flipped (orientation reverses) and areas scale by "
                   rf"$|\det A| = {abs(det_val):.2f}$.")
            spoken_det = f"The engine computes a d minus b c equals {det_val:.2f}. Because it is negative, space flips and areas scale by {abs(det_val):.2f}."
        else:
            msg = rf"The unit square's area becomes $\det(A) = {det_val:.2f}$: areas scale by this factor."
            spoken_det = f"The engine computes a d minus b c equals {det_val:.2f}, so the matrix scales every area by {det_val:.2f}."
        cap4 = make_3b1b_annotation(msg, color=B3_YELLOW)
        self.play(*chrome.step(3), FadeIn(det_card, shift=UP * 0.15), *swap(cap3, cap4), run_time=0.9)
        self._narrate_wait(spoken_det, min_wait=1.8)
        self._narrate_outro(
            chrome,
            focus=det_card,
            label="Area Stretch",
            outro_text=f"Determinant verified: {det_val:.2f}.",
            exclude=list(masks),
        )

    # ══════════════════════════════════════════════════════════════════════════
    # STEP-BY-STEP DERIVATIONS
    # ══════════════════════════════════════════════════════════════════════════

    @staticmethod
    def _parse_balance_blocks(latex_str: str):
        """Parses simple linear equations like 'x + 3 = 7' or '2x = 4' into physical block lists."""
        s = re.sub(r"\\(?:left|right|quad|qquad|,)+", "", str(latex_str or ""))
        s = re.sub(r"\s+", "", s)
        if "=" not in s:
            return None
        lhs_s, rhs_s = s.split("=", 1)

        def _side_blocks(side: str):
            norm = side.replace("-", "+-")
            parts = [p for p in norm.split("+") if p]
            blocks = []
            for p in parts:
                if re.search(r"[a-zA-Z]", p):
                    lbl = p.replace("*", "")[:10]
                    blocks.append({"label": lbl, "weight": 2.2, "color": B3_GOLD})
                else:
                    try:
                        val = float(p)
                        blocks.append({"label": _fmt_num(val), "weight": max(1.0, min(abs(val) * 0.45, 3.2)), "color": B3_BLUE})
                    except Exception:
                        blocks.append({"label": _strip_tex(p)[:8], "weight": 1.6, "color": B3_BLUE})
            return blocks

        lhs_b = _side_blocks(lhs_s)
        rhs_b = _side_blocks(rhs_s)
        for b in rhs_b:
            if b["color"] == B3_BLUE:
                b["color"] = B3_GREEN
        return (lhs_b, rhs_b) if (lhs_b and rhs_b) else None

    def render_math_steps(self, steps, title_str, strategy_note: str = "", final_result: str = ""):
        """
        Beginner-friendly 4-part flow:
        1. The Question -> 2. Engine Strategy & Visual Intuition ->
        3. Linked Side-by-Side Steps (1 new idea per screen, slow down on Why) ->
        4. Clean Takeaway.
        """
        if not steps:
            return
        make_3b1b_background(self)
        n = len(steps)
        chrome = Chrome(self, plain_label(title_str), n, subtitle="HOW THE ENGINE SOLVES IT")
        self._narrate_intro(chrome, f"Let's walk through {plain_label(title_str)} step by step.")

        cur_vis, cur_card, cur_cap, last_card = None, None, None, None
        first_blocks = self._parse_balance_blocks(getattr(steps[0], "latex", "")) if steps[0].type != "matrix" else None

        # Phase 2: Concrete First + How the Engine Approaches the Problem
        if first_blocks is not None or strategy_note:
            anims_p2 = []
            if first_blocks is not None:
                vis0 = _build_balance_bars_visual(
                    first_blocks[0], first_blocks[1],
                    brace_label="Mystery value", pointer_target_idx=0,
                ).move_to([LEFT_STAGE_X if strategy_note else 0.0, 0.2, 0])
                anims_p2.append(FadeIn(vis0, shift=UP * 0.15))
                cur_vis = vis0
            if strategy_note:
                s_badge = rule_badge("ENGINE STRATEGY", B3_TEAL)
                s_txt = rich_text(strategy_note, color=B3_WHITE, font_size=21, width_chars=38 if first_blocks else 60)
                fit(s_txt, 5.1 if first_blocks else 9.6, 2.0)
                s_card = make_card(VGroup(s_badge, s_txt).arrange(DOWN, buff=0.24),
                                   accent_color=B3_TEAL, pad_x=0.42, pad_y=0.3, min_w=4.8 if first_blocks else 6.4)
                s_card.move_to([RIGHT_STAGE_X if first_blocks else 0.0, 0.2, 0])
                anims_p2.append(FadeIn(s_card, shift=UP * 0.15))
                cur_card = s_card
            cap0_txt = strategy_note or "First, picture the problem as balanced blocks—no formulas yet."
            cap0 = make_3b1b_annotation(_truncate(cap0_txt, 310), color=B3_TEAL)
            anims_p2.append(FadeIn(cap0, shift=UP * 0.1))
            self.play(*anims_p2, run_time=0.8)
            self._narrate_wait(
                strategy_note or "First, picture the problem as concrete balanced quantities before transforming the symbols.",
                min_wait=1.5,
            )
            cur_cap = cap0

        for i, step in enumerate(steps):
            rule = detect_rule(step.description)
            is_final = (i == n - 1)
            is_why = bool(rule) or any(w in step.description.lower() for w in ("both sides", "because", "why", "isolate", "balance", "substitute", "pivot", "eliminate", "discriminant", "factor"))
            color = B3_GREEN if is_final else (RULE_COLORS.get(rule, B3_BLUE) if rule else B3_BLUE)

            # Build right-side equation card (or centered if no concrete visual)
            eq = build_step_mobject(step, color)
            blocks = self._parse_balance_blocks(getattr(step, "latex", "")) if step.type != "matrix" else None
            has_split = blocks is not None or cur_vis is not None

            fit(eq, 5.2 if has_split else config.frame_width - 3.4, 1.9)
            parts = [eq]
            if rule and not is_final:
                parts.insert(0, rule_badge(rule, color))
            inner = VGroup(*parts).arrange(DOWN, buff=0.3)
            card = make_card(inner, accent_color=color, pad_x=0.5, pad_y=0.34, min_w=4.8 if has_split else 6.0)
            card.move_to([RIGHT_STAGE_X if has_split else 0.0, 0.2, 0])

            new_vis = None
            if blocks is not None:
                brace_txt = "Balanced!" if is_final else (plain_label(rule) if rule else "Same both sides")
                new_vis = _build_balance_bars_visual(
                    blocks[0], blocks[1],
                    brace_label=brace_txt if (is_why or is_final) else "",
                    pointer_target_idx=0,
                ).move_to([LEFT_STAGE_X, 0.2, 0])

            cap = make_3b1b_annotation(_truncate(plain_label(step.description), 310), color=color)

            # Update left visual and right equation simultaneously
            anims = chrome.step(i)
            anims += swap(cur_cap, cap) if cur_cap is not None else [FadeIn(cap, shift=UP * 0.1)]
            anims += swap(cur_card, card) if cur_card is not None else [FadeIn(card, shift=LEFT * 0.15)]
            if new_vis is not None:
                anims += swap(cur_vis, new_vis) if cur_vis is not None else [FadeIn(new_vis, shift=RIGHT * 0.15)]
                cur_vis = new_vis

            self.play(*anims, run_time=0.6 if not is_why else 0.75)

            if is_final:
                spoken = (
                    f"Finally, {step.description}. The engine reaches the result: {final_result}."
                    if final_result
                    else f"Finally, {step.description}."
                )
            elif i == 0:
                spoken = f"Step 1: {step.description}."
            else:
                spoken = f"Next, {step.description}."

            if is_why and not is_final:
                ptr = SurroundingRectangle(eq, color=B3_YELLOW, buff=0.14, corner_radius=0.12, stroke_width=2.4)
                self.play(Create(ptr), run_time=0.35)
                self._narrate_wait(spoken, min_wait=1.8)
                self.play(FadeOut(ptr), run_time=0.25)
            else:
                self._narrate_wait(spoken, min_wait=1.6 if is_final else 1.3)

            cur_card, cur_cap, last_card = card, cap, card

        # Phase 4: Clean Takeaway — clear side visual before final spotlight
        if cur_vis is not None:
            self.play(FadeOut(cur_vis), last_card.animate.move_to([0, 0.25, 0]), run_time=0.6)
        outro_msg = f"Solution complete. Final answer: {final_result}." if final_result else "Solution complete and verified."
        self._narrate_outro(chrome, focus=last_card, label="Final Answer", outro_text=outro_msg)

    # ══════════════════════════════════════════════════════════════════════════
    # GEOMETRY
    # ══════════════════════════════════════════════════════════════════════════

    def render_geometry(self, steps, title_str, final_result: str = ""):
        """Shapes with vertex/center dots, auto-fitted with one shared stage transform."""
        if not steps:
            return
        make_3b1b_background(self)
        chrome = Chrome(self, title_str, len(steps), subtitle="GEOMETRY • HOW THE ENGINE SOLVES IT")
        self._narrate_intro(chrome, f"Let's see how the geometry engine solves {plain_label(title_str)}.")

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
            cap = make_3b1b_annotation(_truncate(step.description, 310), color=B3_BLUE)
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
            self.play(*anims, run_time=1.0)
            spoken = step.description
            if i == len(steps) - 1 and final_result:
                spoken = f"{step.description}. Final geometric result: {final_result}."
            self._narrate_wait(spoken, min_wait=1.5)
            cur_cap = cap

        self._narrate_outro(
            chrome,
            focus=cur_mobs if cur_mobs is not None and len(cur_mobs) else None,
            label="Result",
            outro_text=f"Geometry solution complete. {final_result}" if final_result else "Geometry solution complete and verified.",
        )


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
    """
    Builds (group, caption, focus_mob, narr, why_target) for one scene dict.
    Supports the 4-part beginner layout:
      - 'center' layout for Question / Visual Intuition / Clean Takeaway
      - 'split' layout locking concrete picture LEFT and formula/code RIGHT
    """
    header_parts = []
    phase = plain_label(sc.get("phase_label", ""))
    if phase:
        header_parts.append(rule_badge(phase, B3_BLUE))
    title_txt = plain_label(sc.get("title", ""))
    if title_txt:
        header_parts.append(fit(T(title_txt, font_size=32, color=B3_WHITE, weight=BOLD), 11.0, 0.78))

    vt = sc.get("visual_type")
    vp = sc.get("visual_params") or {}
    visual_mob = None

    if vt == "balance_bars" and isinstance(vp, dict):
        try:
            visual_mob = _build_balance_bars_visual(
                lhs_blocks=vp.get("lhs_blocks", []),
                rhs_blocks=vp.get("rhs_blocks", []),
                brace_label=vp.get("brace_label", ""),
                pointer_target_idx=int(vp.get("pointer_target_idx", -1)),
            )
        except Exception as e:
            _log_error(f"Manim balance bars: {e}")

    elif vt == "array_bars" and isinstance(vp, dict):
        try:
            visual_mob = _build_array_bars_visual(
                items=vp.get("items", []),
                highlight_idx=int(vp.get("highlight_idx", 0)),
                second_idx=int(vp.get("second_idx", -1)),
                brace_label=vp.get("brace_label", ""),
            )
        except Exception as e:
            _log_error(f"Manim array bars: {e}")

    elif vt == "motion_track" and isinstance(vp, dict):
        try:
            visual_mob = _build_motion_track_visual(
                start_lbl=str(vp.get("start_lbl", "Start")),
                end_lbl=str(vp.get("end_lbl", "Goal")),
                arrow_label=str(vp.get("arrow_label", "Moving")),
                show_brace=str(vp.get("show_brace", "")),
            )
        except Exception as e:
            _log_error(f"Manim motion track: {e}")

    elif vt == "logic_gates" and isinstance(vp, dict):
        try:
            visual_mob = _build_logic_gates_visual(
                boxes=vp.get("boxes", []),
                conclusion_lbl=str(vp.get("conclusion_lbl", "")),
                brace_label=str(vp.get("brace_label", "")),
            )
        except Exception as e:
            _log_error(f"Manim logic gates: {e}")

    elif vt == "extremum_graph" and isinstance(vp, dict):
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
                x_length=5.6,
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
                coord_lbl = safe_mathtex(
                    rf"({_fmt_num(x_crit)},\,{_fmt_num(y_crit)})",
                    font_size=22, color=B3_RED,
                ).next_to(dot, DOWN if is_min else UP, buff=0.14)
                g_items.extend([drop, t_seg, halo, dot, coord_lbl])

            visual_mob = VGroup(*g_items)
        except Exception as e:
            _log_error(f"Manim extremum graph: {e}")

    elif vt == "truth_table" and isinstance(vp, dict):
        try:
            headers = [str(h) for h in vp.get("headers", [])]
            rows = vp.get("rows", [])[:5]
            if headers and rows:
                n_cols = len(headers)
                grid: List[List[Any]] = []
                hdr_row = []
                for h in headers:
                    h_wrapped = "\n".join(textwrap.wrap(h, width=18, break_long_words=False) or [h])
                    m = T(h_wrapped, font_size=16, color=B3_BLUE, weight=BOLD, line_spacing=1.08)
                    fit(m, 3.0, 0.72)
                    hdr_row.append(m)
                grid.append(hdr_row)
                for row in rows:
                    r_cells = []
                    for cell in row[:n_cols]:
                        c_str = str(cell)
                        c_col = B3_GREEN if c_str in ("T", "VALID") else (B3_RED if c_str.startswith(("F", "INVALID")) and len(c_str) < 28 else B3_WHITE)
                        c_wrapped = "\n".join(textwrap.wrap(c_str, width=22, break_long_words=False) or [c_str])
                        m = T(c_wrapped, font_size=16, color=c_col, line_spacing=1.08)
                        fit(m, 3.2, 0.68)
                        r_cells.append(m)
                    while len(r_cells) < n_cols:
                        r_cells.append(T(" ", font_size=16))
                    grid.append(r_cells)

                # Compute dynamic column widths and centers so columns never overlap
                col_widths = [max(row[c].width for row in grid) + 0.42 for c in range(n_cols)]
                col_x = []
                cur_x = 0.0
                for cw in col_widths:
                    col_x.append(cur_x + cw / 2.0)
                    cur_x += cw
                row_heights = [max(cell.height for cell in row) + 0.22 for row in grid]
                cur_y = 0.0
                table_rows = []
                for r_idx, row in enumerate(grid):
                    rh = row_heights[r_idx]
                    cy = cur_y - rh / 2.0
                    for c_idx, cell in enumerate(row):
                        cell.move_to([col_x[c_idx], cy, 0])
                    table_rows.append(VGroup(*row))
                    cur_y -= rh
                tbl = VGroup(*table_rows)
                fit(tbl, 5.5 if sc.get("layout") == "split" else 11.2, 2.95)
                visual_mob = make_card(tbl, accent_color=B3_BLUE, pad_x=0.38, pad_y=0.24)
        except Exception as e:
            _log_error(f"Manim truth table: {e}")

    elif vt == "geometry_pythagorean" and isinstance(vp, dict):
        try:
            a_v = float(vp.get("a") or 5.0)
            b_v = float(vp.get("b") or 12.0)
            c_v = float(vp.get("c") or math.hypot(a_v, b_v))
            unit_s = str(vp.get("unit") or "cm")
            stage = str(vp.get("stage") or "intro")
            asking_hyp = bool(vp.get("asking_for_hyp", False))

            # Normalize triangle display dimensions while preserving visual aspect ratio
            max_leg = max(a_v, b_v, 1e-3)
            h_draw = max(1.05, min(2.2, (a_v / max_leg) * 2.1))
            w_draw = max(1.25, min(3.4, (b_v / max_leg) * 3.1))

            O = np.array([-w_draw / 2, -h_draw / 2, 0.0])
            A_pt = np.array([-w_draw / 2, h_draw / 2, 0.0])
            B_pt = np.array([w_draw / 2, -h_draw / 2, 0.0])

            tri = Polygon(O, A_pt, B_pt, color=B3_BLUE, stroke_width=3.5, fill_color=B3_BLUE, fill_opacity=0.16)
            sq_sz = 0.28
            right_ang = VGroup(
                Line(O + UP * sq_sz, O + UP * sq_sz + RIGHT * sq_sz, color=B3_YELLOW, stroke_width=2.2),
                Line(O + RIGHT * sq_sz, O + UP * sq_sz + RIGHT * sq_sz, color=B3_YELLOW, stroke_width=2.2),
            )
            a_lbl = T(f"a = {_fmt_num(a_v)} {unit_s}", font_size=19, color=B3_WHITE, weight=BOLD).next_to(Line(O, A_pt), LEFT, buff=0.18)
            b_text = f"b = ? {unit_s}" if (stage == "intro" and not asking_hyp) else f"b = {_fmt_num(b_v)} {unit_s}"
            b_lbl = T(b_text, font_size=19, color=B3_GREEN if stage in ("solved", "conclusion") else B3_WHITE, weight=BOLD).next_to(Line(O, B_pt), DOWN, buff=0.18)
            c_text = f"c = ? {unit_s}" if (stage == "intro" and asking_hyp) else f"c = {_fmt_num(c_v)} {unit_s}"
            c_lbl = T(c_text, font_size=19, color=B3_RED if not asking_hyp else B3_GOLD, weight=BOLD).next_to(Line(A_pt, B_pt).get_center(), UR, buff=0.14)

            diag_items = [tri, right_ang, a_lbl, b_lbl, c_lbl]
            if stage in ("solved", "conclusion") and vp.get("area"):
                area_badge = T(f"Area = {_fmt_num(float(vp['area']))} {unit_s}²", font_size=18, color=B3_GOLD, weight=BOLD)
                area_badge.move_to(tri.get_center() + DOWN * 0.2 + LEFT * 0.15)
                diag_items.append(area_badge)
            diag = VGroup(*diag_items)
            fit(diag, 5.2, 2.75)
            visual_mob = make_card(diag, accent_color=B3_BLUE, pad_x=0.35, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim geometry_pythagorean: {e}")

    elif vt == "geometry_rectangle" and isinstance(vp, dict):
        try:
            l_v = float(vp.get("length") or 15.0)
            w_v = float(vp.get("width") or 12.0)
            area_v = float(vp.get("area") or l_v * w_v)
            perim_v = float(vp.get("perimeter") or 2 * (l_v + w_v))
            unit_s = str(vp.get("unit") or "m")

            ratio = max(0.45, min(2.2, l_v / max(w_v, 1e-3)))
            rect_h = 1.9
            rect_w = min(3.8, rect_h * ratio)
            rect = Rectangle(width=rect_w, height=rect_h, color=B3_GREEN, stroke_width=3.5, fill_color=B3_GREEN, fill_opacity=0.14)
            l_lbl = T(f"l = {_fmt_num(l_v)} {unit_s}", font_size=19, color=B3_BLUE, weight=BOLD).next_to(rect, UP, buff=0.16)
            w_lbl = T(f"w = {_fmt_num(w_v)} {unit_s}", font_size=19, color=B3_BLUE, weight=BOLD).next_to(rect, RIGHT, buff=0.18)
            center_lbl = VGroup(
                T(f"Area = {_fmt_num(area_v)} {unit_s}²", font_size=18, color=B3_GOLD, weight=BOLD),
                T(f"P = {_fmt_num(perim_v)} {unit_s}", font_size=15, color=B3_DIM),
            ).arrange(DOWN, buff=0.08).move_to(rect.get_center())
            diag = VGroup(rect, l_lbl, w_lbl, center_lbl)
            fit(diag, 5.2, 2.75)
            visual_mob = make_card(diag, accent_color=B3_GREEN, pad_x=0.35, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim geometry_rectangle: {e}")

    elif vt in ("motion_race", "motion_convergence") and isinstance(vp, dict):
        try:
            a1 = str(vp.get("actor1") or "Vehicle A")[:14]
            a2 = str(vp.get("actor2") or "Vehicle B")[:14]
            v1 = float(vp.get("speed1") or 60.0)
            v2 = float(vp.get("speed2") or 90.0)
            su = str(vp.get("speed_unit") or "mph")
            du = str(vp.get("distance_unit") or "miles")
            tu = str(vp.get("time_unit") or "hours")
            meet_t = float(vp.get("meet_time") or 0.0)
            meet_d = float(vp.get("meet_distance") or vp.get("total_distance") or 0.0)

            track = Line(LEFT * 2.4, RIGHT * 2.4, color=B3_DIM, stroke_width=4)
            start_dot = Dot(LEFT * 2.4, color=B3_WHITE, radius=0.07)
            end_dot = Dot(RIGHT * 2.4, color=B3_GREEN, radius=0.09)

            if vt == "motion_convergence":
                b1 = make_card(T(f"{a1}\n{_fmt_num(v1)} {su} →", font_size=15, color=B3_BLUE, weight=BOLD), accent_color=B3_BLUE, pad_x=0.2, pad_y=0.12).move_to([-1.6, 0.72, 0])
                b2 = make_card(T(f"{a2}\n← {_fmt_num(v2)} {su}", font_size=15, color=B3_GOLD, weight=BOLD), accent_color=B3_GOLD, pad_x=0.2, pad_y=0.12).move_to([1.6, 0.72, 0])
                arr1 = Arrow(LEFT * 2.1 + UP * 0.1, LEFT * 0.2 + UP * 0.1, color=B3_BLUE, buff=0, stroke_width=3)
                arr2 = Arrow(RIGHT * 2.1 + UP * 0.1, RIGHT * 0.2 + UP * 0.1, color=B3_GOLD, buff=0, stroke_width=3)
                foot = T(f"Separation: {_fmt_num(meet_d)} {du}  |  Meet: t = {_fmt_num(meet_t)} {tu}", font_size=16, color=B3_GREEN, weight=BOLD).next_to(track, DOWN, buff=0.32)
                diag = VGroup(track, start_dot, end_dot, arr1, arr2, b1, b2, foot)
            else:
                b1 = make_card(T(f"{a1}: {_fmt_num(v1)} {su}", font_size=15, color=B3_GOLD, weight=BOLD), accent_color=B3_GOLD, pad_x=0.2, pad_y=0.1).move_to([-0.5, 0.85, 0])
                b2 = make_card(T(f"{a2}: {_fmt_num(v2)} {su}", font_size=15, color=B3_BLUE, weight=BOLD), accent_color=B3_BLUE, pad_x=0.2, pad_y=0.1).move_to([-1.2, 0.22, 0])
                arr1 = Arrow(LEFT * 2.2 + DOWN * 0.08, RIGHT * 2.1 + DOWN * 0.08, color=B3_GOLD, buff=0, stroke_width=3)
                foot = T(f"Catch-Up: t = {_fmt_num(meet_t)} {tu}  |  d = {_fmt_num(meet_d)} {du}", font_size=16, color=B3_GREEN, weight=BOLD).next_to(track, DOWN, buff=0.35)
                diag = VGroup(track, start_dot, end_dot, arr1, b1, b2, foot)
            fit(diag, 5.2, 2.75)
            visual_mob = make_card(diag, accent_color=B3_BLUE, pad_x=0.32, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim motion visual: {e}")

    elif vt == "work_rate" and isinstance(vp, dict):
        try:
            t1 = float(vp.get("t1") or 4.0)
            t2 = float(vp.get("t2") or 6.0)
            tc = float(vp.get("t_comb") or (t1 * t2) / max(t1 + t2, 1e-6))
            unit_s = str(vp.get("unit") or "hours")
            tank = Rectangle(width=2.2, height=1.7, color=B3_BLUE, stroke_width=3.5)
            fill_frac = 0.85 if vp.get("solved") or vp.get("celebrate") else 0.45
            water = Rectangle(width=2.12, height=1.62 * fill_frac, color=B3_TEAL, fill_color=B3_TEAL, fill_opacity=0.45, stroke_width=0)
            water.align_to(tank, DOWN).shift(UP * 0.04)
            p1 = T(f"A: 1/{_fmt_num(t1)} per {unit_s[:-1] if unit_s.endswith('s') else unit_s}", font_size=16, color=B3_GOLD, weight=BOLD).next_to(tank, UL, buff=0.15)
            p2 = T(f"B: 1/{_fmt_num(t2)} per {unit_s[:-1] if unit_s.endswith('s') else unit_s}", font_size=16, color=B3_TEAL, weight=BOLD).next_to(tank, UR, buff=0.15)
            foot = T(f"Together: T = {_fmt_num(tc)} {unit_s}", font_size=18, color=B3_GREEN, weight=BOLD).next_to(tank, DOWN, buff=0.22)
            diag = VGroup(water, tank, p1, p2, foot)
            fit(diag, 5.2, 2.75)
            visual_mob = make_card(diag, accent_color=B3_TEAL, pad_x=0.32, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim work_rate: {e}")

    elif vt == "linear_balance" and isinstance(vp, dict):
        try:
            xv, yv = float(vp.get("x") or 0), float(vp.get("y") or 0)
            c1, c2 = float(vp.get("c1") or 0), float(vp.get("c2") or 0)
            tot_i, tot_c = vp.get("total_items", xv + yv), vp.get("total_cost", 0)
            cs = str(vp.get("currency_sym") or "$")
            left_box = make_card(T(f"Type 1: {_fmt_num(xv)}\n{cs}{_fmt_num(c1)} ea", font_size=16, color=B3_BLUE, weight=BOLD), accent_color=B3_BLUE, pad_x=0.25, pad_y=0.16)
            right_box = make_card(T(f"Type 2: {_fmt_num(yv)}\n{cs}{_fmt_num(c2)} ea", font_size=16, color=B3_GOLD, weight=BOLD), accent_color=B3_GOLD, pad_x=0.25, pad_y=0.16)
            row = VGroup(left_box, T("+", font_size=26, color=B3_WHITE, weight=BOLD), right_box).arrange(RIGHT, buff=0.28)
            foot = T(f"Total: {_fmt_num(float(tot_i))} items  |  Value: {cs}{_fmt_num(float(tot_c))}", font_size=17, color=B3_GREEN, weight=BOLD)
            diag = VGroup(row, foot).arrange(DOWN, buff=0.28)
            fit(diag, 5.2, 2.75)
            visual_mob = make_card(diag, accent_color=B3_BLUE, pad_x=0.32, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim linear_balance: {e}")

    elif vt == "mixture_beakers" and isinstance(vp, dict):
        try:
            c1, c2, cf = float(vp.get("c1") or 0), float(vp.get("c2") or 0), float(vp.get("c_final") or 0)
            v1, v2, vt_val = float(vp.get("v1") or 0), float(vp.get("v2") or 0), float(vp.get("v_total") or 0)
            u = str(vp.get("unit") or "L")
            b1 = make_card(T(f"{_fmt_num(c1)}%\n{_fmt_num(v1)} {u}", font_size=16, color=B3_BLUE, weight=BOLD), accent_color=B3_BLUE, pad_x=0.22, pad_y=0.16)
            b2 = make_card(T(f"{_fmt_num(c2)}%\n{_fmt_num(v2)} {u}", font_size=16, color=B3_GOLD, weight=BOLD), accent_color=B3_GOLD, pad_x=0.22, pad_y=0.16)
            bf = make_card(T(f"{_fmt_num(cf)}%\n{_fmt_num(vt_val)} {u}", font_size=16, color=B3_GREEN, weight=BOLD), accent_color=B3_GREEN, pad_x=0.22, pad_y=0.16)
            diag = VGroup(b1, T("+", font_size=24, color=B3_WHITE), b2, T("=", font_size=24, color=B3_WHITE), bf).arrange(RIGHT, buff=0.2)
            fit(diag, 5.2, 2.6)
            visual_mob = make_card(diag, accent_color=B3_TEAL, pad_x=0.3, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim mixture_beakers: {e}")

    elif vt == "age_timeline" and isinstance(vp, dict):
        try:
            p1, p2 = str(vp.get("person1") or "Person A"), str(vp.get("person2") or "Person B")
            a1, a2 = float(vp.get("age1") or 0), float(vp.get("age2") or 0)
            k_off = float(vp.get("offset_k") or 0)
            row1 = T(f"Now:  {p1} = {_fmt_num(a1)} yrs,  {p2} = {_fmt_num(a2)} yrs", font_size=18, color=B3_BLUE, weight=BOLD)
            row2 = T(f"In +{_fmt_num(k_off)} yrs:  {p1} = {_fmt_num(a1 + k_off)},  {p2} = {_fmt_num(a2 + k_off)}", font_size=18, color=B3_GREEN, weight=BOLD)
            diag = VGroup(row1, row2).arrange(DOWN, buff=0.3)
            fit(diag, 5.2, 2.5)
            visual_mob = make_card(diag, accent_color=B3_BLUE, pad_x=0.32, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim age_timeline: {e}")

    elif vt == "test_table" and isinstance(vp, dict):
        try:
            results = vp.get("results", [])[:5]
            passed_cnt = vp.get("passed_count", 0)
            total_cnt = vp.get("total_count", 0)
            lines = [T(f"Checks Passed: {passed_cnt} / {total_cnt}", font_size=22,
                       color=B3_GREEN if passed_cnt == total_cnt and total_cnt > 0 else B3_YELLOW, weight=BOLD)]
            for r in results:
                ok = bool(r.get("passed"))
                lbl = _truncate(str(r.get("label", "case")), 38)
                out_str = _truncate(str(r.get("actual")), 32)
                row_grp = VGroup(
                    T("PASS" if ok else "FAIL", font_size=17, color=B3_GREEN if ok else B3_RED, weight=BOLD),
                    T(f"{lbl}: -> {out_str}", font_size=17, color=B3_WHITE),
                ).arrange(RIGHT, buff=0.22)
                lines.append(row_grp)
            tbl = VGroup(*lines).arrange(DOWN, buff=0.16, aligned_edge=LEFT)
            fit(tbl, 5.4 if sc.get("layout") == "split" else 10.6, 2.8)
            visual_mob = make_card(tbl, accent_color=B3_GREEN if passed_cnt == total_cnt else B3_YELLOW, pad_x=0.4, pad_y=0.24)
        except Exception as e:
            _log_error(f"Manim test table: {e}")

    if visual_mob is None and isinstance(vp, dict) and vp.get("illustrations"):
        try:
            from engine.assets_dataset import get_illustration_dataset
            ds = get_illustration_dataset()
            illusts = vp.get("illustrations") or []
            svg_mobs = []
            for item in illusts[:2]:
                aid = item.get("id") if isinstance(item, dict) else str(item)
                asset = ds.get_asset(aid)
                if asset and asset.file_path and os.path.exists(asset.file_path):
                    m = SVGMobject(asset.file_path) if asset.file_path.lower().endswith(".svg") else ImageMobject(asset.file_path)
                    fit(m, 2.2, 2.0)
                    lbl = T(asset.name[:22], font_size=15, color=B3_DIM)
                    svg_mobs.append(VGroup(m, lbl).arrange(DOWN, buff=0.14))
            if svg_mobs:
                row = VGroup(*svg_mobs).arrange(RIGHT, buff=0.45)
                fit(row, 5.0, 2.65)
                visual_mob = make_card(row, accent_color=B3_BLUE, pad_x=0.35, pad_y=0.22)
        except Exception as e:
            _log_error(f"Manim dataset illustration: {e}")

    math_mob = None
    explicit_layout = sc.get("layout")
    latex_callout = sc.get("latex_callout")
    code_callout = sc.get("code_callout")
    text_callout = sc.get("text_callout")
    step_details = sc.get("step_details") or []
    is_split = (
        (explicit_layout == "split" and visual_mob is not None)
        or (explicit_layout is None and visual_mob is not None and bool(latex_callout or code_callout or text_callout or step_details))
    )
    callout_w = 5.4 if is_split else 9.8

    if step_details and isinstance(step_details, list) and len(step_details) > 0:
        step_mobs = []
        for sd in step_details[:4]:
            if isinstance(sd, dict) and sd.get("latex"):
                eq_line = safe_mathtex(str(sd["latex"]), color=B3_GOLD, scale=0.88)
                fit(eq_line, callout_w - 0.3, 0.55)
                if sd.get("rule"):
                    rule_lbl = T(plain_label(str(sd["rule"])), font_size=13, color=B3_DIM)
                    step_mobs.append(VGroup(eq_line, rule_lbl).arrange(DOWN, buff=0.05))
                else:
                    step_mobs.append(eq_line)
        if step_mobs:
            stack = VGroup(*step_mobs).arrange(DOWN, buff=0.18)
            fit(stack, callout_w, 2.75)
            math_mob = make_card(stack, accent_color=B3_GOLD, pad_x=0.4, pad_y=0.24)
    elif latex_callout:
        eq = safe_mathtex(latex_callout, color=B3_GOLD, scale=1.1)
        fit(eq, callout_w, 1.85)
        math_mob = make_card(eq, accent_color=B3_GOLD, pad_x=0.45, pad_y=0.26)
    elif code_callout:
        code_txt = Text(str(code_callout), font_size=16 if is_split else 17, color=B3_TEAL, font=MONO_FONT, line_spacing=1.15)
        fit(code_txt, callout_w + 0.4, 2.7)
        math_mob = make_card(code_txt, accent_color=B3_TEAL, pad_x=0.4, pad_y=0.24)
    elif text_callout:
        cleaned_tc = plain_label(str(text_callout))
        wrap_w = 42 if is_split else 62
        wrapped_lines = []
        for para in cleaned_tc.splitlines():
            p_str = para.strip()
            if not p_str:
                wrapped_lines.append("")
            else:
                wrapped_lines.extend(textwrap.wrap(p_str, width=wrap_w, break_long_words=False))
        wrapped = "\n".join(wrapped_lines) if wrapped_lines else " "
        txt_mob = T(wrapped, font_size=20 if is_split else 22, color=B3_GOLD, line_spacing=1.2)
        fit(txt_mob, callout_w, 2.75 if is_split else 3.05)
        math_mob = make_card(txt_mob, accent_color=B3_GOLD, pad_x=0.45, pad_y=0.26)

    if is_split and math_mob is not None:
        fit(visual_mob, 5.5, 2.85)
        fit(math_mob, 5.6, 2.85)
        visual_mob.move_to([LEFT_STAGE_X, -0.22, 0])
        math_mob.move_to([RIGHT_STAGE_X, -0.22, 0])
        group_items = []
        if header_parts:
            hdr = VGroup(*header_parts).arrange(DOWN, buff=0.16).move_to([0, 2.08, 0])
            fit(hdr, 11.4, 1.1)
            group_items.append(hdr)
        group_items.extend([visual_mob, math_mob])
        group = VGroup(*group_items)
    else:
        parts = list(header_parts)
        if visual_mob is not None:
            parts.append(visual_mob)
        if math_mob is not None:
            parts.append(math_mob)
        if not parts:
            parts.append(T(" "))
        group = VGroup(*parts).arrange(DOWN, buff=0.34).move_to([0, 0.18, 0])
        fit(group, 11.6, 4.45)

    narr = _truncate(plain_label(sc.get("narration", "")), 650)
    cap_txt = _truncate(plain_label(sc.get("caption") or sc.get("narration", "")), 320)
    cap = make_3b1b_annotation(cap_txt or " ", color=B3_BLUE)
    why_target = (math_mob or visual_mob) if sc.get("is_why_moment") else None
    return group, cap, (math_mob or visual_mob), narr, why_target


def _wp_wait_time(narr: str, scene_durations, idx: int, is_why: bool = False) -> float:
    base = max(scene_durations[idx] - 0.5, 2.0) if (scene_durations and idx < len(scene_durations)) else reading_time(narr, lo=2.0)
    return max(base, 2.0) if is_why else base


def _play_wp_scene_step(scene: Scene, chrome: Chrome, i: int, sc: dict,
                        cur_group, cur_cap, group, cap, narr: str, why_target, scene_durations,
                        cur_ptr=None):
    anims = chrome.step(i)
    anims += swap(cur_cap, cap) if cur_cap is not None else [FadeIn(cap, shift=UP * 0.1)]
    anims += swap(cur_group, group) if cur_group is not None else [FadeIn(group, shift=UP * 0.15)]
    if cur_ptr is not None:
        anims.append(FadeOut(cur_ptr))

    is_why = bool(sc.get("is_why_moment"))
    new_ptr = None
    if is_why and why_target is not None:
        scene.play(*anims, run_time=0.6)
        new_ptr = SurroundingRectangle(why_target, color=B3_YELLOW, buff=0.14, corner_radius=0.12, stroke_width=2.6)
        scene.play(Create(new_ptr), run_time=0.4)
        scene.wait(_wp_wait_time(narr, scene_durations, i, is_why=True))
    else:
        rt = 1.0 if scene_durations else (0.6 if sc.get("routine") else 0.85)
        scene.play(*anims, run_time=rt)
        scene.wait(_wp_wait_time(narr, scene_durations, i, is_why=False))
    return new_ptr


class WordProblemManimScene(Scene):

    def __init__(self, scenes_data, title_str, scene_durations=None, intro_extra=0.0, outro_hold=2.0, **kwargs):
        self.scenes_data = scenes_data
        self.title_str = title_str
        self.scene_durations = scene_durations
        self.intro_extra = float(intro_extra or 0.0)
        self.outro_hold = float(outro_hold or 2.0)
        super().__init__(**kwargs)

    def construct(self):
        if not self.scenes_data:
            _message_card(self, "Nothing to show", "No scenes were produced for this problem.")
            return

        make_3b1b_background(self)
        n = len(self.scenes_data)
        chrome = Chrome(self, self.title_str, n, subtitle="STEP-BY-STEP STORY")
        chrome.play_intro(extra_wait=self.intro_extra)

        cur_group, cur_cap, cur_ptr, last_math = None, None, None, None
        for i, sc in enumerate(self.scenes_data):
            group, cap, focus_mob, narr, why_target = _build_wp_scene_mobjects(sc)
            cur_ptr = _play_wp_scene_step(
                self, chrome, i, sc, cur_group, cur_cap, group, cap, narr, why_target,
                self.scene_durations, cur_ptr=cur_ptr,
            )
            cur_group, cur_cap = group, cap
            if focus_mob is not None:
                last_math = focus_mob

        if cur_ptr is not None:
            self.play(FadeOut(cur_ptr), run_time=0.2)
        chrome.outro(focus=last_math, label="Final Answer", hold=self.outro_hold)


class _WordProblemChunkScene(Scene):
    """Renders a single deterministic slice ('intro', 'step', or 'outro') for parallel assembly."""

    def __init__(self, chunk_type: str, scenes_data, title_str: str,
                 scene_durations=None, step_idx: int = 0, intro_extra: float = 0.0, outro_hold: float = 2.0, **kwargs):
        self.chunk_type = chunk_type
        self.scenes_data = scenes_data
        self.title_str = title_str
        self.scene_durations = scene_durations
        self.step_idx = step_idx
        self.intro_extra = float(intro_extra or 0.0)
        self.outro_hold = float(outro_hold or 2.0)
        super().__init__(**kwargs)

    def construct(self):
        make_3b1b_background(self)
        n = len(self.scenes_data)
        chrome = Chrome(self, self.title_str, n, subtitle="STEP-BY-STEP STORY")

        if self.chunk_type == "intro":
            chrome.play_intro(extra_wait=self.intro_extra)
            return

        self.add(chrome.title, chrome._track, chrome._fill, chrome._head)

        if self.chunk_type == "step":
            i = self.step_idx
            prev_group = prev_cap = None
            if i > 0:
                chrome.set_step(i - 1)
                prev_group, prev_cap, _, _, _ = _build_wp_scene_mobjects(self.scenes_data[i - 1])
                self.add(prev_group, prev_cap)

            sc = self.scenes_data[i]
            group, cap, _, narr, why_target = _build_wp_scene_mobjects(sc)
            _play_wp_scene_step(self, chrome, i, sc, prev_group, prev_cap, group, cap, narr, why_target, self.scene_durations)
            return

        if self.chunk_type == "outro":
            chrome.set_step(n - 1)
            last_group, last_cap, last_math, _, _ = _build_wp_scene_mobjects(self.scenes_data[-1])
            self.add(last_group, last_cap)
            chrome.outro(focus=last_math, label="Final Answer", hold=self.outro_hold)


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
        intro_extra=task.get("intro_extra", 0.0),
        outro_hold=task.get("outro_hold", 2.0),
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
    temp_dir = tempfile.mkdtemp(prefix="manim_voice_")
    scene_durations = None
    master_audio_path = None
    srt_path = None

    bookend_timings = {}
    if add_voice and scenes_data:
        try:
            master_audio_path, srt_path, scene_durations = build_manim_voiceover_and_srt(
                scenes=scenes_data,
                title=title,
                temp_dir=temp_dir,
                bookend_out=bookend_timings,
            )
        except Exception as e:
            print(f"[video] Failed to generate voiceover: {e}", file=sys.stderr)

    intro_extra = max(0.0, bookend_timings.get("intro_delay", 2.9) - 2.9)
    outro_hold = max(2.0, bookend_timings.get("outro_dur", 3.85) - 1.85)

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
                "intro_extra": intro_extra,
                "outro_hold": outro_hold,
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
                    "intro_extra": intro_extra,
                    "outro_hold": outro_hold,
                    "quality": quality,
                    "chunk_dir": os.path.join(temp_dir, f"chunk_step_{idx}"),
                })
            tasks.append({
                "chunk_type": "outro",
                "scenes_data": scenes_data,
                "title": title,
                "scene_durations": scene_durations,
                "intro_extra": intro_extra,
                "outro_hold": outro_hold,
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
        scene = WordProblemManimScene(
            scenes_data, title, scene_durations=scene_durations,
            intro_extra=intro_extra, outro_hold=outro_hold,
        )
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