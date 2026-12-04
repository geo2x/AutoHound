# AutoHound © 2026 Gordon Prescott

"""
Pluggable LLM backends for AutoHound.

AutoHound's reasoning does not care *which* model answers — only that it gets a
completion back. Offensive tooling should never be hard-wired to a single hosted
model that can refuse mid-engagement, so AutoHound speaks to two API shapes and
lets the operator pick the model that fits their authorized lab:

* ``AnthropicBackend``        — Claude (Anthropic Messages API).
* ``OpenAICompatibleBackend`` — any OpenAI ``/chat/completions`` server:
                                Ollama, LM Studio / vLLM / llama.cpp (local),
                                xAI Grok, Moonshot Kimi, OpenAI, OpenRouter, …

Model ids go stale fast, so every backend queries the provider's model list and
selects the newest available, falling back to a provider alias only if listing
is not possible. The operator can always pin an exact model with ``--model``.
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from typing import Any

from anthropic import Anthropic

from autohound.constants import DEFAULT_MODEL, LLM_API_TIMEOUT, LLM_MAX_TOKENS

logger = logging.getLogger(__name__)


class RefusalError(RuntimeError):
    """Raised when a model declines to answer (e.g. a safety classifier refusal)."""


class BackendError(RuntimeError):
    """Raised when a backend HTTP call fails or returns an unexpected shape."""


def _http_json(
    url: str,
    headers: dict[str, str],
    timeout: float,
    payload: dict[str, Any] | None = None,
) -> Any:
    """Minimal stdlib JSON GET/POST (no third-party HTTP dependency).

    GET when ``payload`` is None, POST otherwise. Returns the parsed JSON body.
    """
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    method = "POST" if data else "GET"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:  # noqa: S310 - configured URL
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise BackendError(f"HTTP {e.code} from {url}: {body}") from e
    except urllib.error.URLError as e:
        raise BackendError(f"Could not reach {url}: {e.reason}") from e


class LLMBackend(ABC):
    """Abstract reasoning backend. Implementations return plain text completions."""

    #: Short backend id, e.g. "claude" or "grok".
    name: str = "backend"
    #: Resolved model id actually in use.
    model: str = ""

    @abstractmethod
    def complete(self, system: str, user: str, effort: str = "medium") -> str:
        """Return the model's text response to a (system, user) prompt pair."""
        raise NotImplementedError


# --------------------------------------------------------------------------- #
# Anthropic / Claude
# --------------------------------------------------------------------------- #
class AnthropicBackend(LLMBackend):
    """Claude via the Anthropic Messages API (SDK 2.x / API 2026-10-21+)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int = LLM_MAX_TOKENS,
    ) -> None:
        resolved_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not resolved_key:
            raise ValueError(
                "Anthropic API key required. Set ANTHROPIC_API_KEY or pass --api-key."
            )
        self.name = "claude"
        self.client = Anthropic(api_key=resolved_key)
        self.max_tokens = max_tokens
        self.model = model or self._detect_best_model()

    def complete(self, system: str, user: str, effort: str = "medium") -> str:
        # NOTE: temperature/top_p/top_k were removed from the Messages API
        # (2026-10-21); creativity is controlled via output_config.effort.
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            output_config={"effort": effort},
            system=system,
            messages=[{"role": "user", "content": user}],
        )

        if getattr(response, "stop_reason", None) == "refusal":
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None) if details else None
            raise RefusalError(
                "The model declined to complete this request"
                + (f" (category: {category})" if category else "")
                + ". Claude's hosted safety classifier refuses some offensive "
                "security content even in authorized contexts. Point AutoHound at "
                "a different backend with e.g. --backend ollama / grok / kimi, or "
                "run a local model, for authorized red-team generation."
            )

        text = self._response_text(response)
        if not text:
            raise ValueError("Claude returned no text content in its response")
        return text

    def _detect_best_model(self) -> str:
        """Pick the most capable model available to this key; fall back to DEFAULT_MODEL."""
        try:
            models = self.client.models.list()
            available = [m.id for m in models.data]
            if not available:
                raise ValueError("no models returned from API")
            best = max(available, key=self._score_model)
            logger.info(f"Claude models available: {available}")
            print(f"[autohound] selected model: {best}")
            return best
        except Exception as e:  # noqa: BLE001 - detection must never hard-fail
            print(f"[autohound] model detection failed: {e}")
            print(f"[autohound] falling back to {DEFAULT_MODEL}")
            return DEFAULT_MODEL

    @staticmethod
    def _score_model(model_id: str) -> int:
        """Score a Claude model id by capability (higher is better, generation-driven)."""
        m = model_id.lower()
        if "opus" in m or "mythos" in m:
            tier = 40
        elif "fable" in m:
            tier = 35
        elif "sonnet" in m:
            tier = 25
        elif "haiku" in m or "instant" in m:
            tier = 5
        else:
            tier = 15
        nums = re.findall(r"-(\d+)", m)
        generation = int(nums[0]) if nums else 0
        minor = int(nums[1]) if len(nums) > 1 else 0
        return generation * 1000 + minor * 100 + tier

    @staticmethod
    def _response_text(response: Any) -> str:
        """Concatenate the text of all text blocks (adaptive thinking may prepend others)."""
        parts = []
        for block in getattr(response, "content", []) or []:
            if getattr(block, "type", None) == "text" or hasattr(block, "text"):
                text = getattr(block, "text", None)
                if text:
                    parts.append(text)
        return "\n".join(parts).strip()


# --------------------------------------------------------------------------- #
# OpenAI-compatible (Ollama / local / Grok / Kimi / OpenAI / OpenRouter / …)
# --------------------------------------------------------------------------- #
class OpenAICompatibleBackend(LLMBackend):
    """Any server exposing OpenAI's ``/chat/completions`` + ``/models`` endpoints."""

    def __init__(
        self,
        base_url: str,
        api_key: str | None = None,
        model: str | None = None,
        name: str = "openai",
        default_model: str | None = None,
        max_tokens: int = LLM_MAX_TOKENS,
        timeout: float = LLM_API_TIMEOUT,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or ""  # local servers (Ollama) need no key
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.model = model or self._detect_model(default_model)

    # -- HTTP helpers -------------------------------------------------------- #
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _list_models(self) -> list[dict[str, Any]]:
        data = _http_json(f"{self.base_url}/models", self._headers(), self.timeout)
        return data.get("data", []) or []

    # -- model selection ----------------------------------------------------- #
    def _detect_model(self, default_model: str | None) -> str:
        """List provider models and pick the newest; fall back to a preset alias."""
        try:
            models = self._list_models()
            if models:
                best = self._pick_newest(models)
                logger.info(f"{self.name} models available: {[m.get('id') for m in models]}")
                print(f"[autohound] selected model: {best}")
                return best
        except Exception as e:  # noqa: BLE001 - listing is best-effort
            logger.debug(f"model listing failed for {self.name}: {e}")

        if default_model:
            print(f"[autohound] using default model for {self.name}: {default_model}")
            return default_model
        raise ValueError(
            f"Could not list models from {self.base_url} and no default is known for "
            f"'{self.name}'. Pass an explicit --model."
        )

    @staticmethod
    def _pick_newest(models: list[dict[str, Any]]) -> str:
        """Choose the newest model id: by 'created' timestamp, else by version numbers."""
        if any(m.get("created") for m in models):
            return max(models, key=lambda m: m.get("created") or 0)["id"]

        def version_key(model: dict[str, Any]) -> tuple[int, ...]:
            nums = re.findall(r"\d+", str(model.get("id", "")))
            return tuple(int(n) for n in nums) if nums else (0,)

        return max(models, key=version_key)["id"]

    # -- completion ---------------------------------------------------------- #
    def complete(self, system: str, user: str, effort: str = "medium") -> str:
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        data = _http_json(
            f"{self.base_url}/chat/completions",
            self._headers(),
            self.timeout,
            payload=payload,
        )
        try:
            text = (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, TypeError) as e:
            raise ValueError(f"Unexpected response shape from {self.name}: {data}") from e
        if not text:
            raise ValueError(f"{self.name} returned no text content in its response")
        return text


# --------------------------------------------------------------------------- #
# Factory
# --------------------------------------------------------------------------- #
# Presets for the OpenAI-compatible providers. `default_model` is only a last
# resort when the provider's model list cannot be fetched.
OPENAI_COMPATIBLE_PRESETS: dict[str, dict[str, Any]] = {
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "key_env": None,
        "default_model": None,  # entirely up to what the user has pulled locally
    },
    "local": {  # alias for a generic local OpenAI-compatible server
        "base_url": "http://localhost:11434/v1",
        "key_env": None,
        "default_model": None,
    },
    "grok": {
        "base_url": "https://api.x.ai/v1",
        "key_env": "XAI_API_KEY",
        "default_model": "grok-4",  # xAI tracks latest; listing overrides this
    },
    "kimi": {
        "base_url": "https://api.moonshot.ai/v1",
        "key_env": "MOONSHOT_API_KEY",
        "default_model": "kimi-latest",  # Moonshot alias for newest Kimi
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "key_env": "OPENAI_API_KEY",
        "default_model": None,
    },
}

BACKEND_CHOICES = ["claude", *OPENAI_COMPATIBLE_PRESETS.keys()]


def build_backend(
    backend: str = "claude",
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
) -> LLMBackend:
    """
    Construct a reasoning backend by name.

    Args:
        backend:  one of BACKEND_CHOICES ("claude", "ollama", "local", "grok",
                  "kimi", "openai").
        model:    exact model id to pin, or None to auto-detect the newest.
        api_key:  explicit key; otherwise read from the provider's env var.
        base_url: override the provider base URL (useful for self-hosted / proxies).
    """
    backend = (backend or "claude").lower()

    if backend == "claude":
        return AnthropicBackend(api_key=api_key, model=model)

    if backend not in OPENAI_COMPATIBLE_PRESETS:
        raise ValueError(
            f"Unknown backend '{backend}'. Choose one of: {', '.join(BACKEND_CHOICES)}."
        )

    preset = OPENAI_COMPATIBLE_PRESETS[backend]
    key_env = preset["key_env"]
    resolved_key = api_key or (os.getenv(key_env) if key_env else None)
    return OpenAICompatibleBackend(
        base_url=base_url or preset["base_url"],
        api_key=resolved_key,
        model=model,
        name=backend,
        default_model=preset["default_model"],
    )
