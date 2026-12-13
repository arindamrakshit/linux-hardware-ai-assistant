"""Provider-independent LLM service with Ollama primary and optional cloud fallback."""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import LLMServiceError


@dataclass
class LLMToolCall:
    """Normalized structured tool call requested by an LLM."""

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    """Normalized LLM chat completion response."""

    content: str
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    model: str = ""
    provider: str = ""


class LLMProvider(ABC):
    """Abstract base class for conversational LLM providers."""

    provider_name: str = "abstract"

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Send messages and optional tool schemas to the LLM."""


class OllamaProvider(LLMProvider):
    """Local Ollama provider using /api/chat with structured function calling."""

    provider_name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.1,
            },
        }
        if tools:
            payload["tools"] = tools

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise LLMServiceError(
                f"Ollama request timed out after {self.timeout:.0f}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMServiceError(
                f"Cannot reach Ollama at {self.base_url}: {exc}"
            ) from exc

        if resp.status_code != 200:
            raise LLMServiceError(
                f"Ollama returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        msg = data.get("message", {})
        raw_calls = msg.get("tool_calls") or []
        parsed_calls: list[LLMToolCall] = []

        for idx, tc in enumerate(raw_calls):
            fn = tc.get("function", {})
            name = fn.get("name")
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            if name:
                parsed_calls.append(
                    LLMToolCall(
                        id=str(tc.get("id") or f"call_{idx}"),
                        name=str(name),
                        arguments=args if isinstance(args, dict) else {},
                    )
                )

        return LLMResponse(
            content=str(msg.get("content") or "").strip(),
            tool_calls=parsed_calls,
            model=str(data.get("model") or self.model),
            provider=self.provider_name,
        )


class CloudOpenAIProvider(LLMProvider):
    """Optional OpenAI-compatible cloud fallback (disabled unless explicitly configured)."""

    provider_name = "cloud"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 45.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
        }
        if tools:
            payload["tools"] = tools

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise LLMServiceError(f"Cloud LLM request failed: {exc}") from exc

        if resp.status_code != 200:
            raise LLMServiceError(
                f"Cloud LLM returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message", {})
        parsed_calls: list[LLMToolCall] = []
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function", {})
            args_raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
            except json.JSONDecodeError:
                args = {}
            if fn.get("name"):
                parsed_calls.append(
                    LLMToolCall(
                        id=str(tc.get("id") or f"cloud_call_{idx}"),
                        name=str(fn["name"]),
                        arguments=args if isinstance(args, dict) else {},
                    )
                )

        return LLMResponse(
            content=str(msg.get("content") or "").strip(),
            tool_calls=parsed_calls,
            model=str(data.get("model") or self.model),
            provider=self.provider_name,
        )


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Select primary Ollama provider, or optional cloud provider only if configured."""
    if (
        settings.cloud_llm_enabled
        and settings.cloud_llm_base_url
        and settings.cloud_llm_api_key
        and settings.cloud_llm_model
    ):
        return CloudOpenAIProvider(
            base_url=settings.cloud_llm_base_url,
            api_key=settings.cloud_llm_api_key,
            model=settings.cloud_llm_model,
        )
    return OllamaProvider(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout=settings.ollama_timeout_seconds,
    )
