"""System audio capture using WASAPI loopback (Windows)."""

import logging
import threading
import numpy as np
from typing import Callable

logger = logging.getLogger(__name__)


class SystemAudioCapture:
    """Captures system audio via WASAPI loopback."""

    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self._recording = False
        self._stream = None
        self._callback: Callable | None = None

    def start(self, callback: Callable[[np.ndarray], None]) -> bool:
        """Start capturing system audio via WASAPI loopback."""
        if self._recording:
            return False

        try:
            self._callback = callback
            self._recording = True

            # Try pyaudiowpatch first (WASAPI loopback support)
            try:
                self._start_wasapi_loopback()
            except ImportError:
                logger.warning("pyaudiowpatch not available, trying sounddevice")
                self._start_sounddevice_loopback()

            logger.info("System audio capture started")
            return True
        except Exception as e:
            logger.error("Failed to start system audio capture: %s", e)
            self._recording = False
            return False

    def _start_wasapi_loopback(self) -> None:
        """Start WASAPI loopback capture."""
        import pyaudiowpatch as pyaudio

        p = pyaudio.PyAudio()

        # Find loopback device
        wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        default_speakers = p.get_device_info_by_index(
            wasapi_info["defaultOutputDevice"]
        )

        loopback = p.get_device_info_by_index(
            default_speakers["defaultLoopbackDevice"]
        )

        self._stream = p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=self.sample_rate,
            input=True,
            input_device_index=loopback["index"],
            frames_per_buffer=1024,
            stream_callback=self._wasapi_callback,
        )
        self._stream.start_stream()

    def _wasapi_callback(self, in_data, frame_count, time_info, status):
        """WASAPI stream callback."""
        if self._recording and self._callback:
            audio = np.frombuffer(in_data, dtype=np.int16).astype(np.float32) / 32768.0
            self._callback(audio)
        return (None, pyaudio.paContinue)

    def _start_sounddevice_loopback(self) -> None:
        """Fallback using sounddevice."""
        import sounddevice as sd

        def audio_callback(indata, frames, time_info, status):
            if self._recording and self._callback:
                self._callback(indata.copy())

        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            callback=audio_callback,
            dtype="float32",
            device=None,  # Default device
        )
        self._stream.start()

    def stop(self) -> None:
        """Stop capturing system audio."""
        self._recording = False
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as e:
                logger.error("Error stopping system audio stream: %s", e)
            self._stream = None
        logger.info("System audio capture stopped")

    @property
    def is_recording(self) -> bool:
        return self._recording


# Import for callback type
import pyaudiowpatch as pyaudio  # noqa: F401 - lazy, only if available
