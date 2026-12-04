import ast
import re
from typing import Any, Dict, List, Tuple

from ..programming.tracer import trace_programming_execution


def _latex_to_plain(s: str) -> str:
    """Converts LaTeX notation into clean, readable Unicode text without raw backslashes."""
    txt = str(s or "")
    # Unwrap \text{...}, \mathrm{...}, \textbf{...}
    for _ in range(3):
        txt = re.sub(r"\\(?:text|mathrm|textbf|mathsf)\{([^{}]*)\}", r"\1", txt)
        txt = re.sub(r"\\d?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", txt)
        txt = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", txt)
    replacements = [
        (r"\forall", "∀"), (r"\exists", "∃"), (r"\notin", "∉"), (r"\in", "∈"),
        (r"\cdots", "…"), (r"\ldots", "…"), (r"\dots", "…"),
        (r"\implies", "⇒"), (r"\iff", "⇔"), (r"\rightarrow", "→"), (r"\to", "→"),
        (r"\vdash", "⊢"), (r"\neq", "≠"), (r"\leq", "≤"), (r"\geq", "≥"),
        (r"\approx", "≈"), (r"\equiv", "≡"), (r"\pm", "±"),
        (r"\land", "∧"), (r"\wedge", "∧"), (r"\lor", "∨"), (r"\vee", "∨"),
        (r"\lnot", "¬"), (r"\neg", "¬"),
        (r"\cdot", "·"), (r"\times", "×"), (r"\Delta", "Δ"),
        (r"\pi", "π"), (r"\theta", "θ"), (r"\lambda", "λ"), (r"\infty", "∞"),
        (r"\qquad", " "), (r"\quad", " "), (r"\;", " "), (r"\,", " "),
        (r"\{", "{"), (r"\}", "}"), (r"\\", " "),
    ]
    for old, new in replacements:
        txt = txt.replace(old, new)
    txt = re.sub(r"\\[a-zA-Z]+", "", txt)
    txt = txt.replace("$", "")
    return re.sub(r"\s+", " ", txt).strip()


def _clean_card_text(text: str, max_len: int = 340) -> str:
    """Normalizes LaTeX/markdown and trims cleanly at complete sentence or word boundaries without mid-word cuts."""
    s = _latex_to_plain(str(text or "")).replace("`", "").replace("**", "")
    s = " ".join(s.split())
    if len(s) <= max_len:
        return s
    # Prefer ending on a complete sentence within [30%, max_len]
    sub = s[:max_len]
    for sep in (". ", "! ", "? "):
        idx = sub.rfind(sep)
        if idx >= int(max_len * 0.30):
            return sub[: idx + 1].strip()
    cut = sub.rsplit(" ", 1)[0].rstrip(",;:-&")
    return cut or sub


def _concise_video_title(meta_title: str, problem_text: str, domain: str) -> str:
    """Builds a clean header title that never slices a multi-sentence prompt mid-word with ellipses."""
    raw_meta = _latex_to_plain(str(meta_title or "")).replace("`", "").replace("**", "").strip()
    raw_prob = _latex_to_plain(str(problem_text or "")).replace("`", "").replace("**", "").strip()
    if raw_meta and raw_meta != raw_prob:
        return _clean_card_text(raw_meta, 64)
    text = raw_prob
    if not text:
        return f"{domain.title()} Visual Guide" if domain else "Visual Guide"
    if len(text) <= 58:
        return text.rstrip(".")
    # Try first sentence if concise
    m = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)
    first_sent = m[0].strip().rstrip(".")
    if 8 <= len(first_sent) <= 62:
        return first_sent
    # Try first clause before comma/semicolon/colon
    clause = re.split(r"[,;:]\s+", text, maxsplit=1)[0].strip().rstrip(".")
    if 10 <= len(clause) <= 58:
        return clause
    words = text[:56].rsplit(" ", 1)[0].rstrip(",;:-&")
    return words or f"{domain.title()} Visual Guide"


def _node_label(text: str, max_len: int = 34) -> str:
    """Short complete label for flowchart boxes without awkward trailing connectors or ellipses."""
    s = _latex_to_plain(str(text or "")).replace("`", "").replace("**", "")
    s = " ".join(s.split())
    if len(s) <= max_len:
        return s
    # Strip verbose lead-ins if needed for box pill readability
    s_short = re.sub(r"^(?:Pick|Choose)\s+from\s+the\s+box\s+labeled\s+", "Pick ", s, flags=re.IGNORECASE)
    if len(s_short) <= max_len:
        return s_short
    sub = s_short[:max_len]
    for sep in (". ", "; ", ": "):
        idx = sub.rfind(sep)
        if idx >= 8:
            return sub[:idx].strip()
    cut = sub.rsplit(" ", 1)[0].rstrip(",;:-&")
    # Avoid leaving dangling trailing connector word ("and", "or", "the", "from", "labeled")
    cut = re.sub(r"\s+(?:and|or|the|a|an|of|to|from|in|with|labeled)$", "", cut, flags=re.IGNORECASE)
    return cut or sub


def _short_caption(text: str, max_len: int = 320) -> str:
    return _clean_card_text(text, max_len=max_len)


def _full_narration(text: str, max_len: int = 650) -> str:
    s = _latex_to_plain(str(text or "")).replace("`", "").replace("**", "")
    s = " ".join(s.split())
    if len(s) <= max_len:
        return s
    sub = s[:max_len]
    for sep in (". ", "! ", "? "):
        idx = sub.rfind(sep)
        if idx >= int(max_len * 0.4):
            return sub[: idx + 1].strip()
    cut = sub.rsplit(" ", 1)[0].rstrip(",;:")
    return (cut or sub)


def _extract_math_balance_blocks(result_dict: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Dynamically extracts concrete balance-bar blocks from any math result's equation or quantities."""
    candidates: List[str] = []
    for st in result_dict.get("steps") or []:
        mc = str(st.get("math_or_code") or "")
        if "=" in mc and "\\int" not in mc and "\\frac{d}" not in mc:
            candidates.append(mc)
    prob = str(result_dict.get("problem_text") or "")
    if "=" in prob:
        candidates.append(prob)

    for cand in candidates:
        s = re.sub(r"\\(?:left|right|quad|qquad|cdot|times|,)+", "", cand)
        s = re.sub(r"\s+", "", s)
        if r"\\" in s:
            s = s.split(r"\\")[0]
        if "=" not in s:
            continue
        lhs_s, rhs_s = s.split("=", 1)

        def _side(side: str, const_col: str) -> List[Dict[str, Any]]:
            norm = side.replace("-", "+-")
            parts = [p for p in norm.split("+") if p]
            blocks = []
            for p in parts[:4]:
                if re.search(r"[a-zA-Z]", p):
                    blocks.append({"label": p.replace("*", "")[:10], "weight": 2.2, "color": "#E8C15A"})
                else:
                    try:
                        val = float(p)
                        lbl = str(int(val)) if abs(val - round(val)) < 1e-9 else f"{val:g}"
                        blocks.append({"label": lbl, "weight": max(1.0, min(abs(val) * 0.45, 3.2)), "color": const_col})
                    except Exception:
                        blocks.append({"label": p[:10], "weight": 1.6, "color": const_col})
            return blocks

        lhs_b = _side(lhs_s, "#58C4DD")
        rhs_b = _side(rhs_s, "#83C167")
        if lhs_b and rhs_b:
            return lhs_b, rhs_b

    nums = re.findall(r"-?\d+(?:\.\d+)?", prob)[:3]
    final_ans = str(result_dict.get("final_answer") or "?")[:14]
    lhs_blocks = [{"label": n, "weight": 1.8, "color": "#58C4DD"} for n in nums] or [{"label": "input", "weight": 2.0, "color": "#58C4DD"}]
    rhs_blocks = [{"label": final_ans, "weight": 2.6, "color": "#83C167"}]
    return lhs_blocks, rhs_blocks


def _domain_intuition_visual(domain: str, result_dict: Dict[str, Any], step_idx: int = 0) -> Tuple[str, Dict[str, Any]]:
    """Builds concrete, formula-free visual parameters dynamically for any problem in any domain."""
    meta = result_dict.get("metadata") or {}
    ver_det = (result_dict.get("verification") or {}).get("details") or {}
    prob_text = str(result_dict.get("problem_text") or "")

    if domain == "programming":
        items: List[Any] = []
        results = ver_det.get("results") or []
        if results and isinstance(results[0].get("inputs"), list) and results[0]["inputs"]:
            ins = results[0]["inputs"]
            first_in = ins[0]
            if isinstance(first_in, list) and first_in:
                if isinstance(first_in[0], list):
                    items = [f"[{x[0]}..{x[-1]}]" if len(x) >= 2 else str(x) for x in first_in[:6]]
                else:
                    items = first_in[:7]
            elif isinstance(first_in, str) and first_in:
                items = list(first_in[:7])
            elif len(ins) >= 2 and all(isinstance(x, (int, float)) for x in ins[:4]):
                items = list(ins[:4])
            elif isinstance(first_in, int):
                items = list(range(1, min(max(first_in, 1), 6) + 1)) if first_in > 0 else [first_in]
            if not items and results[0].get("actual") is not None:
                items = [str(first_in)[:8], "->", str(results[0]["actual"])[:8]]

        if not items:
            m_arr = re.search(r"\[[^\[\]]+\]", prob_text)
            if m_arr:
                try:
                    parsed = ast.literal_eval(m_arr.group(0))
                    if isinstance(parsed, list) and parsed:
                        items = parsed[:7]
                except Exception:
                    pass
        if not items:
            nums = re.findall(r"-?\d+", prob_text)[:6]
            items = [int(x) for x in nums] if nums else ["in", "step", "out"]

        hi = min(step_idx, max(len(items) - 1, 0))
        sec = max(hi - 1, 0) if len(items) > 1 and step_idx > 0 else -1
        return "array_bars", {
            "items": items,
            "highlight_idx": hi,
            "second_idx": sec,
            "brace_label": "Update state" if step_idx > 0 else "Scan inputs",
        }

    if domain == "physics":
        knowns = meta.get("knowns") or {}
        known_parts = [f"{k}={v['value']:g}{v['unit']}" for k, v in list(knowns.items())[:2] if isinstance(v, dict)]
        start_txt = ", ".join(known_parts) if known_parts else "Given"
        target_unit = ver_det.get("unit", "")
        target_val = ver_det.get("numeric_value", "?")
        target_name = ver_det.get("target", "result")
        end_txt = f"{target_name} = {target_val} {target_unit}".strip() if step_idx > 0 else f"Find {target_name}"
        formulas_used = meta.get("formulas_used") or []
        arrow_lbl = formulas_used[0][:22] if formulas_used else "Physical law"
        return "motion_track", {
            "start_lbl": start_txt,
            "end_lbl": end_txt,
            "arrow_label": arrow_lbl if step_idx > 0 else "Given -> Target",
            "show_brace": "Unit check" if step_idx > 0 else "",
        }

    if domain == "logic":
        boxes = ["Given Facts", "Inference", "Conclusion"]
        raw_steps = result_dict.get("steps") or []
        final_plain = _latex_to_plain(str(result_dict.get("final_answer") or "Check")).replace("`", "")
        final_box = _node_label(final_plain, 32)
        if raw_steps:
            idx_for_step = 0 if step_idx == 0 else min(step_idx - 1, len(raw_steps) - 1)
            step_item = raw_steps[idx_for_step]
            first_mc = _latex_to_plain(str(step_item.get("math_or_code") or "")).replace("`", "")
            step_title = _latex_to_plain(str(step_item.get("title") or "")).replace("`", "")
            left_txt = first_mc if (first_mc and len(first_mc) <= 34) else (step_title or first_mc)
            if left_txt:
                left_box = _node_label(left_txt, 34)
                boxes = [left_box, "Deduce", final_box] if step_idx > 0 else [left_box, final_box]
        return "logic_gates", {
            "boxes": boxes,
            "brace_label": "Verify every case" if step_idx > 0 else "Follow the rule",
        }

    lhs_blocks, rhs_blocks = _extract_math_balance_blocks(result_dict)
    return "balance_bars", {
        "lhs_blocks": lhs_blocks,
        "rhs_blocks": rhs_blocks,
        "brace_label": "Solve unknown" if step_idx == 0 else "Balanced step",
        "pointer_target_idx": 0,
    }


def _plain_step_title(title: str) -> str:
    t = str(title or "Next Step")
    replacements = {
        "Problem Representation": "What the Engine Extracted",
        "Algorithm Selection": "Why the Engine Picked This Strategy",
        "Generated Python Implementation": "How the Engine Reaches the Result",
        "Automated Test Verification": "How the Engine Verifies Edge Cases",
        "Complexity Analysis": "Why This Approach Scales",
        "Extracted Quantities & SI Conversion": "Known Numbers & SI Units",
        "Dimensional & Physical Validation": "Check Units Match",
        "Parsed Premises & Conclusion": "What We Know",
        "Formal Inference Derivation": "Step-by-Step Reasoning",
        "Exhaustive Truth-Table Validation": "Check Every Case",
    }
    for old, new in replacements.items():
        if t.startswith(old):
            return t.replace(old, new, 1)
    return t


def _build_programming_scenes(result_dict: Dict[str, Any], video_title: str) -> List[Dict[str, Any]]:
    """
    Builds reasoning-first programming scenes: instead of throwing raw Python code
    onto the screen, traces the engine's execution step-by-step on the concrete
    sample input and explains how the algorithm arrives at the answer.
    """
    problem_text = (result_dict.get("problem_text") or "").strip()
    meta = result_dict.get("metadata") or {}
    raw_steps = result_dict.get("steps") or []
    ver = result_dict.get("verification") or {}
    ver_det = ver.get("details") or {}
    results = ver_det.get("results") or []
    code = str(result_dict.get("code") or "")
    final_ans = result_dict.get("final_answer")
    fn_name = (
        final_ans.get("function")
        if isinstance(final_ans, dict)
        else (meta.get("title") or "solve")
    )

    scenes: List[Dict[str, Any]] = []

    # 1. THE QUESTION
    q_preview = _clean_card_text(problem_text, 380)
    sample_in = results[0].get("inputs") if results else None
    sample_out = results[0].get("actual") if results else None
    q_callout = q_preview
    if sample_in is not None and sample_out is not None:
        sample_disp = sample_in[0] if len(sample_in) == 1 else sample_in
        q_callout = f"{q_preview}\nSample input: {sample_disp}  ->  Target: {sample_out}"
    scenes.append({
        "phase_label": "1 • The Question",
        "title": "What Are We Trying to Find?",
        "text_callout": q_callout,
        "caption": _short_caption(f"Goal: {q_preview}"),
        "narration": _full_narration(
            f"Let's understand what the engine is solving: {q_preview}. "
            + (f"On the concrete example {sample_in}, we want to reach {sample_out}." if sample_in is not None else "")
        ),
        "layout": "center",
        "routine": True,
    })

    # 2. VISUAL INTUITION & ENGINE STRATEGY
    vis_type, vis_params = _domain_intuition_visual("programming", result_dict, step_idx=0)
    algo_step = next((s for s in raw_steps if "Algorithm Selection" in str(s.get("title", ""))), None)
    strategy_expl = (algo_step or {}).get("explanation") or (
        "Before touching code, the engine chooses a strategy that tracks only what we need in a single pass."
    )
    pattern_name = meta.get("pattern") or "Smart Strategy"
    state_vars = meta.get("state_variables") or []
    state_hint = f"State tracked: {', '.join(state_vars[:3])}" if state_vars else pattern_name
    strategy_card_body = _clean_card_text(strategy_expl, 340)
    scenes.append({
        "phase_label": "2 • Visual Intuition",
        "title": f"See the Idea: {pattern_name}",
        "visual_type": vis_type,
        "visual_params": vis_params,
        "text_callout": f"{pattern_name}\n{state_hint}\n{strategy_card_body}",
        "caption": _short_caption(strategy_expl),
        "narration": _full_narration(
            f"First, how does the engine pick its strategy? It chooses {pattern_name}. {strategy_expl}"
        ),
        "layout": "split",
        "is_why_moment": True,
    })

    # 3. LIVE STEP-BY-STEP EXECUTION TRACE (NO RAW CODE DUMP!)
    trace_res = {"ok": False, "steps": []}
    if code and fn_name and results and isinstance(results[0].get("inputs"), list):
        try:
            trace_res = trace_programming_execution(
                code=code,
                function_name=str(fn_name),
                sample_inputs=results[0]["inputs"],
                state_variables=state_vars,
                max_trace_steps=4,
            )
        except Exception:
            trace_res = {"ok": False, "steps": []}

    if trace_res.get("ok") and trace_res.get("steps"):
        trace_items = trace_res.get("items") or vis_params.get("items", [])
        total_tr = len(trace_res["steps"])
        for t_idx, tr in enumerate(trace_res["steps"]):
            state_pairs = [f"{k} = {v}" for k, v in list((tr.get("state") or {}).items())[:4]]
            state_block = "\n".join(state_pairs) if state_pairs else "State updated"
            summary_txt = tr.get("summary") or "Engine updates its tracked state."
            is_ret = bool(tr.get("is_return"))
            hi = int(tr.get("highlight_idx", 0))
            sec = int(tr.get("second_idx", -1))
            step_vis = {
                "items": trace_items,
                "highlight_idx": min(max(hi, 0), max(len(trace_items) - 1, 0)),
                "second_idx": sec if 0 <= sec < len(trace_items) else -1,
                "brace_label": "Final answer!" if is_ret else ("Update state" if t_idx > 0 else "Initialize"),
            }
            scenes.append({
                "phase_label": f"3 • Trace Step {t_idx + 1}/{total_tr}",
                "title": "Engine Reaches the Answer" if is_ret else f"Tracing the Engine ({t_idx + 1}/{total_tr})",
                "visual_type": "array_bars",
                "visual_params": step_vis,
                "text_callout": f"{summary_txt}\n\nTracked State:\n{state_block}",
                "caption": _short_caption(summary_txt),
                "narration": _full_narration(
                    f"Trace step {t_idx + 1}: {summary_txt}"
                ),
                "layout": "split",
                "is_why_moment": (t_idx == 1 or is_ret),
                "routine": not (t_idx == 1 or is_ret),
            })
    else:
        # Fallback: walk through the algorithmic steps_outline in plain English (never dump raw code)
        code_step = next((s for s in raw_steps if s.get("kind") == "code"), None)
        outline_text = (code_step or {}).get("explanation") or ""
        outline_lines = [ln.strip() for ln in outline_text.splitlines() if ln.strip()][:4]
        for o_idx, ln in enumerate(outline_lines):
            step_vt, step_vp = _domain_intuition_visual("programming", result_dict, step_idx=o_idx + 1)
            scenes.append({
                "phase_label": f"3 • Step {o_idx + 1}",
                "title": "How the Engine Computes It",
                "visual_type": step_vt,
                "visual_params": step_vp,
                "text_callout": ln,
                "caption": _short_caption(ln),
                "narration": _full_narration(f"How the engine progresses: {ln}"),
                "layout": "split",
                "is_why_moment": o_idx == 1,
                "routine": o_idx != 1,
            })

    # 3b. VERIFICATION & COMPLEXITY
    test_step = next((s for s in raw_steps if s.get("kind") == "test_report"), None)
    if test_step and isinstance(test_step.get("data"), dict) and test_step["data"].get("results"):
        passed_cnt = test_step["data"].get("passed_count", 0)
        total_cnt = test_step["data"].get("total_count", 0)
        scenes.append({
            "phase_label": "3 • Verification",
            "title": "How the Engine Verifies the Result",
            "visual_type": "test_table",
            "visual_params": {
                "passed_count": passed_cnt,
                "total_count": total_cnt,
                "results": test_step["data"]["results"][:5],
            },
            "caption": _short_caption(f"Engine verified {passed_cnt}/{total_cnt} isolated test cases."),
            "narration": _full_narration(
                f"To make sure the logic works on every edge case, the engine runs {total_cnt} isolated tests "
                f"and confirms {passed_cnt} out of {total_cnt} pass."
            ),
            "layout": "center",
            "routine": True,
        })

    comp_step = next((s for s in raw_steps if "Complexity" in str(s.get("title", ""))), None)
    if comp_step:
        comp_expl = (comp_step.get("explanation") or "").strip()
        comp_mc = str(comp_step.get("math_or_code") or "")
        scenes.append({
            "phase_label": "3 • Efficiency",
            "title": "Why This Approach Is Fast",
            "text_callout": f"{comp_mc}\n{comp_expl}",
            "caption": _short_caption(f"{comp_mc} — {comp_expl}"),
            "narration": _full_narration(f"Finally, why is this fast? {comp_mc}. {comp_expl}"),
            "layout": "center",
            "routine": True,
        })

    # 4. CLEAN TAKEAWAY
    if isinstance(final_ans, dict):
        ans_str = f"{final_ans.get('function', '')}: {final_ans.get('sample_input')} -> {final_ans.get('sample_output')}"
    else:
        ans_str = str(final_ans) if final_ans is not None else "Solved"

    one_liner = ver.get("summary") or f"Final answer: {ans_str}"
    scenes.append({
        "phase_label": "4 • Clean Takeaway",
        "title": "One Clear Takeaway",
        "text_callout": f"{ans_str}\n{one_liner}",
        "caption": _short_caption(one_liner),
        "narration": _full_narration(f"To wrap up, the engine reached {ans_str}. {one_liner}"),
        "layout": "center",
        "routine": True,
    })
    return scenes


def domain_result_to_manim_scenes(result_dict: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Converts a unified Axiom DomainResult dict into the 4-Part Beginner Scene Structure:
      1. The Question (plain-English scenario, no formula)
      2. Visual Intuition (concrete picture first, no formula)
      3. Linked Steps (picture locked LEFT + reasoning/equation locked RIGHT, slow on Why)
      4. Clean Takeaway (clear workspace, 1-line summary + final answer)
    """
    domain = str(result_dict.get("domain", "axiom")).lower()
    meta = result_dict.get("metadata") or {}
    problem_text = (result_dict.get("problem_text") or "").strip()
    title_hint = _concise_video_title(meta.get("title"), problem_text, domain)
    video_title = title_hint

    if domain == "programming":
        return video_title, _build_programming_scenes(result_dict, video_title)

    scenes: List[Dict[str, Any]] = []

    # 1. THE QUESTION (no formula, plain English)
    q_preview = _clean_card_text(problem_text, 420)
    scenes.append({
        "phase_label": "1 • The Question",
        "title": "What Are We Trying to Find?",
        "text_callout": q_preview or title_hint,
        "caption": _short_caption(f"Question: {q_preview}"),
        "narration": _full_narration(f"Let's start with the question: {q_preview}"),
        "layout": "center",
        "routine": True,
    })

    # 2. VISUAL INTUITION (concrete picture only — NO formula or code yet)
    vis_type, vis_params = _domain_intuition_visual(domain, result_dict, step_idx=0)
    ver = result_dict.get("verification") or {}
    method_name = str(ver.get("method") or "").strip()
    intuition_narr = {
        "physics": (
            f"Before picking any equation, picture the physical quantities moving from what is given to the target. "
            f"The engine uses {method_name or 'dimensional formula search'} to connect them."
        ),
        "logic": (
            f"Before using symbols, picture how truth flows from the starting facts to the conclusion. "
            f"The engine uses {method_name or 'formal deduction and truth-table checking'}."
        ),
    }.get(
        domain,
        f"First, picture the problem as concrete balanced quantities before writing symbols. "
        f"The engine solves this using {method_name or 'step-by-step symbolic reasoning'}."
    )
    scenes.append({
        "phase_label": "2 • Visual Intuition",
        "title": "How the Engine Pictures It First",
        "visual_type": vis_type,
        "visual_params": vis_params,
        "caption": _short_caption(intuition_narr),
        "narration": _full_narration(intuition_narr),
        "layout": "center",
        "is_why_moment": True,
    })

    # 3. LINKED STEPS (Picture locked LEFT + Reasoning/Equation locked RIGHT)
    raw_steps = result_dict.get("steps", [])
    for s_idx, step in enumerate(raw_steps):
        kind = step.get("kind", "text")
        math_or_code = step.get("math_or_code", "") or ""
        explanation = (step.get("explanation") or "").strip()
        raw_title = step.get("title", "Next Step")
        plain_title = _plain_step_title(raw_title)

        step_vis_type, step_vis_params = _domain_intuition_visual(domain, result_dict, step_idx=s_idx + 1)
        is_why = s_idx in (0, 1, 2) or any(
            kw in (raw_title + " " + explanation).lower()
            for kw in ("selection", "formula", "inference", "rule", "why", "track", "solve", "rearrange", "substitute", "verify")
        )

        # Build clear causal narration explaining HOW the engine moves from this step to the result
        clean_expl = explanation.replace("\n", " ")
        if s_idx == 0:
            full_narr = f"First, {plain_title.lower()}: {clean_expl}"
        elif s_idx == len(raw_steps) - 1:
            full_narr = f"Finally, {plain_title.lower()}: {clean_expl}"
        else:
            full_narr = f"Next, {plain_title.lower()}: {clean_expl}"

        sc: Dict[str, Any] = {
            "phase_label": f"3 • Step {step.get('index', s_idx + 1)}",
            "title": plain_title,
            "caption": _short_caption(clean_expl or plain_title),
            "narration": _full_narration(full_narr or plain_title),
            "is_why_moment": is_why,
            "routine": not is_why,
        }

        if kind == "code" and math_or_code:
            # Never dump raw code; explain the algorithmic step in plain English
            sc["visual_type"] = step_vis_type
            sc["visual_params"] = step_vis_params
            sc["text_callout"] = clean_expl or plain_title
            sc["layout"] = "split"
        elif kind == "latex" and math_or_code:
            latex_lines = [ln.strip() for ln in math_or_code.split(r"\\") if ln.strip()]
            sc["visual_type"] = step_vis_type
            sc["visual_params"] = step_vis_params
            sc["latex_callout"] = r" \\ ".join(latex_lines[:4]) if len(latex_lines) > 1 else math_or_code
            sc["layout"] = "split"
        elif kind == "table" and isinstance(step.get("data"), dict) and step["data"].get("headers"):
            sc["visual_type"] = "truth_table"
            sc["visual_params"] = {
                "headers": step["data"]["headers"][:6],
                "rows": step["data"].get("rows", [])[:5],
            }
            sc["layout"] = "center"
        elif kind == "test_report" and isinstance(step.get("data"), dict) and step["data"].get("results"):
            sc["visual_type"] = "test_table"
            sc["visual_params"] = {
                "passed_count": step["data"].get("passed_count", 0),
                "total_count": step["data"].get("total_count", 0),
                "results": step["data"]["results"][:5],
            }
            sc["layout"] = "center"
        elif math_or_code:
            sc["visual_type"] = step_vis_type
            sc["visual_params"] = step_vis_params
            card_expl = _clean_card_text(clean_expl, 360)
            sc["text_callout"] = f"{math_or_code}\n{card_expl}" if card_expl else math_or_code
            sc["layout"] = "split"
        else:
            sc["visual_type"] = step_vis_type
            sc["visual_params"] = step_vis_params
            sc["text_callout"] = _clean_card_text(clean_expl or plain_title, 380)
            sc["layout"] = "split"

        scenes.append(sc)

    # 4. CLEAN TAKEAWAY (Everything clears except final answer + 1-line summary)
    final_ans = result_dict.get("final_answer")
    if isinstance(final_ans, dict):
        ans_str = f"{final_ans.get('function', '')}: {final_ans.get('sample_input')} -> {final_ans.get('sample_output')}"
    else:
        ans_str = str(final_ans) if final_ans is not None else "Solved"

    one_liner = ver.get("summary") or f"Final answer: {ans_str}"
    scenes.append({
        "phase_label": "4 • Clean Takeaway",
        "title": "How the Engine Confirmed the Answer",
        "text_callout": f"{ans_str}\n{_clean_card_text(one_liner, 340)}",
        "caption": _short_caption(one_liner),
        "narration": _full_narration(f"To wrap up, the engine reached {ans_str}. {one_liner}"),
        "layout": "center",
        "routine": True,
    })

    return video_title, scenes
