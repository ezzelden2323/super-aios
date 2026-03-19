"""Speech recognition module using Faster-Whisper."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional, Union

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

DEFAULT_MODEL_SIZE = "base"


class TranscriptionSegment(BaseModel):
    """A single segment of transcribed speech."""

    start: float
    end: float
    text: str
    avg_logprob: float = 0.0


class TranscriptionResult(BaseModel):
    """Full transcription result."""

    text: str
    segments: list[TranscriptionSegment] = Field(default_factory=list)
    language: str = ""
    language_probability: float = 0.0
    duration: float = 0.0


class WhisperEngine:
    """Speech-to-text engine using Faster-Whisper.

    Provides audio transcription with language detection,
    timestamps, and segment-level output.
    """

    def __init__(
        self,
        model_size: str = DEFAULT_MODEL_SIZE,
        device: str = "cpu",
        compute_type: str = "int8",
    ) -> None:
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._model: object = None
        self._loaded = False

    def _load_model(self) -> None:
        """Lazy-load the Faster-Whisper model."""
        if self._loaded:
            return

        from faster_whisper import WhisperModel

        logger.info(
            "Loading Faster-Whisper model '%s' on %s (compute=%s)...",
            self._model_size,
            self._device,
            self._compute_type,
        )
        self._model = WhisperModel(
            self._model_size,
            device=self._device,
            compute_type=self._compute_type,
        )
        self._loaded = True
        logger.info("Faster-Whisper model loaded successfully.")

    def transcribe(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None,
        beam_size: int = 5,
        vad_filter: bool = True,
    ) -> TranscriptionResult:
        """Transcribe an audio file to text.

        Args:
            audio_path: Path to the audio file (WAV, MP3, etc.).
            language: Optional language code (e.g., "en", "ar"). Auto-detected if None.
            beam_size: Beam size for decoding.
            vad_filter: Whether to apply voice activity detection filtering.

        Returns:
            TranscriptionResult with full text and segments.
        """
        self._load_model()
        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        kwargs = {
            "beam_size": beam_size,
            "vad_filter": vad_filter,
        }
        if language:
            kwargs["language"] = language

        segments_iter, info = self._model.transcribe(str(path), **kwargs)  # type: ignore[union-attr]

        segments: list[TranscriptionSegment] = []
        full_text_parts: list[str] = []

        for seg in segments_iter:
            segments.append(
                TranscriptionSegment(
                    start=seg.start,
                    end=seg.end,
                    text=seg.text.strip(),
                    avg_logprob=seg.avg_logprob,
                )
            )
            full_text_parts.append(seg.text.strip())

        full_text = " ".join(full_text_parts)
        duration = segments[-1].end if segments else 0.0

        return TranscriptionResult(
            text=full_text,
            segments=segments,
            language=info.language,
            language_probability=info.language_probability,
            duration=duration,
        )

    def transcribe_bytes(
        self,
        audio_data: bytes,
        file_extension: str = ".wav",
        language: Optional[str] = None,
    ) -> TranscriptionResult:
        """Transcribe audio from raw bytes.

        Args:
            audio_data: Raw audio bytes.
            file_extension: File extension for the temp file.
            language: Optional language code.

        Returns:
            TranscriptionResult.
        """
        with tempfile.NamedTemporaryFile(suffix=file_extension, delete=False) as f:
            f.write(audio_data)
            tmp_path = f.name

        try:
            return self.transcribe(tmp_path, language=language)
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    @property
    def is_loaded(self) -> bool:
        """Whether the model is currently loaded."""
        return self._loaded

    def unload(self) -> None:
        """Unload the model to free memory."""
        self._model = None
        self._loaded = False
        logger.info("Faster-Whisper model unloaded.")
