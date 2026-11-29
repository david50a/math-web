import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple


def _strip_json_fences(raw: str) -> str:
    s = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, re.DOTALL)
    if m:
        return m.group(1)
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        return s[start : end + 1]
    return s


def _call_llm_json(prompt: str) -> Optional[Dict[str, Any]]:
    """
    Uses the same environment keys as the rest of the backend
    (NVIDIA_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY) to synthesize structured JSON.
    Returns None cleanly if no key is configured or the call fails.
    """
    nvidia_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if nvidia_key:
        try:
            from openai import OpenAI
            base_url = os.environ.get("OPENAI_BASE_URL", "https://integrate.api.nvidia.com/v1")
            model = os.environ.get("AXIOM_LLM_MODEL", "meta/llama-3.1-70b-instruct")
            client = OpenAI(base_url=base_url, api_key=nvidia_key, timeout=15.0)
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=1400,
            )
            txt = resp.choices[0].message.content or ""
            return json.loads(_strip_json_fences(txt))
        except Exception as exc:
            print(f"[programming.synthesizer] OpenAI/NVIDIA error: {exc}")

    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            txt = getattr(resp, "text", "") or ""
            return json.loads(_strip_json_fences(txt))
        except Exception as exc:
            print(f"[programming.synthesizer] Gemini error: {exc}")

    return None


def synthesize_programming_solution(problem_text: str) -> Optional[Dict[str, Any]]:
    """
    Attempts LLM-assisted structured synthesis for unseen programming problems.
    The returned Python code is ALWAYS validated by AST sandbox + isolated subprocess
    tests before being accepted by engine.py.
    """
    prompt = f"""You are Axiom, a rigorous algorithmic problem solver.
Solve the following programming problem and return ONLY valid JSON with these exact keys:
{{
  "title": "short title",
  "function_name": "valid_python_identifier",
  "params": ["arg1"],
  "return_type": "type hint string",
  "pattern_name": "algorithmic pattern name",
  "approach_summary": "1-2 sentence explanation of the optimal strategy",
  "rejected_naive": "1 sentence explaining a slower naive approach",
  "invariants": ["key invariant"],
  "steps_outline": ["step 1", "step 2", "step 3"],
  "expected_time": "O(...)",
  "expected_space": "O(...)",
  "code": "pure Python function using only standard builtins or typing/math/collections, no file/network/os/eval",
  "test_cases": [
    {{"inputs": [[1, 2, 3]], "expected": 3, "label": "standard"}},
    {{"inputs": [[]], "expected": null, "label": "empty"}}
  ],
  "checkpoint_prompt": "A Socratic question asking the student about the key insight before showing code",
  "checkpoint_expected": ["keyword1", "keyword2"],
  "checkpoint_choices": ["Optimal choice", "Suboptimal choice"],
  "checkpoint_hint": "Helpful nudge",
  "checkpoint_reveal": "Concise reveal explanation"
}}

Problem:
{problem_text}
"""
    data = _call_llm_json(prompt)
    if not isinstance(data, dict):
        return None
    if not data.get("code") or not data.get("function_name") or not data.get("test_cases"):
        return None
    return data
