"""
Pydantic models for request/response validation.

NOTE: LanguageVoice backend uses Pydantic V2.
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Literal
from datetime import datetime


LANGUAGE_CODE_PATTERN = r"^(zh|en|ja|ko|de|fr|ru|pt|es|it|yue)$"


class VoiceProfileCreate(BaseModel):
    """Request model for creating a voice profile."""
    model_config = ConfigDict(extra='ignore')

    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    language: str = Field(default="en", pattern=LANGUAGE_CODE_PATTERN)


class VoiceProfileResponse(BaseModel):
    """Response model for voice profile."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    name: str
    description: Optional[str]
    language: str
    avatar_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class ProfileSampleCreate(BaseModel):
    """Request model for adding a sample to a profile."""
    model_config = ConfigDict(extra='ignore')

    reference_text: str = Field(..., min_length=1, max_length=1000)


class ProfileSampleUpdate(BaseModel):
    """Request model for updating a profile sample."""
    model_config = ConfigDict(extra='ignore')

    reference_text: str = Field(..., min_length=1, max_length=1000)


class ProfileSampleResponse(BaseModel):
    """Response model for profile sample."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    profile_id: str
    audio_path: str
    reference_text: str


class GenerationRequest(BaseModel):
    """Request model for voice generation."""
    model_config = ConfigDict(extra='ignore')

    profile_id: str
    text: str = Field(..., min_length=1, max_length=5000)
    language: str = Field(default="en", pattern=LANGUAGE_CODE_PATTERN)
    seed: Optional[int] = Field(None, ge=0)
    model_size: Optional[str] = Field(default="1.7B", pattern="^(1\\.7B|0\\.6B)$")
    instruct: Optional[str] = Field(None, max_length=500)


class GenerationResponse(BaseModel):
    """Response model for voice generation."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    profile_id: Optional[str]
    text: str
    language: str
    audio_path: str
    duration: float
    seed: Optional[int]
    instruct: Optional[str]
    created_at: datetime

class HistoryQuery(BaseModel):
    """Query model for generation history."""
    model_config = ConfigDict(extra='ignore')

    profile_id: Optional[str] = None
    search: Optional[str] = None
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class HistoryResponse(BaseModel):
    """Response model for history entry (includes profile name)."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    profile_id: Optional[str]
    profile_name: Optional[str]
    text: str
    language: str
    audio_path: str
    duration: float
    seed: Optional[int]
    instruct: Optional[str]
    created_at: datetime

class HistoryListResponse(BaseModel):
    """Response model for history list."""
    model_config = ConfigDict(extra='ignore')

    items: List[HistoryResponse]
    total: int


class TranscriptionRequest(BaseModel):
    """Request model for audio transcription."""
    model_config = ConfigDict(extra='ignore')

    language: Optional[str] = Field(None, pattern=LANGUAGE_CODE_PATTERN)


class TranscriptionResponse(BaseModel):
    """Response model for transcription."""
    model_config = ConfigDict(extra='ignore')

    text: str
    duration: float


class TranslationSpeakRequest(BaseModel):
    """Request model for /translate-and-speak."""
    model_config = ConfigDict(extra='ignore')

    text: str = Field(..., min_length=1, max_length=5000)
    source_language: Optional[str] = Field(default=None, pattern=LANGUAGE_CODE_PATTERN)
    target_language: str = Field(..., pattern=LANGUAGE_CODE_PATTERN)
    profile_id: str
    model_size: str = Field(default="1.7B", pattern=r"^(1\.7B|0\.6B)$")


class TranslationSpeakResponse(BaseModel):
    """Response model for /translate-and-speak."""
    model_config = ConfigDict(extra='ignore')

    original_text: str
    translated_text: str
    audio_path: str
    generation_id: str
    duration: float


class TeachingSettingsUpdate(BaseModel):
    """Partial update request for teaching settings."""
    model_config = ConfigDict(extra='ignore')

    native_language: Optional[str] = Field(default=None, pattern=LANGUAGE_CODE_PATTERN)
    target_language: Optional[str] = Field(default=None, pattern=LANGUAGE_CODE_PATTERN)
    teaching_style: Optional[str] = Field(default=None, max_length=1000)
    llm_base_url: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_api_keys: Optional[List[str]] = None
    llm_model: Optional[str] = None


class TeachingSettingsResponse(BaseModel):
    """Response model for teaching settings."""
    model_config = ConfigDict(extra='ignore')

    id: str
    native_language: str
    target_language: str
    teaching_style: Optional[str]
    llm_base_url: Optional[str]
    llm_api_key: Optional[str]
    llm_api_keys: Optional[List[str]] = None
    llm_model: Optional[str]
    created_at: datetime
    updated_at: datetime


class ChatRequest(BaseModel):
    """Request model for /chat."""
    model_config = ConfigDict(extra='ignore')

    message: str = Field(..., min_length=1, max_length=2000)
    target_language: str = Field(..., pattern=LANGUAGE_CODE_PATTERN)
    native_language: str = Field(..., pattern=LANGUAGE_CODE_PATTERN)
    profile_id: str
    conversation_id: Optional[str] = None
    teaching_style: Optional[str] = Field(default=None, max_length=1000)
    model_size: str = Field(default="1.7B", pattern=r"^(1\.7B|0\.6B)$")
    stream: bool = True


class ChatConversationResponse(BaseModel):
    """Conversation metadata response."""
    model_config = ConfigDict(extra='ignore')

    id: str
    profile_id: Optional[str]
    target_language: str
    native_language: str
    teaching_style: Optional[str]
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    """Chat message response model."""
    model_config = ConfigDict(extra='ignore')

    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    audio_path: Optional[str]
    generation_id: Optional[str]
    created_at: datetime


class ChatConversationListResponse(BaseModel):
    """Conversation list response."""
    model_config = ConfigDict(extra='ignore')

    items: List[ChatConversationResponse]
    total: int


class ChatConversationDetailResponse(BaseModel):
    """Conversation detail response with messages."""
    model_config = ConfigDict(extra='ignore')

    conversation: ChatConversationResponse
    messages: List[ChatMessageResponse]


class HealthResponse(BaseModel):
    """Response model for health check."""
    model_config = ConfigDict(extra='ignore')

    status: str
    model_loaded: bool
    model_downloaded: Optional[bool] = None  # Whether model is cached/downloaded
    model_size: Optional[str] = None  # Current model size if loaded
    gpu_available: bool
    gpu_type: Optional[str] = None  # GPU type (CUDA, MPS, or None)
    vram_used_mb: Optional[float] = None
    backend_type: Optional[str] = None  # Backend type (mlx or pytorch)


class ModelStatus(BaseModel):
    """Response model for model status."""
    model_config = ConfigDict(extra='ignore')

    model_name: str
    display_name: str
    downloaded: bool
    downloading: bool = False  # True if download is in progress
    size_mb: Optional[float] = None
    loaded: bool = False


class ModelStatusListResponse(BaseModel):
    """Response model for model status list."""
    model_config = ConfigDict(extra='ignore')

    models: List[ModelStatus]


class ModelDownloadRequest(BaseModel):
    """Request model for triggering model download."""
    model_config = ConfigDict(extra='ignore')

    model_name: str


class ActiveDownloadTask(BaseModel):
    """Response model for active download task."""
    model_config = ConfigDict(extra='ignore')

    model_name: str
    status: str
    started_at: datetime


class ActiveGenerationTask(BaseModel):
    """Response model for active generation task."""
    model_config = ConfigDict(extra='ignore')

    task_id: str
    profile_id: str
    text_preview: str
    started_at: datetime


class ActiveTasksResponse(BaseModel):
    """Response model for active tasks."""
    model_config = ConfigDict(extra='ignore')

    downloads: List[ActiveDownloadTask]
    generations: List[ActiveGenerationTask]


class AudioChannelCreate(BaseModel):
    """Request model for creating an audio channel."""
    model_config = ConfigDict(extra='ignore')

    name: str = Field(..., min_length=1, max_length=100)
    device_ids: List[str] = Field(default_factory=list)


class AudioChannelUpdate(BaseModel):
    """Request model for updating an audio channel."""
    model_config = ConfigDict(extra='ignore')

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    device_ids: Optional[List[str]] = None


class AudioChannelResponse(BaseModel):
    """Response model for audio channel."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    name: str
    is_default: bool
    device_ids: List[str]
    created_at: datetime

class ChannelVoiceAssignment(BaseModel):
    """Request model for assigning voices to a channel."""
    model_config = ConfigDict(extra='ignore')

    profile_ids: List[str]


class ProfileChannelAssignment(BaseModel):
    """Request model for assigning channels to a profile."""
    model_config = ConfigDict(extra='ignore')

    channel_ids: List[str]


class StoryCreate(BaseModel):
    """Request model for creating a story."""
    model_config = ConfigDict(extra='ignore')

    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)


class StoryResponse(BaseModel):
    """Response model for story (list view)."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    name: str
    description: Optional[str]
    created_at: datetime
    updated_at: datetime
    item_count: int = 0

class StoryItemDetail(BaseModel):
    """Detail model for story item with generation info."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    story_id: str
    generation_id: str
    start_time_ms: int
    track: int = 0
    trim_start_ms: int = 0
    trim_end_ms: int = 0
    created_at: datetime
    # Generation details
    profile_id: Optional[str]
    profile_name: str
    text: str
    language: str
    audio_path: str
    duration: float
    seed: Optional[int]
    instruct: Optional[str]
    generation_created_at: datetime

class StoryDetailResponse(BaseModel):
    """Response model for story with items."""
    model_config = ConfigDict(from_attributes=True, extra='ignore')

    id: str
    name: str
    description: Optional[str]
    created_at: datetime
    updated_at: datetime
    items: List[StoryItemDetail] = []

class StoryItemCreate(BaseModel):
    """Request model for adding a generation to a story."""
    model_config = ConfigDict(extra='ignore')

    generation_id: str
    start_time_ms: Optional[int] = None  # If not provided, will be calculated automatically
    track: Optional[int] = 0  # Track number (0 = main track)


class StoryItemUpdateTime(BaseModel):
    """Request model for updating a story item's timecode."""
    model_config = ConfigDict(extra='ignore')

    generation_id: str
    start_time_ms: int = Field(..., ge=0)


class StoryItemBatchUpdate(BaseModel):
    """Request model for batch updating story item timecodes."""
    model_config = ConfigDict(extra='ignore')

    updates: List[StoryItemUpdateTime]


class StoryItemReorder(BaseModel):
    """Request model for reordering story items."""
    model_config = ConfigDict(extra='ignore')

    generation_ids: List[str] = Field(..., min_length=1)


class StoryItemMove(BaseModel):
    """Request model for moving a story item (position and/or track)."""
    model_config = ConfigDict(extra='ignore')

    start_time_ms: int = Field(..., ge=0)
    track: int = 0


class StoryItemTrim(BaseModel):
    """Request model for trimming a story item."""
    model_config = ConfigDict(extra='ignore')

    trim_start_ms: int = Field(..., ge=0)
    trim_end_ms: int = Field(..., ge=0)


class StoryItemSplit(BaseModel):
    """Request model for splitting a story item."""
    model_config = ConfigDict(extra='ignore')

    split_time_ms: int = Field(..., ge=0)  # Time within the clip to split at (relative to clip start)
