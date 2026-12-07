"""
Provider-independent LLM adapter supporting local Ollama models and cloud
providers (OpenAI/NVIDIA-compatible, Google Gemini) with Pydantic-validated
structured JSON output and graceful fallback when offline/unavailable.
"""

from __future__ import annotations

import json
import os
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from ..config import VideoEngineConfig, get_video_config

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None  # type: ignore[assignment]

try:
    from google import genai
except ImportError:
    genai = None  # type: ignore[assignment]


TModel = TypeVar("TModel", bound=BaseModel)


def extract_json_object(raw_text: str) -> str:
    """Strips markdown fences and thinking tags to extract a JSON object string."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text or "", flags=re.DOTALL).strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if m:
        return m.group(1)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


class LLMProvider(ABC):
    """Abstract interface for any local or cloud LLM backend."""

    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Returns True if credentials or local endpoint configuration exists."""

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        timeout: float = 15.0,
        json_mode: bool = False,
    ) -> Optional[str]:
        """Generates a text completion or returns None if unavailable/failed."""


class OllamaLLMProvider(LLMProvider):
    """Local Ollama provider (`http://127.0.0.1:11434/api/chat`)."""

    name = "ollama"

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None) -> None:
        cfg = get_video_config()
        self.base_url = (base_url or cfg.ollama_base_url).rstrip("/")
        self.model = model or cfg.ollama_model

    def is_configured(self) -> bool:
        return os.getenv("OLLAMA_ENABLED", "true").lower() not in ("0", "false", "no")

    def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        timeout: float = 15.0,
        json_mode: bool = False,
    ) -> Optional[str]:
        if not self.is_configured():
            return None
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": temperature},
        }
        if json_mode:
            payload["format"] = "json"
        try:
            resp = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                content = (data.get("message") or {}).get("content")
                return str(content).strip() if content else None
        except Exception:
            return None
        return None


class OpenAICompatibleLLMProvider(LLMProvider):
    """Cloud OpenAI / NVIDIA NIM / custom OpenAI-compatible provider."""

    name = "openai_compatible"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        self.api_key = api_key or os.getenv("NVIDIA_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
        self.base_url = base_url or os.getenv("NVIDIA_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://integrate.api.nvidia.com/v1"
        self.model = model or os.getenv("NVIDIA_MODEL") or os.getenv("OPENAI_MODEL") or "nvidia/nemotron-3.5-lightning-30b-a3b"

    def is_configured(self) -> bool:
        return bool(self.api_key and OpenAI is not None)

    def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        timeout: float = 20.0,
        json_mode: bool = False,
    ) -> Optional[str]:
        if not self.is_configured():
            return None
        try:
            client = OpenAI(base_url=self.base_url, api_key=self.api_key, timeout=timeout, max_retries=0)
            kwargs: Dict[str, Any] = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": temperature,
                "max_tokens": 2000,
            }
            if "integrate.api.nvidia.com" in self.base_url:
                kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
            resp = client.chat.completions.create(**kwargs)
            content = resp.choices[0].message.content if resp.choices else None
            return str(content).strip() if content else None
        except Exception:
            return None


class GeminiLLMProvider(LLMProvider):
    """Cloud Google Gemini provider."""

    name = "gemini"

    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or ""
        self.model = model

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key != "MY_GEMINI_API_KEY" and genai is not None)

    def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        timeout: float = 20.0,
        json_mode: bool = False,
    ) -> Optional[str]:
        if not self.is_configured():
            return None
        try:
            client = genai.Client(api_key=self.api_key)
            resp = client.models.generate_content(
                model=self.model,
                contents=f"{system_prompt}\n\n{prompt}",
            )
            txt = getattr(resp, "text", None)
            return str(txt).strip() if txt else None
        except Exception:
            return None


class LLMAdapter:
    """
    Provider-independent orchestrator across local Ollama and cloud LLMs.
    Supports dependency injection of custom providers for testing and extension.
    """

    def __init__(
        self,
        providers: Optional[List[LLMProvider]] = None,
        config: Optional[VideoEngineConfig] = None,
        disable_remote: Optional[bool] = None,
    ) -> None:
        self.config = config or get_video_config()
        self.disable_remote = (
            disable_remote
            if disable_remote is not None
            else os.getenv("SKIP_REMOTE_LLM", "").lower() in ("1", "true", "yes")
        )
        if providers is not None:
            self.providers = providers
        else:
            # Prefer local Ollama first if explicitly requested, else cloud -> Ollama
            prefer_local = os.getenv("THETAWISE_PREFER_LOCAL_LLM", "true").lower() in ("1", "true", "yes")
            local_p = OllamaLLMProvider(base_url=self.config.ollama_base_url, model=self.config.ollama_model)
            cloud_ps: List[LLMProvider] = [OpenAICompatibleLLMProvider(), GeminiLLMProvider()]
            self.providers = ([local_p] + cloud_ps) if prefer_local else (cloud_ps + [local_p])

    def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        timeout: float = 12.0,
    ) -> tuple[Optional[str], str]:
        """Returns (response_text, provider_name) or (None, 'unavailable')."""
        if self.disable_remote:
            return None, "disabled"
        for provider in self.providers:
            if not provider.is_configured():
                continue
            out = provider.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                timeout=timeout,
                json_mode=False,
            )
            if out:
                return out, provider.name
        return None, "unavailable"

    def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        schema: Type[TModel],
        temperature: float = 0.1,
        timeout: float = 15.0,
    ) -> tuple[Optional[TModel], str]:
        """
        Generates JSON from the first available LLM provider and validates it
        strictly against the target Pydantic `schema`.
        """
        if self.disable_remote:
            return None, "disabled"
        for provider in self.providers:
            if not provider.is_configured():
                continue
            raw = provider.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                timeout=timeout,
                json_mode=True,
            )
            if not raw:
                continue
            try:
                json_str = extract_json_object(raw)
                parsed = json.loads(json_str)
                validated = schema.model_validate(parsed)
                return validated, provider.name
            except (json.JSONDecodeError, ValidationError, ValueError):
                continue
        return None, "unavailable"
