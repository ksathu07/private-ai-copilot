"""Active window capture and detection."""

import logging

logger = logging.getLogger(__name__)


class ActiveWindowCapture:
    """Captures the currently active (foreground) window."""

    def __init__(self):
        pass

    def capture(self, screen_capture, window_manager):
        """Capture the currently active window."""
        window = window_manager.get_foreground_window()
        if not window:
            return None

        return screen_capture.capture_window(window.hwnd)

    def get_active_window_info(self, window_manager):
        """Get info about the active window."""
        return window_manager.get_foreground_window()
