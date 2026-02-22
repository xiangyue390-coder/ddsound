"""Translation + TTS orchestration for /translate-and-speak."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import config
from .backends import inference_slot
from .database import Generation, ProfileSample, VoiceProfile
from .llm import chat_completion
from .tts import get_tts_model
from .utils.audio import save_audio

logger = logging.getLogger("backend.translate")


def _translation_instruction(text: str, source_language: str | None, target_language: str) -> str:
    if source_language:
        base = f"将以下文本从 {source_language} 翻译为 {target_language}，只返回翻译结果，不要解释：\n{text}"
    else:
        base = f"检测以下文本语言并翻译为 {target_language}，只返回翻译结果，不要解释：\n{text}"

    if target_language == "yue":
        base += "\n重要：请使用粤语口语书面化形式（如 唔、嘅、咩、冇、佢），不要使用标准书面中文。"
    return base


async def translate_text(
    db: AsyncSession,
    text: str,
    source_language: str | None,
    target_language: str,
) -> Tuple[str, float]:
    messages = [
        {
            "role": "system",
            "content": "You are a translation engine. Return only translated text.",
        },
        {
            "role": "user",
            "content": _translation_instruction(text, source_language, target_language),
        },
    ]

    result = await chat_completion(db, messages=messages, timeout_seconds=30.0)
    translated = result["text"].strip()
    if not translated:
        raise ValueError("Empty translation result")
    return translated, float(result["latency_ms"])


async def _create_voice_prompt(profile_id: str, db: AsyncSession) -> dict:
    profile = (await db.execute(select(VoiceProfile).where(VoiceProfile.id == profile_id))).scalar_one_or_none()
    if profile is None:
        raise LookupError("Profile not found")

    samples = (await db.execute(select(ProfileSample).where(ProfileSample.profile_id == profile_id))).scalars().all()
    if not samples:
        raise ValueError("No samples found for profile")

    tts_model = get_tts_model()
    if len(samples) == 1:
        voice_prompt, _ = await tts_model.create_voice_prompt(samples[0].audio_path, samples[0].reference_text, use_cache=True)
        return voice_prompt

    audio_paths = [sample.audio_path for sample in samples]
    reference_texts = [sample.reference_text for sample in samples]
    combined_audio, combined_text = await tts_model.combine_voice_prompts(audio_paths, reference_texts)

    sample_ids = "-".join(sorted([sample.id for sample in samples]))
    combination_hash = hashlib.md5(sample_ids.encode()).hexdigest()[:12]
    combined_path = config.get_cache_dir() / f"combined_{profile_id}_{combination_hash}.wav"
    save_audio(combined_audio, str(combined_path), 24000)

    voice_prompt, _ = await tts_model.create_voice_prompt(str(combined_path), combined_text, use_cache=True)
    return voice_prompt


async def synthesize_translation(
    db: AsyncSession,
    profile_id: str,
    text: str,
    target_language: str,
    model_size: str,
) -> tuple[str, str, float]:
    voice_prompt = await _create_voice_prompt(profile_id, db)
    tts_model = get_tts_model()

    await tts_model.load_model_async(model_size)

    async with inference_slot("tts", timeout_seconds=60):
        audio, sample_rate = await tts_model.generate(
            text=text,
            voice_prompt=voice_prompt,
            language=target_language,
            seed=None,
            instruct="speak in Cantonese" if target_language == "yue" else None,
        )

    duration = float(len(audio) / sample_rate)

    generation_id = str(uuid.uuid4())
    audio_path = config.get_generations_dir() / f"{generation_id}.wav"
    save_audio(audio, str(audio_path), sample_rate)

    now = datetime.utcnow()
    generation = Generation(
        id=generation_id,
        profile_id=profile_id,
        text=text,
        language=target_language,
        audio_path=str(audio_path),
        duration=duration,
        seed=None,
        instruct=None,
        created_at=now,
    )
    db.add(generation)
    await db.commit()

    logger.info("TTS generated generation_id=%s duration=%.3f", generation_id, duration)
    return generation_id, str(audio_path), duration
