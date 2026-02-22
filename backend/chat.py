"""Chat orchestration and conversation persistence."""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime
from typing import AsyncGenerator, Dict, List, Optional, Sequence

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import Conversation, Message, VoiceProfile
from .llm import chat_completion, stream_chat_completion
from .translate import synthesize_translation

logger = logging.getLogger("backend.chat")

LANGUAGE_NAMES = {
    "zh": "中文",
    "en": "English",
    "ja": "日本語",
    "ko": "한국어",
    "de": "Deutsch",
    "fr": "Français",
    "ru": "Русский",
    "pt": "Português",
    "es": "Español",
    "it": "Italiano",
    "yue": "粤語",
}

SENTENCE_SPLIT_PATTERN = re.compile(r"[。！？.!?]+")


def _build_system_prompt(native_language: str, target_language: str, teaching_style: Optional[str]) -> str:
    prompt = (
        "你是一位友好耐心的语言老师。用户的母语是 "
        f"{LANGUAGE_NAMES.get(native_language, native_language)}，正在学习 "
        f"{LANGUAGE_NAMES.get(target_language, target_language)}。\n\n"
        "规则：\n"
        f"- 主要用 {LANGUAGE_NAMES.get(target_language, target_language)} 与用户交流\n"
        f"- 用户听不懂时用 {LANGUAGE_NAMES.get(native_language, native_language)} 简要解释\n"
        "- 保持对话自然、口语化\n"
        "- 不要进行发音纠正\n"
        "- 根据用户水平自动调整难度\n\n"
        f"用户的教学偏好：{teaching_style or '无'}"
    )

    if target_language == "yue":
        prompt += (
            "\n\n重要：你必须使用粤语口语书面化形式回复，而不是标准书面中文。"
            "例如：唔/嘅/咩/点解/冇/佢/啲。"
        )

    return prompt


async def _get_profile(db: AsyncSession, profile_id: str) -> Optional[VoiceProfile]:
    return (await db.execute(select(VoiceProfile).where(VoiceProfile.id == profile_id))).scalar_one_or_none()


async def _get_or_create_conversation(
    db: AsyncSession,
    conversation_id: Optional[str],
    profile_id: str,
    native_language: str,
    target_language: str,
    teaching_style: Optional[str],
) -> Conversation:
    if conversation_id:
        conversation = (await db.execute(select(Conversation).where(Conversation.id == conversation_id))).scalar_one_or_none()
        if not conversation:
            raise LookupError("Conversation not found")
        return conversation

    now = datetime.utcnow()
    conversation = Conversation(
        id=str(uuid.uuid4()),
        profile_id=profile_id,
        native_language=native_language,
        target_language=target_language,
        teaching_style=teaching_style,
        created_at=now,
        updated_at=now,
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


async def _load_recent_messages(db: AsyncSession, conversation_id: str, limit: int = 50) -> Sequence[Message]:
    rows = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(desc(Message.created_at))
            .limit(limit)
        )
    ).scalars().all()
    return list(reversed(rows))


async def list_conversations(db: AsyncSession, limit: int = 20, offset: int = 0) -> Dict[str, object]:
    total = (await db.execute(select(func.count(Conversation.id)))).scalar_one()
    conversations = (
        await db.execute(
            select(Conversation)
            .order_by(desc(Conversation.updated_at))
            .offset(offset)
            .limit(min(limit, 100))
        )
    ).scalars().all()

    return {
        "items": [
            {
                "id": c.id,
                "profile_id": c.profile_id,
                "target_language": c.target_language,
                "native_language": c.native_language,
                "teaching_style": c.teaching_style,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
            }
            for c in conversations
        ],
        "total": int(total),
    }


async def get_conversation_detail(
    db: AsyncSession,
    conversation_id: str,
    limit: int = 50,
    before_id: Optional[str] = None,
) -> Dict[str, object]:
    conversation = (await db.execute(select(Conversation).where(Conversation.id == conversation_id))).scalar_one_or_none()
    if not conversation:
        raise LookupError("Conversation not found")

    query = select(Message).where(Message.conversation_id == conversation_id)
    if before_id:
        before_row = (await db.execute(select(Message).where(Message.id == before_id))).scalar_one_or_none()
        if before_row:
            query = query.where(Message.created_at < before_row.created_at)

    messages = (
        await db.execute(query.order_by(desc(Message.created_at)).limit(min(limit, 200)))
    ).scalars().all()
    messages = list(reversed(messages))

    return {
        "conversation": {
            "id": conversation.id,
            "profile_id": conversation.profile_id,
            "target_language": conversation.target_language,
            "native_language": conversation.native_language,
            "teaching_style": conversation.teaching_style,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
        },
        "messages": [
            {
                "id": m.id,
                "conversation_id": m.conversation_id,
                "role": m.role,
                "content": m.content,
                "audio_path": m.audio_path,
                "generation_id": m.generation_id,
                "created_at": m.created_at,
            }
            for m in messages
        ],
    }


def _sse_event(event_type: str, payload: Dict[str, object]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def chat_stream(
    db: AsyncSession,
    *,
    message: str,
    profile_id: str,
    target_language: str,
    native_language: str,
    teaching_style: Optional[str],
    conversation_id: Optional[str],
    model_size: str,
) -> AsyncGenerator[str, None]:
    profile = await _get_profile(db, profile_id)
    if not profile:
        raise LookupError("Profile not found")

    conversation = await _get_or_create_conversation(
        db,
        conversation_id=conversation_id,
        profile_id=profile_id,
        native_language=native_language,
        target_language=target_language,
        teaching_style=teaching_style,
    )

    yield _sse_event("conversation", {"conversation_id": conversation.id})

    user_message = Message(
        id=str(uuid.uuid4()),
        conversation_id=conversation.id,
        role="user",
        content=message,
        audio_path=None,
        generation_id=None,
        created_at=datetime.utcnow(),
    )
    db.add(user_message)
    await db.commit()

    history = await _load_recent_messages(db, conversation.id, limit=50)
    system_prompt = _build_system_prompt(
        native_language=native_language,
        target_language=target_language,
        teaching_style=teaching_style or conversation.teaching_style,
    )

    llm_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for row in history:
        llm_messages.append({"role": row.role, "content": row.content})

    full_text = ""
    try:
        async for delta in stream_chat_completion(db, llm_messages, timeout_seconds=30.0):
            full_text += delta
            yield _sse_event("text_delta", {"delta": delta})

        if not full_text.strip():
            raise ValueError("LLM returned empty response")

        assistant_message = Message(
            id=str(uuid.uuid4()),
            conversation_id=conversation.id,
            role="assistant",
            content=full_text,
            audio_path=None,
            generation_id=None,
            created_at=datetime.utcnow(),
        )
        db.add(assistant_message)
        await db.commit()

        yield _sse_event("text_done", {"full_text": full_text, "message_id": assistant_message.id})

        generation_id, audio_path, duration = await synthesize_translation(
            db,
            profile_id=profile_id,
            text=full_text,
            target_language=target_language,
            model_size=model_size,
        )

        assistant_message.audio_path = audio_path
        assistant_message.generation_id = generation_id
        conversation.updated_at = datetime.utcnow()
        await db.commit()

        yield _sse_event("audio_done", {"generation_id": generation_id, "duration": duration})
    except TimeoutError:
        yield _sse_event("error", {"code": 503, "detail": "Server busy, please try again"})
    except Exception as exc:  # noqa: BLE001
        logger.exception("chat stream failed")
        yield _sse_event("error", {"code": 502, "detail": f"Chat service unavailable: {exc}"})


async def chat_sync(
    db: AsyncSession,
    *,
    message: str,
    profile_id: str,
    target_language: str,
    native_language: str,
    teaching_style: Optional[str],
    conversation_id: Optional[str],
    model_size: str,
) -> Dict[str, object]:
    profile = await _get_profile(db, profile_id)
    if not profile:
        raise LookupError("Profile not found")

    conversation = await _get_or_create_conversation(
        db,
        conversation_id=conversation_id,
        profile_id=profile_id,
        native_language=native_language,
        target_language=target_language,
        teaching_style=teaching_style,
    )

    user_message = Message(
        id=str(uuid.uuid4()),
        conversation_id=conversation.id,
        role="user",
        content=message,
        audio_path=None,
        generation_id=None,
        created_at=datetime.utcnow(),
    )
    db.add(user_message)
    await db.commit()

    history = await _load_recent_messages(db, conversation.id, limit=50)
    system_prompt = _build_system_prompt(native_language, target_language, teaching_style or conversation.teaching_style)
    llm_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for row in history:
        llm_messages.append({"role": row.role, "content": row.content})

    result = await chat_completion(db, llm_messages, timeout_seconds=30.0)
    reply_text = result["text"].strip()
    if not reply_text:
        raise ValueError("LLM returned empty response")

    assistant_message = Message(
        id=str(uuid.uuid4()),
        conversation_id=conversation.id,
        role="assistant",
        content=reply_text,
        audio_path=None,
        generation_id=None,
        created_at=datetime.utcnow(),
    )
    db.add(assistant_message)
    await db.commit()

    generation_id, audio_path, duration = await synthesize_translation(
        db,
        profile_id=profile_id,
        text=reply_text,
        target_language=target_language,
        model_size=model_size,
    )

    assistant_message.audio_path = audio_path
    assistant_message.generation_id = generation_id
    conversation.updated_at = datetime.utcnow()
    await db.commit()

    return {
        "conversation_id": conversation.id,
        "reply_text": reply_text,
        "message_id": assistant_message.id,
        "generation_id": generation_id,
        "audio_path": audio_path,
        "duration": duration,
    }
