"""
Hybrid Question & Equation OCR Engine (PaddleOCR + Pix2Tex)
===========================================================

Combines:
  1. **PaddleOCR** (`paddleocr.PaddleOCR`) — multi-line natural-language question,
     word problem, physics, logic, and coding text recognition in reading order.
  2. **Pix2Tex** (`pix2tex.cli.LatexOCR`) — mathematical formula & equation to LaTeX
     recognition (fractions, roots, integrals, matrices, powers, Greek symbols).
  3. Graceful fallbacks to Gemini Vision (if configured) and Tesseract OCR so the
     endpoint remains operational even before optional weights are installed.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
from io import BytesIO
import os
import pkgutil
import re
import threading
from typing import Any, Callable, Dict, List, Optional

from PIL import Image

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore

try:
    import pytesseract
except ImportError:
    pytesseract = None  # type: ignore


_PADDLE_LOCK = threading.Lock()
_PIX2TEX_LOCK = threading.Lock()
_PADDLE_INSTANCE: Any = None
_PIX2TEX_INSTANCE: Any = None
_PADDLE_INIT_FAILED = False
_PIX2TEX_INIT_FAILED = False


def get_ocr_engine_status() -> Dict[str, Any]:
    """Reports which OCR backends are installed/available in the current runtime."""
    has_paddle = bool(importlib.util.find_spec("paddleocr"))
    has_pix2tex = bool(importlib.util.find_spec("pix2tex"))
    has_tesseract = pytesseract is not None
    has_gemini = bool(os.environ.get("GEMINI_API_KEY"))
    return {
        "paddleocr": has_paddle,
        "pix2tex": has_pix2tex,
        "tesseract": has_tesseract,
        "vision_llm": has_gemini,
        "recommended_install": (
            "pip install paddlepaddle paddleocr pix2tex"
            if (not has_paddle or not has_pix2tex)
            else None
        ),
    }


def _ensure_writable_paddlex_cache(force_local: bool = False) -> str:
    """Ensures PADDLE_PDX_CACHE_HOME points to a writable directory."""
    local_pdx = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        ".cache",
        "paddlex",
    )
    if force_local:
        os.makedirs(local_pdx, exist_ok=True)
        os.environ["PADDLE_PDX_CACHE_HOME"] = local_pdx
        os.environ["PADDLEX_HOME"] = local_pdx
        return local_pdx

    current = os.environ.get("PADDLE_PDX_CACHE_HOME") or os.path.join(
        os.path.expanduser("~"), ".paddlex"
    )
    try:
        os.makedirs(current, exist_ok=True)
        probe = os.path.join(current, ".write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        try:
            os.remove(probe)
        except OSError:
            pass
        return current
    except (PermissionError, OSError):
        os.makedirs(local_pdx, exist_ok=True)
        os.environ["PADDLE_PDX_CACHE_HOME"] = local_pdx
        os.environ["PADDLEX_HOME"] = local_pdx
        return local_pdx


def _get_paddle_ocr():
    """Lazy thread-safe singleton for PaddleOCR."""
    global _PADDLE_INSTANCE, _PADDLE_INIT_FAILED
    if _PADDLE_INIT_FAILED:
        return None
    if _PADDLE_INSTANCE is not None:
        return _PADDLE_INSTANCE
    if not importlib.util.find_spec("paddleocr"):
        _PADDLE_INIT_FAILED = True
        return None
    with _PADDLE_LOCK:
        if _PADDLE_INSTANCE is not None:
            return _PADDLE_INSTANCE
        try:
            # Python 3.12 removed pkgutil.ImpImporter, which older PaddleX/pkg_resources checks
            if not hasattr(pkgutil, "ImpImporter"):
                pkgutil.ImpImporter = importlib.machinery.FileFinder  # type: ignore[attr-defined]
            os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            _ensure_writable_paddlex_cache(force_local=False)
            from paddleocr import PaddleOCR  # type: ignore

            def _init_instance():
                try:
                    return PaddleOCR(use_angle_cls=True, lang="en", show_log=False, enable_mkldnn=False)
                except (TypeError, ValueError):
                    return PaddleOCR(
                        use_doc_orientation_classify=False,
                        use_doc_unwarping=False,
                        use_textline_orientation=True,
                        lang="en",
                        enable_mkldnn=False,
                    )

            try:
                _PADDLE_INSTANCE = _init_instance()
            except PermissionError:
                _ensure_writable_paddlex_cache(force_local=True)
                _PADDLE_INSTANCE = _init_instance()
            return _PADDLE_INSTANCE
        except Exception as e:
            print(f"[ocr_engine] PaddleOCR init failed: {e}")
            _PADDLE_INIT_FAILED = True
            return None


def _get_pix2tex():
    """Lazy thread-safe singleton for Pix2Tex (LatexOCR)."""
    global _PIX2TEX_INSTANCE, _PIX2TEX_INIT_FAILED
    if _PIX2TEX_INIT_FAILED:
        return None
    if _PIX2TEX_INSTANCE is not None:
        return _PIX2TEX_INSTANCE
    if not importlib.util.find_spec("pix2tex"):
        _PIX2TEX_INIT_FAILED = True
        return None
    with _PIX2TEX_LOCK:
        if _PIX2TEX_INSTANCE is not None:
            return _PIX2TEX_INSTANCE
        try:
            from pix2tex.cli import LatexOCR  # type: ignore
            _PIX2TEX_INSTANCE = LatexOCR()
            # Use near-greedy decoding so repeated calls on the same image are deterministic
            if hasattr(_PIX2TEX_INSTANCE, "args") and hasattr(_PIX2TEX_INSTANCE.args, "temperature"):
                _PIX2TEX_INSTANCE.args.temperature = 0.001
            return _PIX2TEX_INSTANCE
        except Exception as e:
            print(f"[ocr_engine] Pix2Tex init failed: {e}")
            _PIX2TEX_INIT_FAILED = True
            return None


def latex_to_solver_text(latex: str) -> str:
    """Converts Pix2Tex LaTeX into clean solver-friendly text while preserving structure."""
    if not latex:
        return ""
    s = latex.strip().strip("$").strip()

    # Matrices: \begin{pmatrix} a & b \\ c & d \end{pmatrix} -> [[a, b], [c, d]]
    def _repl_mat(m):
        inner = m.group(2).strip()
        rows = [r.strip() for r in re.split(r"\\\\|\n", inner) if r.strip()]
        out_rows = []
        for row in rows:
            cols = [c.strip() for c in row.split("&") if c.strip()]
            out_rows.append(f"[{', '.join(cols)}]")
        return f"[{', '.join(out_rows)}]"

    s = re.sub(r"\\begin\{(pmatrix|bmatrix|matrix|Bmatrix)\}([\s\S]*?)\\end\{\1\}", _repl_mat, s, flags=re.I)

    def _repl_vmat(m):
        inner = m.group(1).strip()
        rows = [r.strip() for r in re.split(r"\\\\|\n", inner) if r.strip()]
        out_rows = []
        for row in rows:
            cols = [c.strip() for c in row.split("&") if c.strip()]
            out_rows.append(f"[{', '.join(cols)}]")
        return f"det([{', '.join(out_rows)}])"

    s = re.sub(r"\\begin\{vmatrix\}([\s\S]*?)\\end\{vmatrix\}", _repl_vmat, s, flags=re.I)

    # Fractions, roots, common operators
    for _ in range(3):
        s = re.sub(r"\\d?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", s)
        s = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", s)
        s = re.sub(r"\\(?:text|mathrm|mathbf|operatorname)\{([^{}]*)\}", r"\1", s)

    replacements = {
        r"\left": "",
        r"\right": "",
        r"\cdot": "*",
        r"\times": "*",
        r"\div": "/",
        r"\pm": "+-",
        r"\le": "<=",
        r"\leq": "<=",
        r"\ge": ">=",
        r"\geq": ">=",
        r"\ne": "!=",
        r"\neq": "!=",
        r"\pi": "pi",
        r"\sin": "sin",
        r"\cos": "cos",
        r"\tan": "tan",
        r"\ln": "ln",
        r"\log": "log",
        r"\int": "integrate",
        r"\quad": " ",
        r"\,": " ",
        r"\;": " ",
        r"\!": "",
        r"\prime": "'",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)

    s = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", s)
    s = re.sub(r"\^\(([0-9a-zA-Z'])\)", r"^\1", s)
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)
    # Unwrap redundant LaTeX grouping braces (e.g. {x^'} - {4x + 6} -> x^' - 4x + 6)
    for _ in range(3):
        s = re.sub(r"(?<![\\^_])\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _merge_paddle_superscripts(lines: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Reattaches small superscript boxes (e.g. '2', '3', 'n', '-1') detected above
    a baseline expression by PaddleOCR back into the base line as '^<exp>'.
    """
    if len(lines) < 2:
        return lines

    sup_pat = re.compile(r"^[+-]?(?:[0-9]{1,2}|[a-zA-Z])$")
    consumed: set[int] = set()
    # Map base_idx -> list of (rel_x_center, sup_text, sup_conf)
    attachments: Dict[int, List[tuple[float, str, float]]] = {}

    for i, item in enumerate(lines):
        if "box" not in item:
            continue
        txt = item["text"].strip()
        if not sup_pat.match(txt):
            continue
        sx0, sy0, sx1, sy1 = item["box"]
        sw = max(1.0, sx1 - sx0)
        sh = max(1.0, sy1 - sy0)
        sxc = 0.5 * (sx0 + sx1)
        syc = 0.5 * (sy0 + sy1)

        best_j = -1
        best_dist = 1e9
        for j, base in enumerate(lines):
            if j == i or j in consumed or "box" not in base:
                continue
            bx0, by0, bx1, by1 = base["box"]
            bw = max(1.0, bx1 - bx0)
            bh = max(1.0, by1 - by0)
            # Superscript must be noticeably smaller and sit in the upper band of the base
            if sh > 0.78 * bh:
                continue
            if syc > by0 + 0.50 * bh or sy1 > by0 + 0.78 * bh or sy1 < by0 - 0.35 * bh:
                continue
            # Horizontally inside or immediately after the base box
            if sxc < bx0 or sx0 > bx1 + 0.75 * sw:
                continue
            dist = abs(syc - by0)
            if dist < best_dist:
                best_dist = dist
                best_j = j

        if best_j >= 0:
            bx0, _, bx1, _ = lines[best_j]["box"]
            bw = max(1.0, bx1 - bx0)
            rel_x = (sxc - bx0) / bw
            attachments.setdefault(best_j, []).append((rel_x, txt, item["confidence"]))
            consumed.add(i)

    if not consumed:
        return lines

    merged: List[Dict[str, Any]] = []
    for idx, item in enumerate(lines):
        if idx in consumed:
            continue
        if idx in attachments:
            base_txt = item["text"]
            # Insert from right to left so earlier indices remain valid
            atts = sorted(attachments[idx], key=lambda t: t[0], reverse=True)
            confs = [item["confidence"]]
            for rel_x, sup_txt, sup_conf in atts:
                confs.append(sup_conf)
                pos = max(1, min(len(base_txt), int(round(rel_x * len(base_txt)))))
                # Snap to the end of an identifier/number/closing-paren before an operator if nearby
                best_pos = pos
                for delta in (0, -1, 1, -2, 2):
                    cand = pos + delta
                    if 1 <= cand <= len(base_txt):
                        prev_ch = base_txt[cand - 1]
                        next_ch = base_txt[cand] if cand < len(base_txt) else " "
                        if (prev_ch.isalnum() or prev_ch == ")") and next_ch in "+-=*/ )":
                            best_pos = cand
                            break
                exp = f"^{sup_txt}" if len(sup_txt) == 1 else f"^({sup_txt})"
                base_txt = base_txt[:best_pos] + exp + base_txt[best_pos:]
            new_item = dict(item)
            new_item["text"] = base_txt
            new_item["confidence"] = round(sum(confs) / len(confs), 3)
            merged.append(new_item)
        else:
            merged.append(item)
    return merged


def _run_paddle_ocr(img: Image.Image) -> Dict[str, Any]:
    """Runs PaddleOCR on a PIL image and returns lines sorted in reading order."""
    ocr = _get_paddle_ocr()
    if ocr is None or np is None:
        return {"text": "", "lines": [], "confidence": 0.0}
    try:
        clean_img = _preprocess_image_for_ocr(img, for_pix2tex=False)
        arr = np.array(clean_img.convert("RGB"))
        raw = None
        if hasattr(ocr, "predict"):
            raw = ocr.predict(arr)
        elif hasattr(ocr, "ocr"):
            try:
                raw = ocr.ocr(arr, cls=True)
            except TypeError:
                raw = ocr.ocr(arr)

        lines: List[Dict[str, Any]] = []
        # PaddleOCR 2.x & 3.x formats
        if isinstance(raw, list) and raw:
            page = raw[0]
            if isinstance(page, dict) and "rec_texts" in page:
                # PaddleOCR 3.x dict output
                rec_texts = page.get("rec_texts") or []
                rec_scores = page.get("rec_scores") or []
                rec_boxes = page.get("rec_boxes")
                for idx, txt in enumerate(rec_texts):
                    t = str(txt).strip()
                    if not t:
                        continue
                    conf = float(rec_scores[idx]) if idx < len(rec_scores) else 0.9
                    entry: Dict[str, Any] = {"text": t, "confidence": round(conf, 3), "y": float(idx), "x": 0.0}
                    if rec_boxes is not None and idx < len(rec_boxes):
                        b = rec_boxes[idx]
                        if len(b) >= 4:
                            x0, y0, x1, y1 = float(b[0]), float(b[1]), float(b[2]), float(b[3])
                            entry["x"] = x0
                            entry["y"] = y0
                            entry["box"] = (x0, y0, x1, y1)
                    lines.append(entry)
            elif isinstance(page, list):
                for entry in page:
                    if not isinstance(entry, (list, tuple)) or len(entry) < 2:
                        continue
                    box, rec = entry[0], entry[1]
                    if isinstance(rec, (list, tuple)) and len(rec) >= 1:
                        t = str(rec[0]).strip()
                        conf = float(rec[1]) if len(rec) >= 2 else 0.9
                        if t:
                            item: Dict[str, Any] = {"text": t, "confidence": round(conf, 3), "y": 0.0, "x": 0.0}
                            if isinstance(box, (list, tuple)) and box:
                                xs = [float(pt[0]) for pt in box]
                                ys = [float(pt[1]) for pt in box]
                                item["x"] = min(xs)
                                item["y"] = min(ys)
                                item["box"] = (min(xs), min(ys), max(xs), max(ys))
                            lines.append(item)

        # Fuse superscript boxes (e.g. '3' above 'X-4x+6' -> 'X^3-4x+6') before sorting
        lines = _merge_paddle_superscripts(lines)

        # Sort lines top-to-bottom (grouping same visual row within 14px), then left-to-right
        lines.sort(key=lambda item: (round(item.get("y", 0.0) / 14.0), item.get("x", 0.0)))
        joined = " ".join(l["text"] for l in lines).strip()
        joined = re.sub(r"\s+", " ", joined)
        avg_conf = (sum(l["confidence"] for l in lines) / len(lines)) if lines else 0.0
        # Strip internal box tuple from public response
        public_lines = [{k: v for k, v in l.items() if k != "box"} for l in lines]
        return {"text": joined, "lines": public_lines, "confidence": round(avg_conf, 3)}
    except Exception as e:
        print(f"[ocr_engine] PaddleOCR run error: {e}")
        return {"text": "", "lines": [], "confidence": 0.0}


def _estimate_latex_confidence(latex: str) -> float:
    """Computes a [0.0, 0.98] confidence score for Pix2Tex LaTeX output."""
    s = (latex or "").strip()
    if not s:
        return 0.0
    score = 0.78

    # Balanced braces & parentheses check
    if s.count("{") == s.count("}") and s.count("(") == s.count(")"):
        score += 0.10
    else:
        score -= 0.25

    # Contains valid math structure (digits, variables, operators, or standard LaTeX commands)
    if re.search(r"[0-9a-zA-Z]", s):
        score += 0.05
    if re.search(r"(\\frac|\\sqrt|\\int|\\sum|\\begin|[=+\-*/^])", s):
        score += 0.04

    # Penalize common Pix2Tex hallucination tokens on dark/non-LaTeX fonts
    hallucination_hits = len(re.findall(
        r"\\(?:mathcal|mathfrak|tilde|widetilde|bar|dot|oplus|neg|cdots|cal|bf)\b|\^\{\+\}|\|X_|\\!",
        s,
    ))
    if hallucination_hits > 0:
        score -= min(0.55, 0.18 * hallucination_hits)

    # Penalize degenerate repetition loops (common in ViT OCR on noisy crops)
    tokens = s.split()
    if len(tokens) >= 6:
        unique_ratio = len(set(tokens)) / len(tokens)
        if unique_ratio < 0.35:
            score -= 0.35
    if len(s) > 400:
        score -= 0.15

    return round(max(0.15, min(0.98, score)), 3)


def _estimate_vision_confidence(text: str) -> float:
    """Computes a [0.0, 0.96] confidence score for Vision LLM extracted text."""
    s = (text or "").strip()
    if not s:
        return 0.0
    low = s.lower()
    if any(p in low for p in ("cannot read", "unreadable", "unclear", "blurry", "i cannot", "sorry")):
        return 0.25

    score = 0.84
    if s.count("(") == s.count(")") and s.count("[") == s.count("]") and s.count("{") == s.count("}"):
        score += 0.06
    else:
        score -= 0.12

    alnum_ratio = sum(ch.isalnum() or ch in " +-*/=^()[].,:?%" for ch in s) / max(len(s), 1)
    if alnum_ratio >= 0.85:
        score += 0.05
    elif alnum_ratio < 0.6:
        score -= 0.20

    if len(s) < 3:
        score -= 0.15

    return round(max(0.20, min(0.96, score)), 3)


def _preprocess_image_for_ocr(img: Image.Image, for_pix2tex: bool = True) -> Image.Image:
    """
    Normalizes dark-mode, low-contrast, or edge-cropped screenshots into crisp
    black-ink-on-pure-white while preserving smooth anti-aliasing:
      1. Detects dark background (median < 128) and inverts to dark-on-light.
      2. Uses Otsu mask only to locate ink & remove thin edge border slivers
         (e.g. rounded card corners), while contrast-stretching the grayscale
         image so background becomes pure white (255) without jagged 1-bit edges.
      3. Tight-crops around ink glyphs and adds clean white padding.
      4. When for_pix2tex=True, scales overly tall single-line equations down to
         ~64px height to match Pix2Tex's training distribution.
    """
    rgb = img.convert("RGB")
    if np is None or cv2 is None:
        return rgb
    try:
        gray = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2GRAY)
        is_dark = float(np.median(gray)) < 128.0
        if not is_dark and not for_pix2tex:
            return rgb

        # 1. Detect dark-mode image (white/light text on dark background) and invert
        if is_dark:
            gray = 255 - gray

        # 2. Compute Otsu mask for ink detection & border-sliver removal
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if float(np.mean(binary)) < 127.0:
            gray = 255 - gray
            binary = 255 - binary

        # Contrast-stretch grayscale so background -> pure white (255), ink -> near 0
        bg_val = float(np.percentile(gray, 85))
        fg_val = float(np.percentile(gray, 2))
        if bg_val > fg_val + 10.0:
            norm = np.clip((gray.astype(np.float32) - fg_val) * (255.0 / (bg_val - fg_val)), 0, 255).astype(np.uint8)
        else:
            norm = gray.copy()

        # 3. Remove thin edge border slivers (e.g. screenshot rounded-card edges)
        inv = 255 - binary
        h_img, w_img = inv.shape
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=8)
        for lbl in range(1, num_labels):
            x, y, cw, ch, area = stats[lbl]
            touches_lr = (x == 0) or (x + cw >= w_img)
            touches_tb = (y == 0) or (y + ch >= h_img)
            if (touches_lr and ch > 0.75 * h_img and cw < 0.14 * w_img) or (
                touches_tb and cw > 0.75 * w_img and ch < 0.14 * h_img
            ):
                inv[labels == lbl] = 0
                norm[labels == lbl] = 255

        # 4. Tight crop around remaining ink + clean white margin
        ys, xs = np.where(inv > 0)
        if len(xs) > 0 and len(ys) > 0:
            x0, x1 = max(0, int(xs.min()) - 2), min(w_img, int(xs.max()) + 3)
            y0, y1 = max(0, int(ys.min()) - 2), min(h_img, int(ys.max()) + 3)
            crop = norm[y0:y1, x0:x1]
        else:
            crop = norm

        pad = max(16, int(round(min(crop.shape[0], crop.shape[1]) * 0.20)))
        padded = cv2.copyMakeBorder(crop, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)

        if for_pix2tex:
            ph, pw = padded.shape
            aspect = pw / max(ph, 1)
            # Single-line tall screenshots (e.g. 160px bold web font) -> ~64px height
            if aspect >= 1.6 and ph > 84:
                target_h = 64
                scale = target_h / float(ph)
                padded = cv2.resize(
                    padded,
                    (max(32, int(round(pw * scale))), target_h),
                    interpolation=cv2.INTER_AREA,
                )
            elif ph > 220:
                target_h = 160
                scale = target_h / float(ph)
                padded = cv2.resize(
                    padded,
                    (max(32, int(round(pw * scale))), target_h),
                    interpolation=cv2.INTER_AREA,
                )

        return Image.fromarray(padded).convert("RGB")
    except Exception:
        return rgb


def _preprocess_for_pix2tex(img: Image.Image) -> Image.Image:
    return _preprocess_image_for_ocr(img, for_pix2tex=True)


def _run_pix2tex(img: Image.Image) -> Dict[str, Any]:
    """Runs Pix2Tex (LatexOCR) on a preprocessed PIL image and returns raw LaTeX + confidence."""
    model = _get_pix2tex()
    if model is None:
        return {"latex": "", "confidence": 0.0}
    try:
        clean_img = _preprocess_for_pix2tex(img)
        res = model(clean_img)
        latex = str(res or "").strip()
        return {"latex": latex, "confidence": _estimate_latex_confidence(latex)}
    except Exception as e:
        print(f"[ocr_engine] Pix2Tex run error: {e}")
        return {"latex": "", "confidence": 0.0}


def _run_tesseract(img: Image.Image) -> Dict[str, Any]:
    """Runs Tesseract OCR and computes real per-word mean confidence from image_to_data."""
    if pytesseract is None:
        return {"text": "", "confidence": 0.0}
    rgb = _preprocess_image_for_ocr(img, for_pix2tex=False).convert("RGB")
    try:
        data = pytesseract.image_to_data(rgb, config="--psm 6", output_type=pytesseract.Output.DICT)
        words: List[str] = []
        confs: List[float] = []
        texts = data.get("text") or []
        raw_confs = data.get("conf") or []
        for idx, w in enumerate(texts):
            tok = str(w or "").strip()
            if not tok:
                continue
            words.append(tok)
            if idx < len(raw_confs):
                try:
                    c_val = float(raw_confs[idx])
                    if c_val >= 0:
                        confs.append(c_val / 100.0)
                except (TypeError, ValueError):
                    pass
        joined = re.sub(r"\s+", " ", " ".join(words)).strip()
        if joined:
            avg_conf = (sum(confs) / len(confs)) if confs else 0.65
            return {"text": joined, "confidence": round(max(0.0, min(1.0, avg_conf)), 3)}
    except Exception:
        pass

    try:
        text = pytesseract.image_to_string(rgb, config="--psm 6").strip()
        text = re.sub(r"\s+", " ", text.replace("\n", " ")).strip()
        return {"text": text, "confidence": 0.65 if text else 0.0}
    except Exception as e:
        print(f"[ocr_engine] Tesseract run error: {e}")
        return {"text": "", "confidence": 0.0}


def _clean_ocr_text(text: str, is_prose: bool = False) -> str:
    s = (text or "").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace("—", "-").replace("–", "-").replace("−", "-").strip()
    # Always normalize Unicode superscript powers (cm² -> cm^2, x² -> x^2, m/s² -> m/s^2)
    s = re.sub(r"([a-zA-Z0-9\)])²", r"\1^2", s)
    s = re.sub(r"([a-zA-Z0-9\)])³", r"\1^3", s)
    if not is_prose:
        s = re.sub(r"([a-zA-Z0-9\)])[°º]", r"\1^2", s)
        s = re.sub(r"=\s*[Oo]\b", "= 0", s)
        # Harmonize mixed-case variable 'X' -> 'x' when lowercase 'x' is present in the same formula
        if "x" in s and "X" in s:
            s = re.sub(r"\bX\b", "x", s)
    return s


def _looks_like_word_problem(text: str) -> bool:
    """Heuristic: >= 4 alphabetic words of length >= 2 indicates a natural-language question."""
    words = re.findall(r"\b[a-zA-Z]{2,}\b", text or "")
    # Exclude pure math function keywords
    math_fn = {"sin", "cos", "tan", "log", "ln", "exp", "sqrt", "det", "inv", "rref", "lim", "dx", "dy"}
    prose_words = [w for w in words if w.lower() not in math_fn]
    return len(prose_words) >= 4


def extract_question_from_image(
    img_data: bytes,
    mime_type: str = "image/jpeg",
    mode: str = "auto",
    vision_fallback_fn: Optional[Callable[[bytes, str], str]] = None,
) -> Dict[str, Any]:
    """
    Extracts a question or mathematical equation from raw image bytes using:
      1. PaddleOCR (for multi-line natural-language questions & word problems)
      2. Pix2Tex (for mathematical formulas & LaTeX equations)
      3. Optional Vision LLM fallback (if PaddleOCR/Pix2Tex are unavailable or empty)
      4. Tesseract OCR final fallback

    Returns a rich dict:
      {
        "equation": str,       # primary solver-ready text or equation
        "question": str,       # full extracted question text
        "latex": str,          # raw LaTeX from Pix2Tex (if produced)
        "format": "latex" | "text",
        "engine_used": str,
        "confidence": float,
        "engines_available": {...},
      }
    """
    img = Image.open(BytesIO(img_data)).convert("RGB")
    norm_mode = (mode or "auto").strip().lower()
    status = get_ocr_engine_status()

    paddle_res = {"text": "", "lines": [], "confidence": 0.0}
    pix2tex_res = {"latex": "", "confidence": 0.0}
    pix2tex_latex = ""
    pix2tex_plain = ""
    pix2tex_conf = 0.0
    low_conf_candidate: Optional[Dict[str, Any]] = None

    # 1. Pure Math Mode: Pix2Tex first, then PaddleOCR
    if norm_mode == "math":
        pix2tex_res = _run_pix2tex(img)
        pix2tex_latex = pix2tex_res["latex"]
        pix2tex_conf = pix2tex_res["confidence"]
        if pix2tex_latex:
            pix2tex_plain = latex_to_solver_text(pix2tex_latex)
            p2t_payload = {
                "equation": pix2tex_plain or pix2tex_latex,
                "question": pix2tex_plain or pix2tex_latex,
                "latex": pix2tex_latex,
                "format": "latex",
                "engine_used": "pix2tex",
                "confidence": pix2tex_conf,
                "engines_available": status,
            }
            has_complex_latex = bool(re.search(r"\\(?:frac|dfrac|sqrt|int|sum|prod|lim|begin|matrix)", pix2tex_latex))
            needs_paddle_check = (pix2tex_conf < 0.72) or (not has_complex_latex and r"\prime" in pix2tex_latex)
            if not needs_paddle_check:
                return p2t_payload
            low_conf_candidate = p2t_payload
        paddle_res = _run_paddle_ocr(img)
        if paddle_res["text"] and paddle_res["confidence"] >= (pix2tex_conf if low_conf_candidate else 0.0):
            cleaned = _clean_ocr_text(paddle_res["text"], is_prose=_looks_like_word_problem(paddle_res["text"]))
            return {
                "equation": cleaned,
                "question": cleaned,
                "latex": "" if _looks_like_word_problem(cleaned) else cleaned,
                "format": "text" if _looks_like_word_problem(cleaned) else "latex",
                "engine_used": "paddleocr",
                "confidence": paddle_res["confidence"],
                "engines_available": status,
            }
        if low_conf_candidate is not None and pix2tex_conf >= 0.72:
            return low_conf_candidate

    # 2. Question / Auto Mode: PaddleOCR for full text + Pix2Tex for equations/formulas
    else:
        paddle_res = _run_paddle_ocr(img)
        paddle_text = paddle_res["text"]
        is_prose = _looks_like_word_problem(paddle_text)

        # Run Pix2Tex when image looks like a formula, or when PaddleOCR returned nothing / low confidence
        should_run_pix2tex = (not is_prose) or (norm_mode == "auto" and paddle_res["confidence"] < 0.72)
        if should_run_pix2tex:
            pix2tex_res = _run_pix2tex(img)
            pix2tex_latex = pix2tex_res["latex"]
            pix2tex_conf = pix2tex_res["confidence"]
            pix2tex_plain = latex_to_solver_text(pix2tex_latex) if pix2tex_latex else ""

        if paddle_text and is_prose:
            cleaned_q = _clean_ocr_text(paddle_text, is_prose=True)
            use_p2t = bool(pix2tex_latex and pix2tex_conf >= 0.72)
            engine_lbl = "paddleocr+pix2tex" if use_p2t else "paddleocr"
            combined_conf = (
                round((paddle_res["confidence"] + pix2tex_conf) / 2.0, 3)
                if use_p2t
                else paddle_res["confidence"]
            )
            return {
                "equation": cleaned_q,
                "question": cleaned_q,
                "latex": pix2tex_latex if use_p2t else "",
                "format": "text",
                "engine_used": engine_lbl,
                "confidence": combined_conf,
                "engines_available": status,
            }

        if pix2tex_latex:
            # Prefer high-confidence PaddleOCR over Pix2Tex when Pix2Tex lacks complex
            # LaTeX structures (\frac, \sqrt, \int, \sum, \begin) and either has low
            # confidence or disagrees on digits / hallucinates \prime on web fonts.
            has_complex_latex = bool(re.search(r"\\(?:frac|dfrac|sqrt|int|sum|prod|lim|begin|matrix)", pix2tex_latex))
            paddle_digits = re.findall(r"\d", paddle_text)
            pix2tex_digits = re.findall(r"\d", pix2tex_plain)
            pix2tex_suspicious = (
                pix2tex_conf < 0.72
                or (
                    not has_complex_latex
                    and paddle_res["confidence"] >= 0.90
                    and (r"\prime" in pix2tex_latex or paddle_digits != pix2tex_digits)
                )
            )
            if pix2tex_suspicious and paddle_text and paddle_res["confidence"] >= pix2tex_conf:
                cleaned = _clean_ocr_text(paddle_text, is_prose=False)
                return {
                    "equation": cleaned,
                    "question": cleaned,
                    "latex": cleaned,
                    "format": "latex",
                    "engine_used": "paddleocr",
                    "confidence": paddle_res["confidence"],
                    "engines_available": status,
                }
            combined_conf = (
                round(max(pix2tex_conf, paddle_res["confidence"]), 3)
                if (paddle_text and pix2tex_conf >= 0.72)
                else pix2tex_conf
            )
            p2t_payload = {
                "equation": pix2tex_plain or pix2tex_latex,
                "question": pix2tex_plain or pix2tex_latex,
                "latex": pix2tex_latex,
                "format": "latex",
                "engine_used": "pix2tex" if not paddle_text else "paddleocr+pix2tex",
                "confidence": combined_conf,
                "engines_available": status,
            }
            if pix2tex_conf >= 0.72:
                return p2t_payload
            low_conf_candidate = p2t_payload

        if paddle_text:
            cleaned = _clean_ocr_text(paddle_text, is_prose=False)
            return {
                "equation": cleaned,
                "question": cleaned,
                "latex": "",
                "format": "latex",
                "engine_used": "paddleocr",
                "confidence": paddle_res["confidence"],
                "engines_available": status,
            }

    # 3. Vision LLM fallback (Gemini Vision if configured)
    if vision_fallback_fn is not None:
        try:
            v_raw = vision_fallback_fn(img_data, mime_type)
            v_conf: Optional[float] = None
            if isinstance(v_raw, dict):
                v_text = str(v_raw.get("text") or v_raw.get("equation") or "").strip()
                if v_raw.get("confidence") is not None:
                    v_conf = round(max(0.0, min(1.0, float(v_raw["confidence"]))), 3)
            elif isinstance(v_raw, tuple) and len(v_raw) >= 2:
                v_text = str(v_raw[0] or "").strip()
                v_conf = round(max(0.0, min(1.0, float(v_raw[1]))), 3)
            else:
                v_text = str(v_raw or "").strip()

            if v_text:
                is_p = _looks_like_word_problem(v_text)
                final_v_conf = v_conf if v_conf is not None else _estimate_vision_confidence(v_text)
                return {
                    "equation": v_text,
                    "question": v_text,
                    "latex": "" if is_p else v_text,
                    "format": "text" if is_p else "latex",
                    "engine_used": "gemini_vision",
                    "confidence": final_v_conf,
                    "engines_available": status,
                }
        except Exception as e:
            print(f"[ocr_engine] Vision fallback error: {e}")

    # 4. Tesseract OCR final fallback
    tess_res = _run_tesseract(img)
    tess_text = tess_res["text"]
    tess_conf = tess_res["confidence"]
    if tess_text and (low_conf_candidate is None or tess_conf >= low_conf_candidate["confidence"]):
        is_p = _looks_like_word_problem(tess_text)
        cleaned_t = _clean_ocr_text(tess_text, is_prose=is_p)
        return {
            "equation": cleaned_t,
            "question": cleaned_t,
            "latex": "" if is_p else cleaned_t,
            "format": "text" if is_p else "latex",
            "engine_used": "tesseract",
            "confidence": tess_conf,
            "engines_available": status,
        }

    if low_conf_candidate is not None:
        return low_conf_candidate

    return {
        "equation": "",
        "question": "",
        "latex": "",
        "format": "text",
        "engine_used": "none",
        "confidence": 0.0,
        "engines_available": status,
    }
