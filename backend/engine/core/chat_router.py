"""
Engine-First Chat Router
========================

Attempts to solve a user's chat message deterministically using QED Solve's
verified Core Engine (Mathematics, Calculus, Linear Algebra, Statistics,
Geometry, Trigonometry, Physics, Coding/Algorithms, and Formal Logic).

If the message is conversational, purely conceptual, a contextual step
follow-up, or cannot be solved deterministically by the Core Engine, returns
`None` so `/api/chat` falls back seamlessly to the AI LLM tutor.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .orchestrator import orchestrator


_GREETING_OR_SOCIAL_RE = re.compile(
    r"^\s*(?:hi+|hello+|hey+|yo|sup|thanks?|thank\s+you|thx|ok(?:ay)?|cool|nice|great|awesome|"
    r"good\s+(?:morning|afternoon|evening)|bye|goodbye|who\s+are\s+you|what\s+can\s+you\s+do|help)\s*[!?.]*\s*$",
    re.IGNORECASE,
)

_CONCEPTUAL_FOLLOWUP_RE = re.compile(
    r"^\s*(?:"
    r"why\s+(?:did|do|does|is|are)\b|"
    r"explain\s+(?:this|that|the\s+step|it|more|again|simply|simpler)\b|"
    r"can\s+you\s+explain\b|"
    r"help\s+me\s+understand\b|"
    r"what\s+is\s+(?:a|an|the)\s+(?:difference|meaning|definition|intuition|concept|purpose|derivative|integral|matrix|eigenvalue|vector|algorithm|big[- ]?o|tautology|momentum|force|velocity)\b|"
    r"how\s+does\s+(?:a|an|the)?\s*[a-z\s]+\s+work\b|"
    r"tell\s+me\s+(?:about|more)\b|"
    r"give\s+me\s+(?:a\s+hint|an\s+example|more\s+examples)\b"
    r")",
    re.IGNORECASE,
)

_SOLVABLE_SIGNAL_RE = re.compile(
    r"(?:"
    r"=|<=|>=|<|>|\[\[|\bdet\(|\binv\(|\brref\b|\bdot\(|\bcross\(|\bproj\(|"
    r"\bderive\b|\bdifferentiate\b|\bderivative\s+of\b|\bintegrate\b|\bintegral\s+of\b|"
    r"\blimit\s+of\b|\blim\(|d/d[a-z]|d\^?2\s*y/d|y''|y'|∂/∂|"
    r"\btaylor\s+series\b|\bmaclaurin\s+series\b|\bsum(?:mation)?\s+of\b|\bsum\(|"
    r"\bfactor\b|\bexpand\b|\bsimplify\b|\beigen(?:value|vector)|"
    r"\bmean\b|\bmedian\b|\bmode\b|\bvariance\b|\bstd(?:_?dev)?\b|\bstandard\s+deviation\b|"
    r"\bpythagor|\bhypotenuse\b|\bunit_?circle\b|\bheron|\bdistance\s+between\b|\bmidpoint\b|"
    r"->|↔|→|¬|∧|∨|⊢|\|-|\btautology\b|\bcontradiction\b|\btruth\s+table\b|\bpremises?\b|\bmislabeled\b|\bknight\b|\bknave\b|"
    r"\bwrite\s+a\s+(?:python\s+)?function\b|\btwo[- ]sum\b|\bbinary\s+search\b|\bclimbing\s+stairs\b|\bsecond[- ]largest\b|"
    r"\b(?:m/s\^?2|m/s|km/h|kg|newton|joule|watt|ohm|hz)\b|"
    r"(?:\d+\s*[+\-*/^]\s*\d+)|"
    r"(?:\bsolve\b.*\d)|"
    r"(?:\bfind\b.*\d)"
    r")",
    re.IGNORECASE,
)


def _should_attempt_engine(query: str) -> bool:
    q = (query or "").strip()
    if not q or len(q) > 1500:
        return False
    if _GREETING_OR_SOCIAL_RE.match(q):
        return False
    if _CONCEPTUAL_FOLLOWUP_RE.match(q):
        # Only override conceptual intent if the prompt contains concrete math/data/code inputs
        has_concrete_problem = bool(re.search(r"(=|\[|\d|->|\|-|⊢)", q))
        if not has_concrete_problem:
            return False
    return bool(_SOLVABLE_SIGNAL_RE.search(q))


def _looks_like_latex_math(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return False
    if any(tok in s for tok in ("\\", "^", "_", "=", "+", "/", "*")):
        # Avoid wrapping long plain English prose that happens to contain a hyphen
        words = [w for w in s.split() if w.isalpha() and len(w) > 2]
        return len(words) <= 5
    return False


def _format_engine_reply(res) -> str:
    """Formats a verified DomainResult into crisp Markdown + KaTeX for Chat Tutor."""
    ans_raw = str(res.final_answer).strip()
    lines: List[str] = []

    if res.domain == "programming" and res.code:
        lines.append(f"**Verified Result:** `{ans_raw}`")
        if res.complexity:
            lines.append(
                f"Time: `{res.complexity.get('time', 'O(n)')}` • Space: `{res.complexity.get('space', 'O(n)')}`"
            )
        lines.append("")
        lines.append(f"```python\n{res.code.strip()}\n```")
    else:
        if _looks_like_latex_math(ans_raw) and not ans_raw.startswith("$"):
            lines.append(f"**Final Answer:** ${ans_raw}$")
        else:
            lines.append(f"**Final Answer:** {ans_raw}")

    if res.steps:
        lines.append("")
        lines.append("**Step-by-Step Solution:**")
        shown_steps = res.steps[:6]
        for idx, st in enumerate(shown_steps, start=1):
            expl = (st.explanation or st.title or "").strip()
            mc = (st.math_or_code or "").strip()
            if st.kind == "code" and mc:
                lines.append(f"{idx}. **{st.title}** — {expl}")
            elif st.kind == "latex" and mc:
                clean_mc = mc.strip("$").strip()
                lines.append(f"{idx}. **{st.title}** — {expl}\n$${clean_mc}$$")
            elif mc and mc.lower() not in expl.lower():
                lines.append(f"{idx}. **{st.title}** — {expl} (`{mc}`)")
            else:
                lines.append(f"{idx}. **{st.title}** — {expl}")

    return "\n".join(lines).strip()


def _format_engine_reasoning(res) -> str:
    parts = [
        f"Domain: {res.domain.upper()}",
        f"Difficulty: {res.difficulty}",
        f"Verification Method: {res.verification.method}",
        f"Verification Status: {'Verified' if res.verification.verified else 'Computed'} — {res.verification.summary}",
    ]
    if res.complexity:
        parts.append(f"Complexity: Time {res.complexity.get('time')} | Space {res.complexity.get('space')}")
    exec_ms = (res.metadata or {}).get("execution_time_ms")
    if exec_ms is not None:
        parts.append(f"Engine Execution Time: {exec_ms} ms")
    return "\n".join(parts)


def try_solve_for_chat(query: str) -> Optional[Dict[str, Any]]:
    """
    Tries to solve `query` deterministically with the QED Core Engine.
    Returns a dict suitable for `ChatResponse` on verified success, or `None`
    when the chat endpoint should fall back to the AI LLM.
    """
    if not _should_attempt_engine(query):
        return None

    try:
        res = orchestrator.solve(
            query=query,
            domain="auto",
            explanation_style="guided",
            interactive=False,
        )
    except Exception:
        return None

    if not res or not res.success or res.final_answer is None:
        return None

    # Never masquerade an internal LLM fallback as a deterministic engine solve
    ver_method = (res.verification.method or "").lower()
    if "llm" in ver_method:
        return None

    ans_str = str(res.final_answer).strip()
    if not ans_str or ans_str.lower() == query.strip().lower():
        return None

    # Require verified engine output (or strong step derivation for valid symbolic answers)
    if not res.verification.verified and not res.steps:
        return None

    return {
        "reply": _format_engine_reply(res),
        "reasoning": _format_engine_reasoning(res),
        "source": "engine",
        "engine_domain": res.domain,
        "engine_method": res.verification.method,
        "verified": bool(res.verification.verified),
    }
