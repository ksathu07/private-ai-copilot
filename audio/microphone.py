"""Microphone audio capture."""

import logging
import threading
import numpy as np
from typing import Callable

logger = logging.getLogger(__name__)


class MicrophoneCapture:
    """Captures microphone audio in a background thread."""

    def __init__(self, sample_rate: int = 16000, channels: int = 1):
        self.sample_rate = sample_rate
        self.channels = channels
        self._recording = False
        self._stream = None
        self._callback: Callable | None = None

    def start(self, callback: Callable[[np.ndarray], None]) -> bool:
        """Start capturing microphone audio."""
        if self._recording:
            return False

        try:
            import sounddevice as sd

            self._callback = callback
            self._recording = True

            def audio_callback(indata, frames, time_info, status):
                if self._recording and self._callback:
                    self._callback(indata.copy())

            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                callback=audio_callback,
                dtype="float32",
            )
            self._stream.start()
            logger.info("Microphone capture started")
            return True
        except ImportError:
            logger.error("sounddevice not available")
            return False
        except Exception as e:
            logger.error("Failed to start microphone capture: %s", e)
            return False

    def stop(self) -> None:
        """Stop capturing microphone audio."""
        self._recording = False
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as e:
                logger.error("Error stopping microphone stream: %s", e)
            self._stream = None
        logger.info("Microphone capture stopped")

    @property
    def is_recording(self) -> bool:
        return self._recording
