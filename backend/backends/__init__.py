"""
Backend abstraction layer for TTS and STT.

Provides a unified interface for MLX and PyTorch backends.
"""

from typing import Protocol, Optional, Tuple, List
from typing_extensions import runtime_checkable
import numpy as np
import asyncio
from contextlib import asynccontextmanager
import logging

from ..platform_detect import get_backend_type

logger = logging.getLogger("backend.backends")


@runtime_checkable
class TTSBackend(Protocol):
    """Protocol for TTS backend implementations."""
    
    async def load_model(self, model_size: str) -> None:
        """Load TTS model."""
        ...
    
    async def create_voice_prompt(
        self,
        audio_path: str,
        reference_text: str,
        use_cache: bool = True,
    ) -> Tuple[dict, bool]:
        """
        Create voice prompt from reference audio.
        
        Returns:
            Tuple of (voice_prompt_dict, was_cached)
        """
        ...
    
    async def combine_voice_prompts(
        self,
        audio_paths: List[str],
        reference_texts: List[str],
    ) -> Tuple[np.ndarray, str]:
        """
        Combine multiple voice prompts.
        
        Returns:
            Tuple of (combined_audio_array, combined_text)
        """
        ...
    
    async def generate(
        self,
        text: str,
        voice_prompt: dict,
        language: str = "en",
        seed: Optional[int] = None,
        instruct: Optional[str] = None,
    ) -> Tuple[np.ndarray, int]:
        """
        Generate audio from text.
        
        Returns:
            Tuple of (audio_array, sample_rate)
        """
        ...
    
    def unload_model(self) -> None:
        """Unload model to free memory."""
        ...
    
    def is_loaded(self) -> bool:
        """Check if model is loaded."""
        ...
    
    def _get_model_path(self, model_size: str) -> str:
        """
        Get model path for a given size.
        
        Returns:
            Model path or HuggingFace Hub ID
        """
        ...


@runtime_checkable
class STTBackend(Protocol):
    """Protocol for STT (Speech-to-Text) backend implementations."""
    
    async def load_model(self, model_size: str) -> None:
        """Load STT model."""
        ...
    
    async def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
    ) -> str:
        """
        Transcribe audio to text.
        
        Returns:
            Transcribed text
        """
        ...
    
    def unload_model(self) -> None:
        """Unload model to free memory."""
        ...
    
    def is_loaded(self) -> bool:
        """Check if model is loaded."""
        ...


# Global backend instances
_tts_backend: Optional[TTSBackend] = None
_stt_backend: Optional[STTBackend] = None
_whisper_stt_backend: Optional[STTBackend] = None
_qwen3_stt_backend: Optional[STTBackend] = None

# Global singletons for inference concurrency control
tts_semaphore = asyncio.Semaphore(1)
stt_semaphore = asyncio.Semaphore(1)


def get_tts_backend() -> TTSBackend:
    """
    Get or create TTS backend instance based on platform.
    
    Returns:
        TTS backend instance (MLX or PyTorch)
    """
    global _tts_backend
    
    if _tts_backend is None:
        backend_type = get_backend_type()
        
        if backend_type == "mlx":
            from .mlx_backend import MLXTTSBackend
            _tts_backend = MLXTTSBackend()
        else:
            from .pytorch_backend import PyTorchTTSBackend
            _tts_backend = PyTorchTTSBackend()
    
    return _tts_backend


def get_stt_backend(engine: str = "auto") -> STTBackend:
    """
    Get or create STT backend instance based on platform.
    
    Returns:
        STT backend instance (MLX or PyTorch)
    """
    global _stt_backend, _whisper_stt_backend, _qwen3_stt_backend

    normalized_engine = (engine or "auto").lower()
    if normalized_engine not in {"auto", "whisper", "qwen3-asr"}:
        raise ValueError(f"Unsupported STT engine: {engine}")

    if normalized_engine == "whisper":
        if _whisper_stt_backend is None:
            backend_type = get_backend_type()
            if backend_type == "mlx":
                from .mlx_backend import MLXSTTBackend
                _whisper_stt_backend = MLXSTTBackend()
            else:
                from .pytorch_backend import PyTorchSTTBackend
                _whisper_stt_backend = PyTorchSTTBackend()
        _stt_backend = _whisper_stt_backend
        return _stt_backend

    # auto and qwen3-asr both prefer Qwen3-ASR first
    if _qwen3_stt_backend is None:
        try:
            from .qwen3_asr_backend import Qwen3ASRBackend
            _qwen3_stt_backend = Qwen3ASRBackend()
        except Exception as exc:
            logger.warning("Qwen3-ASR backend unavailable, fallback to Whisper: %s", exc)
            _qwen3_stt_backend = None

    if _qwen3_stt_backend is not None:
        _stt_backend = _qwen3_stt_backend
        return _stt_backend

    # fallback
    logger.warning("Using Whisper fallback for STT engine=%s", normalized_engine)
    return get_stt_backend(engine="whisper")


@asynccontextmanager
async def inference_slot(kind: str, timeout_seconds: float = 60.0):
    """Acquire a global inference semaphore with timeout."""
    semaphore = tts_semaphore if kind == "tts" else stt_semaphore
    start = asyncio.get_event_loop().time()
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=timeout_seconds)
    except asyncio.TimeoutError as exc:
        waited = asyncio.get_event_loop().time() - start
        logger.warning("Inference queue timeout kind=%s waited=%.3fs", kind, waited)
        raise TimeoutError("Server busy, please try again") from exc

    try:
        yield
    finally:
        semaphore.release()


def reset_backends():
    """Reset backend instances (useful for testing)."""
    global _tts_backend, _stt_backend, _whisper_stt_backend, _qwen3_stt_backend
    _tts_backend = None
    _stt_backend = None
    _whisper_stt_backend = None
    _qwen3_stt_backend = None
