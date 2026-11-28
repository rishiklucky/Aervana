"""Structured Gemini API client using google-genai async transport and ordered fallback."""

import asyncio
import logging
from time import monotonic
from typing import Any, List, Optional, Type

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import Settings

logger = logging.getLogger(__name__)

_AUTH_FATAL_MARKERS = ("API_KEY_INVALID", "INVALID_ARGUMENT: API key", "UNAUTHENTICATED", "401")
_GENAI_CLIENTS: dict[str, Any] = {}


def _supports_thinking_level(model_name: str) -> bool:
    """Apply low thinking latency budget on Gemini 3+/4 non-lite reasoning models."""
    lower = model_name.lower()
    if "lite" in lower:
        return False
    return lower.startswith("gemini-4") or lower.startswith("gemini-3")


class GeminiClient:
    """Wrapper around official google-genai SDK enforcing structured JSON and ordered model fallback."""

    def __init__(self, settings: Settings, client_override: Optional[Any] = None) -> None:
        self._settings = settings
        self._api_key = (settings.gemini_api_key or "").strip()
        self._model_chain: List[str] = settings.gemini_model_chain
        self._model = self._model_chain[0]
        self._client_override = client_override
        self.last_used_model: Optional[str] = None
        self.last_attempted_models: List[str] = []

    @property
    def is_configured(self) -> bool:
        return bool(self._client_override is not None or self._api_key)

    @property
    def model_chain(self) -> List[str]:
        return list(self._model_chain)

    def _get_client(self) -> Any:
        if self._client_override is not None:
            return self._client_override
        cached = _GENAI_CLIENTS.get(self._api_key)
        if cached is not None:
            return cached
        # Google API requires timeout >= 10000ms (10s) when HttpOptions timeout is specified
        client = genai.Client(
            api_key=self._api_key,
            http_options=types.HttpOptions(timeout=10000),
        )
        if len(_GENAI_CLIENTS) < 8:
            _GENAI_CLIENTS[self._api_key] = client
        return client

    async def _invoke_model(
        self,
        *,
        client: Any,
        model_name: str,
        user_prompt: str,
        config: types.GenerateContentConfig,
    ) -> Any:
        """Use native async google-genai client when available, or thread fallback for test doubles."""
        aio_models = getattr(getattr(client, "aio", None), "models", None)
        if aio_models is not None and hasattr(aio_models, "generate_content"):
            return await aio_models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=config,
            )
        return await asyncio.to_thread(
            client.models.generate_content,
            model=model_name,
            contents=user_prompt,
            config=config,
        )

    async def generate_structured_json(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: Type[BaseModel],
        max_output_tokens: int = 1600,
        temperature: float = 0.2,
        per_model_timeout_seconds: float = 9.0,
        total_timeout_seconds: float = 28.0,
    ) -> Optional[BaseModel]:
        """Request schema-bound JSON iterating through Gemini fallback models until one succeeds."""
        self.last_used_model = None
        self.last_attempted_models = []

        if not self.is_configured:
            return None

        client = self._get_client()
        resolved_tokens = max(max_output_tokens, 2400)
        deadline = monotonic() + total_timeout_seconds

        for idx, model_name in enumerate(self._model_chain):
            remaining = deadline - monotonic()
            if remaining <= 0.3:
                logger.warning("Gemini fallback budget exhausted before trying remaining model(s).")
                break

            self.last_attempted_models.append(model_name)
            call_timeout = min(per_model_timeout_seconds, remaining)

            config_kwargs: dict[str, Any] = {
                "system_instruction": system_instruction,
                "temperature": temperature,
                "max_output_tokens": resolved_tokens,
                "response_mime_type": "application/json",
                "response_schema": response_schema,
            }
            if _supports_thinking_level(model_name):
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="low")
            config = types.GenerateContentConfig(**config_kwargs)

            try:
                response = await asyncio.wait_for(
                    self._invoke_model(
                        client=client,
                        model_name=model_name,
                        user_prompt=user_prompt,
                        config=config,
                    ),
                    timeout=call_timeout,
                )
                raw_text = getattr(response, "text", None)
                if not raw_text:
                    logger.warning("Gemini model %s returned empty text; advancing fallback.", model_name)
                    continue

                parsed = response_schema.model_validate_json(raw_text)
                self.last_used_model = model_name
                return parsed

            except Exception as exc:
                err_str = str(exc)
                if any(marker in err_str for marker in _AUTH_FATAL_MARKERS):
                    logger.warning("Gemini authentication error on %s; halting model retries.", model_name)
                    return None

                has_next = idx < len(self._model_chain) - 1
                if has_next:
                    logger.warning(
                        "Gemini model %s failed (%s); falling back to %s.",
                        model_name,
                        type(exc).__name__,
                        self._model_chain[idx + 1],
                    )
                else:
                    logger.warning(
                        "Final Gemini fallback model %s failed (%s); using deterministic engine.",
                        model_name,
                        type(exc).__name__,
                    )

        return None
