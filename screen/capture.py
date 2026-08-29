"""Screen capture abstraction layer."""

import io
import logging
import time
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class CaptureResult:
    """Result of a screen capture operation."""
    image: Image.Image
    timestamp: float
    monitor: int  # 0 = all, 1+ = specific monitor
    width: int
    height: int


class ScreenCapture:
    """Pluggable screen capture engine."""

    def __init__(
        self,
        max_width: int = 1280,
        max_height: int = 720,
        jpeg_quality: int = 85,
    ):
        self.max_width = max_width
        self.max_height = max_height
        self.jpeg_quality = jpeg_quality
        self._sct = None
        self._init_capture()

    def _init_capture(self) -> None:
        """Initialize the screen capture backend."""
        try:
            import mss
            self._sct = mss.mss()
            logger.info("Screen capture initialized (mss backend)")
        except ImportError:
            logger.warning("mss not available, screen capture disabled")

    def capture_screen(self, monitor: int = 0) -> CaptureResult | None:
        """Capture the full screen or a specific monitor."""
        if not self._sct:
            logger.error("Screen capture not initialized")
            return None

        try:
            monitor_info = self._sct.monitors[monitor]
            screenshot = self._sct.grab(monitor_info)

            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")

            # Resize if needed
            img = self._resize_if_needed(img)

            return CaptureResult(
                image=img,
                timestamp=time.time(),
                monitor=monitor,
                width=img.width,
                height=img.height,
            )
        except Exception as e:
            logger.error("Screen capture failed: %s", e)
            return None

    def capture_window(self, hwnd: int) -> CaptureResult | None:
        """Capture a specific window by handle."""
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32

            # Get window rect
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))

            monitor = {
                "top": rect.top,
                "left": rect.left,
                "width": rect.right - rect.left,
                "height": rect.bottom - rect.top,
            }

            screenshot = self._sct.grab(monitor)
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
            img = self._resize_if_needed(img)

            return CaptureResult(
                image=img,
                timestamp=time.time(),
                monitor=0,
                width=img.width,
                height=img.height,
            )
        except Exception as e:
            logger.error("Window capture failed for hwnd=%s: %s", hwnd, e)
            return None

    def get_monitors(self) -> list[dict]:
        """Get list of available monitors."""
        if not self._sct:
            return []
        return [
            {
                "id": i,
                "name": f"Monitor {i}" if i > 0 else "All Monitors",
                "top": m["top"],
                "left": m["left"],
                "width": m["width"],
                "height": m["height"],
            }
            for i, m in enumerate(self._sct.monitors)
        ]

    def _resize_if_needed(self, img: Image.Image) -> Image.Image:
        """Resize image if it exceeds max dimensions."""
        if img.width > self.max_width or img.height > self.max_height:
            ratio = min(self.max_width / img.width, self.max_height / img.height)
            new_size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(new_size, Image.Resampling.LANCZOS)
        return img

    def image_to_bytes(self, img: Image.Image, format: str = "JPEG") -> bytes:
        """Convert PIL Image to bytes."""
        buffer = io.BytesIO()
        img.save(buffer, format=format, quality=self.jpeg_quality)
        return buffer.getvalue()

    def image_to_base64(self, img: Image.Image) -> str:
        """Convert PIL Image to base64 string for Ollama."""
        import base64
        img_bytes = self.image_to_bytes(img)
        return base64.b64encode(img_bytes).decode("utf-8")
