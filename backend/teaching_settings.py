"""Teaching settings CRUD helpers."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import TeachingSettings
from .llm import parse_api_keys, serialize_api_keys
from .models import TeachingSettingsResponse, TeachingSettingsUpdate


def _mask_single_key(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}{'*' * (len(value) - 8)}{value[-4:]}"


def _mask_api_key(value: Optional[str]) -> Optional[str]:
    if not value:
        return value
    return _mask_single_key(value)


def _mask_api_keys(raw: Optional[str]) -> List[str]:
    """Parse and mask all API keys from DB column value."""
    keys = parse_api_keys(raw)
    return [_mask_single_key(k) for k in keys]


async def ensure_default_settings(db: AsyncSession) -> TeachingSettings:
    row = (await db.execute(select(TeachingSettings).where(TeachingSettings.id == "default"))).scalar_one_or_none()
    if row:
        return row

    now = datetime.utcnow()
    row = TeachingSettings(
        id="default",
        native_language="en",
        target_language="zh",
        teaching_style=None,
        llm_base_url="https://api.chr1.com/v1",
        llm_api_key="sk-yANfIyHAqkMxQu84grf9dunBVZRpoQ9oR4UPYMk8PtJl8L6D",
        llm_model="gemini-2.5-flash",
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def get_teaching_settings(db: AsyncSession) -> TeachingSettingsResponse:
    row = await ensure_default_settings(db)
    masked_keys = _mask_api_keys(row.llm_api_key)
    return TeachingSettingsResponse(
        id=row.id,
        native_language=row.native_language,
        target_language=row.target_language,
        teaching_style=row.teaching_style,
        llm_base_url=row.llm_base_url,
        llm_api_key=masked_keys[0] if masked_keys else None,
        llm_api_keys=masked_keys if masked_keys else None,
        llm_model=row.llm_model,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def update_teaching_settings(db: AsyncSession, payload: TeachingSettingsUpdate) -> TeachingSettingsResponse:
    row = await ensure_default_settings(db)
    update_data = payload.model_dump(exclude_unset=True)

    # Handle multi-key: llm_api_keys takes precedence over llm_api_key
    if "llm_api_keys" in update_data and update_data["llm_api_keys"] is not None:
        keys = [k.strip() for k in update_data["llm_api_keys"] if k and k.strip()]
        if keys:
            # Merge with existing keys if the incoming keys contain masked values
            existing_keys = parse_api_keys(row.llm_api_key)
            merged: List[str] = []
            for i, k in enumerate(keys):
                if "*" in k and i < len(existing_keys):
                    merged.append(existing_keys[i])  # keep existing unmasked key
                else:
                    merged.append(k)
            row.llm_api_key = serialize_api_keys(merged)
        del update_data["llm_api_keys"]
    elif "llm_api_key" in update_data and update_data["llm_api_key"]:
        # Single key provided — store as-is (backward compat)
        row.llm_api_key = update_data["llm_api_key"]
        del update_data["llm_api_key"]

    # Remove key fields already handled above
    update_data.pop("llm_api_keys", None)
    update_data.pop("llm_api_key", None)

    for key, value in update_data.items():
        setattr(row, key, value)

    row.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(row)

    return await get_teaching_settings(db)
