"""
STT (Speech-to-Text) module - delegates to backend abstraction layer.
"""

from typing import Optional
from .backends import get_stt_backend, STTBackend


def get_whisper_model() -> STTBackend:
    """
    Get STT backend instance (MLX or PyTorch based on platform).
    
    Returns:
        STT backend instance
    """
    return get_stt_backend(engine="whisper")


def get_stt_model(engine: str = "auto") -> STTBackend:
    """Get STT backend instance for selected engine."""
    return get_stt_backend(engine=engine)


def unload_whisper_model():
    """Unload Whisper model to free memory."""
    backend = get_stt_backend(engine="whisper")
    backend.unload_model()


def unload_stt_model(engine: str = "auto"):
    """Unload selected STT engine model to free memory."""
    backend = get_stt_backend(engine=engine)
    backend.unload_model()
