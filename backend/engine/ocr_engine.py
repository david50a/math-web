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

import importlib.util
from io import BytesIO
import os
import re
import threading
from typing import Any, Callable, Dict, List, Optional

from PIL import Image

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore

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
            from paddleocr import PaddleOCR  # type: ignore
            # Support both PaddleOCR 2.x and 3.x signatures cleanly
            try:
                _PADDLE_INSTANCE = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            except TypeError:
                _PADDLE_INSTANCE = PaddleOCR(use_textline_orientation=True, lang="en")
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
    }
    for k, v in replacements.items():
        s = s.replace(k, v)

    s = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", s)
    s = re.sub(r"\^\(([0-9a-zA-Z])\)", r"^\1", s)
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _run_paddle_ocr(img: Image.Image) -> Dict[str, Any]:
    """Runs PaddleOCR on a PIL image and returns lines sorted in reading order."""
    ocr = _get_paddle_ocr()
    if ocr is None or np is None:
        return {"text": "", "lines": [], "confidence": 0.0}
    try:
        arr = np.array(img.convert("RGB"))
        raw = None
        if hasattr(ocr, "ocr"):
            try:
                raw = ocr.ocr(arr, cls=True)
            except TypeError:
                raw = ocr.ocr(arr)
        elif hasattr(ocr, "predict"):
            raw = ocr.predict(arr)

        lines: List[Dict[str, Any]] = []
        # PaddleOCR 2.x format: [[[box, (text, conf)], ...]]
        if isinstance(raw, list) and raw:
            page = raw[0]
            if isinstance(page, dict) and "rec_texts" in page:
                # PaddleOCR 3.x dict output
                rec_texts = page.get("rec_texts") or []
                rec_scores = page.get("rec_scores") or []
                for idx, txt in enumerate(rec_texts):
                    t = str(txt).strip()
                    if t:
                        conf = float(rec_scores[idx]) if idx < len(rec_scores) else 0.9
                        lines.append({"text": t, "confidence": round(conf, 3), "y": float(idx)})
            elif isinstance(page, list):
                for entry in page:
                    if not isinstance(entry, (list, tuple)) or len(entry) < 2:
                        continue
                    box, rec = entry[0], entry[1]
                    if isinstance(rec, (list, tuple)) and len(rec) >= 1:
                        t = str(rec[0]).strip()
                        conf = float(rec[1]) if len(rec) >= 2 else 0.9
                        y_pos = float(box[0][1]) if isinstance(box, (list, tuple)) and box else 0.0
                        x_pos = float(box[0][0]) if isinstance(box, (list, tuple)) and box else 0.0
                        if t:
                            lines.append({"text": t, "confidence": round(conf, 3), "y": y_pos, "x": x_pos})

        # Sort lines top-to-bottom (grouping same visual row within 14px), then left-to-right
        lines.sort(key=lambda item: (round(item.get("y", 0.0) / 14.0), item.get("x", 0.0)))
        joined = " ".join(l["text"] for l in lines).strip()
        joined = re.sub(r"\s+", " ", joined)
        avg_conf = (sum(l["confidence"] for l in lines) / len(lines)) if lines else 0.0
        return {"text": joined, "lines": lines, "confidence": round(avg_conf, 3)}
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


def _run_pix2tex(img: Image.Image) -> Dict[str, Any]:
    """Runs Pix2Tex (LatexOCR) on a PIL image and returns raw LaTeX + confidence."""
    model = _get_pix2tex()
    if model is None:
        return {"latex": "", "confidence": 0.0}
    try:
        res = model(img.convert("RGB"))
        latex = str(res or "").strip()
        return {"latex": latex, "confidence": _estimate_latex_confidence(latex)}
    except Exception as e:
        print(f"[ocr_engine] Pix2Tex run error: {e}")
        return {"latex": "", "confidence": 0.0}


def _run_tesseract(img: Image.Image) -> Dict[str, Any]:
    """Runs Tesseract OCR and computes real per-word mean confidence from image_to_data."""
    if pytesseract is None:
        return {"text": "", "confidence": 0.0}
    rgb = img.convert("RGB")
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

    # 1. Pure Math Mode: Pix2Tex first, then PaddleOCR
    if norm_mode == "math":
        pix2tex_res = _run_pix2tex(img)
        pix2tex_latex = pix2tex_res["latex"]
        pix2tex_conf = pix2tex_res["confidence"]
        if pix2tex_latex:
            pix2tex_plain = latex_to_solver_text(pix2tex_latex)
            return {
                "equation": pix2tex_plain or pix2tex_latex,
                "question": pix2tex_plain or pix2tex_latex,
                "latex": pix2tex_latex,
                "format": "latex",
                "engine_used": "pix2tex",
                "confidence": pix2tex_conf,
                "engines_available": status,
            }
        paddle_res = _run_paddle_ocr(img)
        if paddle_res["text"]:
            cleaned = _clean_ocr_text(paddle_res["text"], is_prose=_looks_like_word_problem(paddle_res["text"]))
            return {
                "equation": cleaned,
                "question": cleaned,
                "latex": "",
                "format": "text" if _looks_like_word_problem(cleaned) else "latex",
                "engine_used": "paddleocr",
                "confidence": paddle_res["confidence"],
                "engines_available": status,
            }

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
            engine_lbl = "paddleocr+pix2tex" if pix2tex_latex else "paddleocr"
            combined_conf = (
                round((paddle_res["confidence"] + pix2tex_conf) / 2.0, 3)
                if pix2tex_latex
                else paddle_res["confidence"]
            )
            return {
                "equation": cleaned_q,
                "question": cleaned_q,
                "latex": pix2tex_latex,
                "format": "text",
                "engine_used": engine_lbl,
                "confidence": combined_conf,
                "engines_available": status,
            }

        if pix2tex_latex:
            combined_conf = (
                round(max(pix2tex_conf, paddle_res["confidence"]), 3)
                if paddle_text
                else pix2tex_conf
            )
            return {
                "equation": pix2tex_plain or pix2tex_latex,
                "question": pix2tex_plain or pix2tex_latex,
                "latex": pix2tex_latex,
                "format": "latex",
                "engine_used": "pix2tex" if not paddle_text else "paddleocr+pix2tex",
                "confidence": combined_conf,
                "engines_available": status,
            }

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
    if tess_text:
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

    return {
        "equation": "",
        "question": "",
        "latex": "",
        "format": "text",
        "engine_used": "none",
        "confidence": 0.0,
        "engines_available": status,
    }
