"""
DocAI OpenRouter LLM Provider

Centralized LLM abstraction that all agents use.
Never exposes API keys in logs or responses.
"""
import time
import json
import logging
from typing import Optional, Dict, Any, List
import httpx
from app.core.config import settings
from app.core.exceptions import (
    LLMProviderError, LLMAuthenticationError, LLMRateLimitError,
    LLMTimeoutError, LLMNotConfiguredError
)

logger = logging.getLogger(__name__)


class LLMMessage:
    """A chat message."""
    def __init__(self, role: str, content: str) -> None:
        self.role = role
        self.content = content

    def to_dict(self) -> Dict[str, str]:
        return {"role": self.role, "content": self.content}


class LLMResponse:
    """Parsed LLM response."""
    def __init__(
        self,
        content: str,
        model: str,
        prompt_tokens: Optional[int] = None,
        completion_tokens: Optional[int] = None,
        total_tokens: Optional[int] = None,
    ) -> None:
        self.content = content
        self.model = model
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.total_tokens = total_tokens


class OpenRouterProvider:
    """
    Centralized LLM provider using the OpenRouter API.

    Features:
    - Configurable model selection (never hardcoded)
    - Request timeout handling
    - Bounded exponential backoff retry
    - Rate-limit header handling
    - Fallback model support
    - Safe error messages (no key exposure)
    - Token usage tracking
    """

    def __init__(self) -> None:
        self._base_url = settings.openrouter_base_url
        self._timeout = settings.llm_timeout_seconds
        self._max_retries = settings.llm_max_retries
        self._max_tokens = settings.max_tokens_per_request

    @property
    def _model(self) -> str:
        return settings.openrouter_model

    @property
    def _fallback_model(self) -> Optional[str]:
        return settings.openrouter_fallback_model

    def _check_configured(self) -> None:
        """Raise LLMNotConfiguredError if no API key is present."""
        if not settings.is_llm_configured():
            raise LLMNotConfiguredError(
                "OpenRouter API key is not configured. "
                "Add OPENROUTER_API_KEY to your .env file. "
                "Get a free key at https://openrouter.ai/keys"
            )

    def _build_headers(self) -> Dict[str, str]:
        """Build request headers. Key is injected here and never logged."""
        return {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "HTTP-Referer": settings.openrouter_site_url,
            "X-Title": settings.openrouter_app_name,
            "Content-Type": "application/json",
        }

    def _parse_response(self, data: Dict[str, Any]) -> LLMResponse:
        """Parse the OpenRouter API response into LLMResponse.

        Handles both standard models (content in message.content) and
        reasoning models (content in message.reasoning or reasoning_details)
        which may return content=None with the actual text in the reasoning field.
        """
        try:
            choices = data.get("choices", [])
            if not choices:
                raise LLMProviderError("LLM response contained no choices.")

            message = choices[0].get("message", {})
            content = message.get("content") or ""

            # Some reasoning models (Nemotron, Liquid, Dots) return content=None
            # and put the actual text in the "reasoning" field.
            if not content.strip():
                reasoning = message.get("reasoning") or ""
                if reasoning.strip():
                    content = reasoning
                    logger.info(
                        "Model returned content in 'reasoning' field instead of 'content'. "
                        "Extracted %d chars from reasoning.", len(content)
                    )

            # Last resort: check reasoning_details array
            if not content.strip():
                details = message.get("reasoning_details") or []
                for detail in details:
                    text = detail.get("text", "")
                    if text.strip():
                        content = text
                        logger.info(
                            "Model returned content in 'reasoning_details'. "
                            "Extracted %d chars.", len(content)
                        )
                        break

            model = data.get("model", self._model)
            usage = data.get("usage", {})

            return LLMResponse(
                content=content,
                model=model,
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                total_tokens=usage.get("total_tokens"),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(
                f"Failed to parse LLM provider response: {type(exc).__name__}"
            ) from exc

    def _handle_error_status(self, status_code: int, response_text: str, model: str) -> None:
        """Raise appropriate exception based on HTTP status code."""
        if status_code == 401:
            raise LLMAuthenticationError(
                "OpenRouter API authentication failed. "
                "Check that OPENROUTER_API_KEY in .env is valid."
            )
        elif status_code == 429:
            raise LLMRateLimitError(
                f"OpenRouter rate limit exceeded for model '{model}'. "
                "Wait before retrying or configure a different model."
            )
        elif status_code == 404:
            raise LLMProviderError(
                f"Model '{model}' not found on OpenRouter. "
                "Check OPENROUTER_MODEL in .env. "
                "Visit https://openrouter.ai/models to see available free models."
            )
        elif status_code >= 500:
            raise LLMProviderError(
                f"OpenRouter server error (HTTP {status_code}). "
                "The service may be temporarily unavailable."
            )
        else:
            raise LLMProviderError(
                f"OpenRouter request failed with HTTP {status_code}."
            )

    async def complete(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.3,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """
        Send a chat completion request to OpenRouter.

        Resilience strategy (ordered):
        1. Try primary model.
        2. On 429/timeout/empty-content → try fallback model.
        3. On continued failure → try OpenRouter's 'models' array
           (server-side automatic routing across up to 3 candidates).
        4. Bounded exponential backoff between retries.
        """
        import asyncio
        self._check_configured()

        effective_model = model or self._model
        effective_max_tokens = max_tokens or self._max_tokens

        # Build message list
        msg_list = []
        if system_prompt:
            msg_list.append({"role": "system", "content": system_prompt})
        msg_list.extend([m.to_dict() for m in messages])

        payload = {
            "model": effective_model,
            "messages": msg_list,
            "max_tokens": effective_max_tokens,
            "temperature": temperature,
        }

        last_error: Optional[Exception] = None
        tried_fallback = False
        tried_models_array = False

        # Build the candidate model list for the models-array strategy
        _model_candidates = [effective_model]
        if self._fallback_model and self._fallback_model != effective_model:
            _model_candidates.append(self._fallback_model)

        for attempt in range(self._max_retries + 2):  # +2 for fallback + models-array attempt
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.post(
                        f"{self._base_url}/chat/completions",
                        headers=self._build_headers(),
                        json=payload,
                    )

                    if response.status_code == 200:
                        data = response.json()
                        result = self._parse_response(data)

                        # Guard against 200 OK with empty content (some models do this)
                        if not result.content or not result.content.strip():
                            logger.warning(
                                "Model '%s' returned 200 but content is empty. "
                                "Trying next model candidate.",
                                payload.get("model") or payload.get("models"),
                            )
                            # Treat empty-content-200 like a soft failure → switch model
                            if not tried_fallback and self._fallback_model and effective_model != self._fallback_model:
                                effective_model = self._fallback_model
                                payload.pop("models", None)
                                payload["model"] = effective_model
                                tried_fallback = True
                                continue
                            elif not tried_models_array:
                                tried_models_array = True
                                payload.pop("model", None)
                                payload["models"] = _model_candidates[:3]
                                logger.info("Trying models-array strategy: %s", payload["models"])
                                continue
                            # If still empty after all strategies, return what we have
                            # rather than crashing — the caller will handle it

                        logger.debug(
                            "LLM request successful: model=%s tokens=%s",
                            result.model, result.total_tokens
                        )
                        return result

                    # Handle rate limit
                    if response.status_code == 429:
                        if not tried_fallback and self._fallback_model and effective_model != self._fallback_model:
                            logger.warning(
                                "Model '%s' rate limited (429). Switching to fallback model '%s'.",
                                effective_model, self._fallback_model
                            )
                            effective_model = self._fallback_model
                            payload.pop("models", None)
                            payload["model"] = effective_model
                            tried_fallback = True
                            continue

                        # Try models array as last-resort fallback
                        if not tried_models_array:
                            tried_models_array = True
                            payload.pop("model", None)
                            payload["models"] = _model_candidates[:3]
                            logger.warning(
                                "Rate limited after fallback. Trying models-array strategy: %s",
                                payload["models"]
                            )
                            await asyncio.sleep(3)
                            continue

                        retry_after = int(response.headers.get("Retry-After", 5))
                        retry_after = min(retry_after, 30)
                        logger.warning(
                            "Rate limited on attempt %d/%d. Waiting %ds.",
                            attempt + 1, self._max_retries + 2, retry_after
                        )
                        if attempt < self._max_retries + 1:
                            await asyncio.sleep(retry_after)
                            continue
                        raise LLMRateLimitError(
                            f"Rate limit exceeded after {attempt + 1} attempts."
                        )

                    # Authentication failures — do not retry
                    if response.status_code == 401:
                        self._handle_error_status(
                            response.status_code, response.text, effective_model
                        )

                    # Try fallback model on 404 (model not found)
                    if response.status_code == 404 and not tried_fallback and self._fallback_model:
                        logger.warning(
                            "Model '%s' not found. Trying fallback model '%s'.",
                            effective_model, self._fallback_model
                        )
                        effective_model = self._fallback_model
                        payload.pop("models", None)
                        payload["model"] = effective_model
                        tried_fallback = True
                        continue

                    self._handle_error_status(
                        response.status_code, response.text, effective_model
                    )

            except (LLMAuthenticationError, LLMNotConfiguredError):
                raise  # Do not retry auth failures

            except httpx.TimeoutException:
                last_error = LLMTimeoutError(
                    f"LLM request timed out after {self._timeout}s. "
                    "Consider increasing LLM_TIMEOUT_SECONDS in .env."
                )
                logger.warning("Timeout on attempt %d.", attempt + 1)

                # On timeout, switch to fallback/models-array before retrying
                if not tried_fallback and self._fallback_model and effective_model != self._fallback_model:
                    effective_model = self._fallback_model
                    payload.pop("models", None)
                    payload["model"] = effective_model
                    tried_fallback = True
                    logger.info("Switching to fallback model '%s' after timeout.", effective_model)
                    continue
                elif not tried_models_array:
                    tried_models_array = True
                    payload.pop("model", None)
                    payload["models"] = _model_candidates[:3]
                    logger.info("Trying models-array strategy after timeout: %s", payload["models"])
                    continue

                if attempt < self._max_retries + 1:
                    wait = min(2 ** attempt, 15)
                    logger.warning("Retrying in %ds.", wait)
                    await asyncio.sleep(wait)
                    continue

            except httpx.RequestError as exc:
                last_error = LLMProviderError(
                    f"Network error connecting to OpenRouter: {type(exc).__name__}. "
                    "Check your internet connection."
                )
                if attempt < self._max_retries + 1:
                    wait = min(2 ** attempt, 15)
                    logger.warning("Network error on attempt %d. Retrying in %ds.", attempt + 1, wait)
                    await asyncio.sleep(wait)
                    continue

            except LLMProviderError:
                raise

        raise last_error or LLMProviderError(
            f"LLM request failed after {self._max_retries + 1} attempts."
        )

    async def complete_text(
        self,
        prompt: str,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.3,
        system_prompt: Optional[str] = None,
    ) -> str:
        """Convenience method: send a single user prompt, return content string."""
        response = await self.complete(
            messages=[LLMMessage("user", prompt)],
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system_prompt=system_prompt,
        )
        return response.content

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform a lightweight health check against the OpenRouter API.
        Returns status info without exposing the API key.
        """
        if not settings.is_llm_configured():
            return {
                "status": "not_configured",
                "message": "Add OPENROUTER_API_KEY to .env",
            }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(
                    f"{self._base_url}/models",
                    headers=self._build_headers(),
                )
                if response.status_code == 200:
                    return {
                        "status": "healthy",
                        "model": self._model,
                        "fallback_model": self._fallback_model,
                    }
                elif response.status_code == 401:
                    return {
                        "status": "auth_error",
                        "message": "API key is invalid.",
                    }
                else:
                    return {
                        "status": "error",
                        "message": f"HTTP {response.status_code}",
                    }
        except Exception as exc:
            return {
                "status": "unreachable",
                "message": f"Cannot reach OpenRouter: {type(exc).__name__}",
            }


# Module-level singleton
_provider: Optional[OpenRouterProvider] = None


def get_llm_provider() -> OpenRouterProvider:
    """Return the module-level LLM provider singleton."""
    global _provider
    if _provider is None:
        _provider = OpenRouterProvider()
    return _provider
