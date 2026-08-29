"""Windows-specific platform modules."""

from .hotkeys import HotkeyManager
from .capture_exclusion import CaptureExclusion
from .window_manager import WindowManager

__all__ = ["HotkeyManager", "CaptureExclusion", "WindowManager"]
