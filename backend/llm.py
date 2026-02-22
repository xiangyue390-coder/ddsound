"""LLM client wrapper for OpenAI-compatible APIs."""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Dict, List, Optional

from openai import AsyncOpenAI, AuthenticationError, PermissionDeniedError, RateLimitError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import TeachingSettings

logger = logging.getLogger("backend.llm")

# Errors that trigger key rotation
_ROTATABLE_ERRORS = (AuthenticationError, PermissionDeniedError, RateLimitError)


def parse_api_keys(raw: Optional[str]) -> List[str]:
    """Parse API key(s) from DB column value.

    Supports:
      - JSON array string: '["key1", "key2"]'
      - Single key string: 'sk-xxx'
    Returns list of non-empty keys.
    """
    if not raw:
        return []
    raw = raw.strip()
    if raw.startswith("["):
        try:
            keys = json.loads(raw)
            if isinstance(keys, list):
                return [k for k in keys if isinstance(k, str) and k.strip()]
        except json.JSONDecodeError:
            pass
    return [raw] if raw else []


def serialize_api_keys(keys: List[str]) -> str:
    """Serialize list of API keys to DB column value."""
    keys = [k.strip() for k in keys if k.strip()]
    if len(keys) == 0:
        return ""
    if len(keys) == 1:
        return keys[0]
    return json.dumps(keys)


@dataclass
class LLMConfig:
    base_url: str
    api_keys: List[str]
    model: str
    source: Dict[str, str]
    _key_index: int = field(default=0, repr=False)

    @property
    def api_key(self) -> str:
        """Current active API key."""
        return self.api_keys[self._key_index % len(self.api_keys)] if self.api_keys else ""

    def rotate_key(self) -> bool:
        """Advance to next key. Returns False if all keys exhausted."""
        if len(self.api_keys) <= 1:
            return False
        self._key_index += 1
        if self._key_index >= len(self.api_keys):
            return False  # wrapped around, all keys tried
        logger.warning("Rotating to next API key (index=%d/%d)", self._key_index, len(self.api_keys))
        return True


_runtime_config: Dict[str, Optional[str]] = {
    "base_url": None,
    "api_key": None,
    "model": None,
}


def set_runtime_llm_config(base_url: Optional[str], api_key: Optional[str], model: Optional[str]) -> None:
    """Set runtime LLM config from startup args."""
    _runtime_config["base_url"] = base_url
    _runtime_config["api_key"] = api_key
    _runtime_config["model"] = model


def _env_or_default() -> Dict[str, Any]:
    return {
        "base_url": os.getenv("LLM_BASE_URL", "https://api.chr1.com/v1"),
        "api_keys_raw": os.getenv("LLM_API_KEY", ""),
        "model": os.getenv("LLM_MODEL", "gemini-2.5-flash"),
    }


async def resolve_llm_config(
    db: AsyncSession,
    override_base_url: Optional[str] = None,
    override_api_key: Optional[str] = None,
    override_model: Optional[str] = None,
) -> LLMConfig:
    """Resolve LLM configuration with priority: API override > DB > ENV > runtime args."""
    source = {
        "base_url": "default",
        "api_key": "default",
        "model": "default",
    }

    defaults = _env_or_default()
    base_url = defaults["base_url"]
    api_keys: List[str] = parse_api_keys(defaults["api_keys_raw"])
    model = defaults["model"]
    source.update({"base_url": "env", "api_key": "env", "model": "env"})

    # Runtime args
    if _runtime_config.get("base_url"):
        base_url = _runtime_config["base_url"]
        source["base_url"] = "cli_arg"
    if _runtime_config.get("api_key"):
        api_keys = parse_api_keys(_runtime_config["api_key"])
        source["api_key"] = "cli_arg"
    if _runtime_config.get("model"):
        model = _runtime_config["model"]
        source["model"] = "cli_arg"

    # DB settings
    row = (await db.execute(select(TeachingSettings).where(TeachingSettings.id == "default"))).scalar_one_or_none()
    if row:
        if row.llm_base_url:
            base_url = row.llm_base_url
            source["base_url"] = "database"
        if row.llm_api_key:
            api_keys = parse_api_keys(row.llm_api_key)
            source["api_key"] = "database"
        if row.llm_model:
            model = row.llm_model
            source["model"] = "database"

    # Endpoint-level overrides
    if override_base_url:
        base_url = override_base_url
        source["base_url"] = "api_arg"
    if override_api_key:
        api_keys = parse_api_keys(override_api_key)
        source["api_key"] = "api_arg"
    if override_model:
        model = override_model
        source["model"] = "api_arg"

    if not base_url or not api_keys or not model:
        raise ValueError("LLM not configured")

    return LLMConfig(
        base_url=base_url,
        api_keys=api_keys,
        model=model,
        source=source,
    )


def _make_client(config: LLMConfig, timeout_seconds: float = 30.0) -> AsyncOpenAI:
    return AsyncOpenAI(base_url=config.base_url, api_key=config.api_key, timeout=timeout_seconds)


async def chat_completion(
    db: AsyncSession,
    messages: List[Dict[str, str]],
    timeout_seconds: float = 30.0,
) -> Dict[str, Any]:
    """Call OpenAI-compatible chat completion API with key failover."""
    config = await resolve_llm_config(db)

    while True:
        client = _make_client(config, timeout_seconds=timeout_seconds)
        start = time.perf_counter()
        logger.debug("LLM request model=%s key_index=%d/%d timeout=%ss",
                     config.model, config._key_index, len(config.api_keys), timeout_seconds)
        try:
            response = await client.chat.completions.create(
                model=config.model,
                messages=messages,
                stream=False,
            )

            latency_ms = (time.perf_counter() - start) * 1000
            content = response.choices[0].message.content if response.choices else ""

            usage = getattr(response, "usage", None)
            logger.debug(
                "LLM response usage prompt=%s completion=%s latency_ms=%.2f",
                getattr(usage, "prompt_tokens", None),
                getattr(usage, "completion_tokens", None),
                latency_ms,
            )
            logger.info("LLM completion success chars=%s", len(content or ""))

            return {
                "text": content or "",
                "latency_ms": latency_ms,
                "model": config.model,
                "source": config.source,
            }
        except _ROTATABLE_ERRORS as exc:
            logger.warning("LLM key failed (%s), attempting rotation", type(exc).__name__)
            if not config.rotate_key():
                raise  # all keys exhausted


async def stream_chat_completion(
    db: AsyncSession,
    messages: List[Dict[str, str]],
    timeout_seconds: float = 30.0,
) -> AsyncGenerator[str, None]:
    """Stream chat completion text deltas with key failover."""
    config = await resolve_llm_config(db)

    while True:
        client = _make_client(config, timeout_seconds=timeout_seconds)
        logger.debug("LLM stream request model=%s key_index=%d/%d timeout=%ss",
                     config.model, config._key_index, len(config.api_keys), timeout_seconds)
        try:
            stream = await client.chat.completions.create(
                model=config.model,
                messages=messages,
                stream=True,
            )

            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
            return  # stream completed successfully
        except _ROTATABLE_ERRORS as exc:
            logger.warning("LLM stream key failed (%s), attempting rotation", type(exc).__name__)
            if not config.rotate_key():
                raise


async def list_models(
    db: AsyncSession,
    override_base_url: Optional[str] = None,
    override_api_key: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch available models from the LLM provider."""
    config = await resolve_llm_config(db,
                                       override_base_url=override_base_url,
                                       override_api_key=override_api_key,
                                       override_model="_placeholder")
    client = _make_client(config)
    try:
        models_page = await client.models.list()
        result = []
        async for m in models_page:
            result.append({"id": m.id, "owned_by": getattr(m, "owned_by", None)})
        return result
    except Exception:
        # models.list() may return a SyncPage, not AsyncPage
        try:
            result = []
            for m in models_page:  # type: ignore[union-attr]
                result.append({"id": m.id, "owned_by": getattr(m, "owned_by", None)})
            return result
        except Exception as e:
            logger.error("Failed to list models: %s", e)
            raise
