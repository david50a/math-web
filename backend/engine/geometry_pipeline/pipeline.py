import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from .models import GeometryProblemModel, GeometrySolveResponse, ProofStep, SubQuestionSolution
from .nlp_parser import parse_geometry_question
from .solver_engine import solve_generic_geometry_problem
from .diagram_builder import build_diagram_for_problem
from .validator import validate_geometry_solution
from .explainer import generate_teacher_insights


async def _try_llm_multi_section_solve(
    model: GeometryProblemModel,
    api_key: Optional[str] = None,
) -> Optional[Tuple[List[SubQuestionSolution], List[ProofStep], Dict[str, Any]]]:
    """
    Structured LLM fallback for novel symbolic/parametric multi-section geometry problems
    that exceed deterministic rule coverage. Only invoked when needs_llm_fallback is True
    and an API key is configured.
    """
    nvidia_key = api_key or os.environ.get("NVIDIA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not nvidia_key and not gemini_key:
        return None

    sections_desc = "\n".join(
        f"- Part ({q.get('part_id', '?')}): {q.get('prompt', '')}"
        for q in model.target_questions
    )
    prompt = (
        "You are an expert Euclidean & Analytic Geometry Olympiad solver.\n"
        "Solve EVERY section of the following multi-section geometry problem rigorously.\n"
        "Return ONLY valid JSON with this exact schema:\n"
        '{"parts": [{"part_id": "a", "title": "Part a: ...", "prompt": "...", '
        '"answer_latex": "...", "answer_summary": "...", '
        '"steps": [{"claim": "...", "latex": "...", "justification": "...", "theorem": "..."}]}]}\n\n'
        f"Problem:\n{model.raw_question}\n\n"
        f"Detected Sections:\n{sections_desc}"
    )

    raw_text = ""
    try:
        import httpx
        if nvidia_key:
            base_url = "https://integrate.api.nvidia.com/v1/chat/completions" if os.environ.get("NVIDIA_API_KEY") or (api_key and not api_key.startswith("sk-")) else "https://api.openai.com/v1/chat/completions"
            model_name = "meta/llama-3.3-70b-instruct" if "nvidia" in base_url else "gpt-4o-mini"
            async with httpx.AsyncClient(timeout=35.0) as client:
                resp = await client.post(
                    base_url,
                    headers={"Authorization": f"Bearer {nvidia_key}", "Content-Type": "application/json"},
                    json={
                        "model": model_name,
                        "temperature": 0.1,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                if resp.status_code == 200:
                    raw_text = resp.json()["choices"][0]["message"]["content"]
        elif gemini_key:
            async with httpx.AsyncClient(timeout=35.0) as client:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                if resp.status_code == 200:
                    raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None

    if not raw_text:
        return None

    try:
        m_json = re.search(r'\{[\s\S]*\}', raw_text)
        if not m_json:
            return None
        parsed = json.loads(m_json.group(0))
        raw_parts = parsed.get("parts") or []
        if not raw_parts:
            return None

        parts: List[SubQuestionSolution] = []
        all_steps: List[ProofStep] = []
        step_num = 1
        theorems: List[str] = []

        for rp in raw_parts:
            pid = str(rp.get("part_id", "a"))
            p_steps: List[ProofStep] = []
            for st in rp.get("steps") or []:
                thm = st.get("theorem") or "Geometric Deduction"
                if thm not in theorems:
                    theorems.append(thm)
                ps = ProofStep(
                    step_num=step_num,
                    part=pid,
                    claim=str(st.get("claim", "")),
                    latex=str(st.get("latex", "")),
                    justification=str(st.get("justification", "")),
                    theorem=thm,
                )
                p_steps.append(ps)
                all_steps.append(ps)
                step_num += 1
            parts.append(
                SubQuestionSolution(
                    part_id=pid,
                    title=str(rp.get("title", f"Part {pid}")),
                    prompt=str(rp.get("prompt", "")),
                    answer_latex=str(rp.get("answer_latex", "")),
                    answer_summary=str(rp.get("answer_summary", "")),
                    steps=p_steps,
                )
            )

        ctx = {
            "multi_section": True,
            "section_count": len(parts),
            "llm_assisted": True,
            "shape_type": model.shape_type.lower().replace(" ", "_"),
            "inferred_theorems": theorems or ["Euclidean Geometry"],
        }
        return parts, all_steps, ctx
    except Exception:
        return None


async def run_geometry_pipeline(question: str, api_key: Optional[str] = None) -> GeometrySolveResponse:
    """
    Executes the complete geometry pipeline:
    React Frontend -> FastAPI Backend -> Natural Language Parser -> Geometry Problem Model
    -> Diagram Builder & Solver Engine -> Validation Engine -> Solution Explanation -> Structured JSON.
    """
    start_time = time.perf_counter()

    # 1. Natural Language Parser -> Geometry Problem Model
    problem_model = await parse_geometry_question(question, api_key=api_key)

    # 2. Solver Engine -> Calculations & Proof Steps
    parts, all_steps, calc_context = solve_generic_geometry_problem(problem_model)

    # 2b. Optional structured LLM enhancement for novel symbolic multi-section problems
    if calc_context.get("needs_llm_fallback"):
        llm_res = await _try_llm_multi_section_solve(problem_model, api_key=api_key)
        if llm_res is not None:
            parts, all_steps, calc_context = llm_res

    # 3. Diagram Builder -> SVG Primitives & Coordinates
    diagram = build_diagram_for_problem(problem_model, calc_context)

    # 4. Validation Engine -> Checks & Consistency
    validation = validate_geometry_solution(calc_context, all_steps)

    # 5. Solution Explanation -> Teacher Insights & Socratic Dialogue
    teacher = generate_teacher_insights(problem_model, calc_context)

    execution_time = (time.perf_counter() - start_time) * 1000.0

    return GeometrySolveResponse(
        problem_model=problem_model,
        diagram=diagram,
        parts=parts,
        all_steps=all_steps,
        validation=validation,
        teacher=teacher,
        execution_time_ms=round(execution_time, 2)
    )
