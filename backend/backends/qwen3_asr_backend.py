"""Qwen3-ASR backend implementing STTBackend protocol."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from ..platform_detect import get_backend_type

logger = logging.getLogger("backend.backends.qwen3_asr_backend")


class Qwen3ASRBackend:
    """Qwen3-ASR backend with MLX/PyTorch auto selection."""

    def __init__(self, model_size: str = "1.7B"):
        self.model_size = model_size
        self.model = None
        self.platform = get_backend_type()
        self._loaded = False

        if not self._has_runtime_support():
            raise RuntimeError("Qwen3-ASR runtime package not available")

    def _has_runtime_support(self) -> bool:
        """Check whether at least one Qwen3-ASR runtime is importable."""
        if self.platform == "mlx":
            try:
                import mlx_qwen3_asr  # noqa: F401
                return True
            except Exception:
                pass

        try:
            import qwen_asr  # noqa: F401
            return True
        except Exception:
            return False

    async def load_model(self, model_size: str = "1.7B") -> None:
        target_size = model_size or self.model_size
        if self._loaded and self.model is not None and target_size == self.model_size:
            return
        await asyncio.to_thread(self._load_model_sync, target_size)

    load_model_async = load_model

    def _load_model_sync(self, model_size: str) -> None:
        start = time.perf_counter()

        model_id = f"Qwen/Qwen3-ASR-{model_size}"
        if self.platform == "mlx":
            model_id = f"mlx-community/Qwen3-ASR-{model_size}"

        # Try MLX variant first on Apple Silicon
        if self.platform == "mlx":
            try:
                from mlx_qwen3_asr import load_model as load_mlx_model

                self.model = load_mlx_model(model_id)
                self.model_size = model_size
                self._loaded = True
                logger.info("Qwen3-ASR loaded platform=MLX model=%s latency_ms=%.2f", model_id, (time.perf_counter() - start) * 1000)
                return
            except Exception as exc:
                logger.warning("MLX Qwen3-ASR load failed, trying PyTorch package: %s", exc)

        # PyTorch/general package
        try:
            from qwen_asr import QwenASR

            self.model = QwenASR.from_pretrained(model_id)
            self.model_size = model_size
            self._loaded = True
            logger.info("Qwen3-ASR loaded platform=PyTorch model=%s latency_ms=%.2f", model_id, (time.perf_counter() - start) * 1000)
        except Exception as exc:
            self.model = None
            self._loaded = False
            raise RuntimeError(f"Failed to load Qwen3-ASR ({model_id}): {exc}") from exc

    async def transcribe(self, audio_path: str, language: Optional[str] = None) -> str:
        await self.load_model(self.model_size)

        def _transcribe_sync() -> str:
            start = time.perf_counter()
            kwargs = {}
            if language:
                kwargs["language"] = language

            # qwen-asr python packages generally support path input.
            # Keep parsing resilient for dict/string responses.
            result = self.model.transcribe(audio_path, **kwargs)

            if isinstance(result, str):
                text = result.strip()
            elif isinstance(result, dict):
                text = str(result.get("text", "")).strip()
            else:
                text = str(result).strip()

            logger.info("Qwen3-ASR transcribe done chars=%s latency_ms=%.2f", len(text), (time.perf_counter() - start) * 1000)
            return text

        return await asyncio.to_thread(_transcribe_sync)

    def unload_model(self) -> None:
        self.model = None
        self._loaded = False

    def is_loaded(self) -> bool:
        return bool(self._loaded and self.model is not None)
