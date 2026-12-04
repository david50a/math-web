import json
import os
import re
from typing import Any, Dict, Optional

try:
    import dotenv
    _BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    dotenv.load_dotenv(os.path.join(_BACKEND_DIR, ".env"))
except Exception:
    pass


def strip_json_fences(raw: str) -> str:
    s = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL).strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, re.DOTALL)
    if m:
        return m.group(1)
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        return s[start : end + 1]
    return s


def call_llm_json(
    prompt: str,
    system_prompt: str = "You are Axiom, a rigorous multi-domain reasoning engine. Output ONLY valid JSON.",
    timeout: float = 12.0,
) -> Optional[Dict[str, Any]]:
    """
    Shared JSON LLM helper using backend environment configuration
    (NVIDIA_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY / OLLAMA_ENABLED).
    Returns None cleanly if no key is configured or the call fails.
    """
    if os.environ.get("SKIP_REMOTE_LLM") in ("1", "true", "True"):
        return None

    nvidia_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if nvidia_key:
        try:
            from openai import OpenAI
            base_url = os.environ.get("NVIDIA_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or "https://integrate.api.nvidia.com/v1"
            model = os.environ.get("NVIDIA_MODEL") or os.environ.get("AXIOM_LLM_MODEL") or "nvidia/nemotron-3.5-lightning-30b-a3b"
            client = OpenAI(base_url=base_url, api_key=nvidia_key, timeout=timeout, max_retries=0)
            kwargs: Dict[str, Any] = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,
                "max_tokens": 1800,
            }
            if "integrate.api.nvidia.com" in base_url:
                kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
            resp = client.chat.completions.create(**kwargs)
            txt = resp.choices[0].message.content or ""
            return json.loads(strip_json_fences(txt))
        except Exception as exc:
            print(f"[core.llm_client] OpenAI/NVIDIA error: {exc}")

    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"{system_prompt}\n\n{prompt}",
            )
            txt = getattr(resp, "text", "") or ""
            return json.loads(strip_json_fences(txt))
        except Exception as exc:
            print(f"[core.llm_client] Gemini error: {exc}")

    if os.environ.get("OLLAMA_ENABLED") == "true":
        try:
            import httpx
            ollama_model = os.environ.get("OLLAMA_MODEL", "llama3")
            r = httpx.post(
                "http://localhost:11434/api/chat",
                json={
                    "model": ollama_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "stream": False,
                    "format": "json",
                },
                timeout=6.0,
            )
            if r.status_code == 200:
                content = r.json().get("message", {}).get("content", "")
                if content:
                    return json.loads(strip_json_fences(content))
        except Exception:
            pass

    return None
