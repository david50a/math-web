from typing import Any, Dict, List, Tuple


def _trim_code_for_slide(code: str, max_lines: int = 14) -> str:
    lines = [ln.rstrip() for ln in (code or "").splitlines() if ln.strip() or True]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + ["    # ..."]
    return "\n".join(lines)


def domain_result_to_manim_scenes(result_dict: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Converts a unified Axiom DomainResult dict (programming, physics, logic, math)
    into Manim scene dicts compatible with render_word_problem_manim().
    """
    domain = str(result_dict.get("domain", "axiom")).upper()
    meta = result_dict.get("metadata") or {}
    title_hint = meta.get("title") or result_dict.get("problem_text", "Axiom Reasoning")
    if len(title_hint) > 62:
        title_hint = title_hint[:59].rstrip() + "..."
    video_title = f"{domain.title()}: {title_hint}"

    scenes: List[Dict[str, Any]] = []
    for step in result_dict.get("steps", []):
        kind = step.get("kind", "text")
        math_or_code = step.get("math_or_code", "") or ""
        explanation = (step.get("explanation") or "").strip()
        narration = explanation.replace("\n", " ")
        if len(narration) > 210:
            narration = narration[:207].rstrip() + "..."

        sc: Dict[str, Any] = {
            "phase_label": f"{domain} • STEP {step.get('index', len(scenes) + 1)}",
            "title": step.get("title", "Reasoning Step"),
            "narration": narration or step.get("title", ""),
        }

        if kind == "code" and math_or_code:
            sc["code_callout"] = _trim_code_for_slide(math_or_code)
            sc["narration"] = f"Here is the generated Python implementation. {narration}"[:210]
        elif kind == "latex" and math_or_code:
            # Take up to first 2 lines if multi-line proof to keep Manim TeX clean
            latex_lines = [ln.strip() for ln in math_or_code.split(r"\\") if ln.strip()]
            sc["latex_callout"] = r" \\ ".join(latex_lines[:4]) if len(latex_lines) > 1 else math_or_code
        elif kind == "table" and isinstance(step.get("data"), dict) and step["data"].get("headers"):
            sc["visual_type"] = "truth_table"
            sc["visual_params"] = {
                "headers": step["data"]["headers"][:6],
                "rows": step["data"].get("rows", [])[:5],
            }
        elif kind == "test_report" and isinstance(step.get("data"), dict) and step["data"].get("results"):
            sc["visual_type"] = "test_table"
            sc["visual_params"] = {
                "passed_count": step["data"].get("passed_count", 0),
                "total_count": step["data"].get("total_count", 0),
                "results": step["data"]["results"][:5],
            }
        elif math_or_code:
            sc["text_callout"] = math_or_code

        scenes.append(sc)

    # Final verification & answer scene
    ver = result_dict.get("verification") or {}
    final_ans = result_dict.get("final_answer")
    if isinstance(final_ans, dict):
        ans_str = f"{final_ans.get('function', '')}: {final_ans.get('sample_input')} -> {final_ans.get('sample_output')}"
    else:
        ans_str = str(final_ans) if final_ans is not None else "Completed"

    complexity = result_dict.get("complexity")
    extra_line = f" (Time {complexity['time']}, Space {complexity['space']})" if complexity else ""
    scenes.append(
        {
            "phase_label": "VERIFIED" if ver.get("verified") else "SUMMARY",
            "title": "Verified Result" if ver.get("verified") else "Summary",
            "text_callout": f"Answer: {ans_str}{extra_line}",
            "narration": ver.get("summary") or f"Final result: {ans_str}.",
        }
    )

    return video_title, scenes
