"""Whisper-based speech-to-text transcription."""

import logging
import numpy as np
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TranscriptResult:
    """Result of a transcription operation."""
    text: str
    language: str
    confidence: float
    segments: list[dict] | None = None


class WhisperTranscriber:
    """Speech-to-text using faster-whisper."""

    def __init__(
        self,
        model_size: str = "base",
        device: str = "auto",
        compute_type: str = "auto",
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None
        self._init_model()

    def _init_model(self) -> None:
        """Initialize the Whisper model."""
        try:
            from faster_whisper import WhisperModel

            if self.device == "auto":
                import torch
                self.device = "cuda" if torch.cuda.is_available() else "cpu"

            if self.compute_type == "auto":
                self.compute_type = "int8" if self.device == "cpu" else "float16"

            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            logger.info(
                "Whisper initialized: model=%s, device=%s, compute=%s",
                self.model_size, self.device, self.compute_type
            )
        except ImportError:
            logger.warning("faster-whisper not available")
        except Exception as e:
            logger.error("Failed to initialize Whisper: %s", e)

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> TranscriptResult:
        """Transcribe audio data to text."""
        if self._model is None:
            return TranscriptResult(text="", language="", confidence=0.0)

        try:
            # Ensure correct format
            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)

            # Normalize if needed
            if audio.max() > 1.0:
                audio = audio / 32768.0 if audio.max() > 1.0 else audio

            segments, info = self._model.transcribe(
                audio,
                beam_size=5,
                language=None,  # Auto-detect
                vad_filter=True,
            )

            texts = []
            segment_list = []
            total_conf = 0.0

            for segment in segments:
                texts.append(segment.text.strip())
                total_conf += segment.avg_logprob
                segment_list.append({
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text.strip(),
                    "avg_logprob": segment.avg_logprob,
                })

            full_text = " ".join(texts)
            avg_conf = min(1.0, max(0.0, np.exp(total_conf / max(len(texts), 1))))

            return TranscriptResult(
                text=full_text,
                language=info.language,
                confidence=avg_conf,
                segments=segment_list if segment_list else None,
            )
        except Exception as e:
            logger.error("Transcription failed: %s", e)
            return TranscriptResult(text="", language="", confidence=0.0)

    @property
    def is_available(self) -> bool:
        """Whether the model is loaded and ready."""
        return self._model is not None
