"""Structured Gemini API client using google-genai with backoff and safe fallback."""

import asyncio
import logging
from typing import Any, Optional, Type

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import Settings

logger = logging.getLogger(__name__)


class GeminiClient:
    """Wrapper around official google-genai SDK enforcing structured JSON output."""

    def __init__(self, settings: Settings, client_override: Optional[Any] = None) -> None:
        self._settings = settings
        self._api_key = (settings.gemini_api_key or "").strip()
        self._model = (settings.gemini_model or "gemini-2.5-flash").strip()
        self._client_override = client_override

    @property
    def is_configured(self) -> bool:
        return bool(self._client_override is not None or self._api_key)

    def _get_client(self) -> Any:
        if self._client_override is not None:
            return self._client_override
        return genai.Client(api_key=self._api_key)

    async def generate_structured_json(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: Type[BaseModel],
        max_output_tokens: int = 1600,
        temperature: float = 0.2,
        timeout_seconds: float = 12.0,
    ) -> Optional[BaseModel]:
        """Request schema-bound JSON from Gemini with retry on 429 and safe fallback."""
        if not self.is_configured:
            return None

        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        delays = [0.4, 0.8]
        for attempt in range(len(delays) + 1):
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=self._model,
                        contents=user_prompt,
                        config=config,
                    ),
                    timeout=timeout_seconds,
                )
                raw_text = getattr(response, "text", None)
                if not raw_text:
                    logger.warning("Gemini returned empty text payload.")
                    return None
                return response_schema.model_validate_json(raw_text)
            except Exception as exc:
                err_str = str(exc)
                is_rate_limit = "429" in err_str or "RESOURCE_EXHAUSTED" in err_str
                if is_rate_limit and attempt < len(delays):
                    logger.warning("Gemini 429 rate-limited (attempt %s); retrying.", attempt + 1)
                    await asyncio.sleep(delays[attempt])
                    continue
                logger.warning("Gemini structured call degraded to deterministic fallback: %s", type(exc).__name__)
                return None

        return None
