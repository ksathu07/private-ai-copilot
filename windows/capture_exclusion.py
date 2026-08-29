"""Windows capture exclusion using SetWindowDisplayAffinity."""

import logging
import ctypes
import ctypes.wintypes as wintypes
import sys

logger = logging.getLogger(__name__)

# Windows API
user32 = ctypes.windll.user32

# SetWindowDisplayAffinity constants
WDA_EXCLUDEFROMCAPTURE = 0x00000011  # Windows 10 2004+
WDA_NONE = 0x00000000

# Define the function signature
SetWindowDisplayAffinity = user32.SetWindowDisplayAffinity
SetWindowDisplayAffinity.restype = wintypes.BOOL
SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]

GetWindowDisplayAffinity = user32.GetWindowDisplayAffinity
GetWindowDisplayAffinity.restype = wintypes.BOOL
GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


class CaptureExclusion:
    """Windows API wrapper for capture exclusion (WDA_EXCLUDEFROMCAPTURE)."""

    def __init__(self):
        self._supported = self._check_support()
        self._active_exclusions: set[int] = set()

    def _check_support(self) -> bool:
        """Check if WDA_EXCLUDEFROMCAPTURE is supported."""
        if sys.platform != "win32":
            return False

        try:
            # WDA_EXCLUDEFROMCAPTURE requires Windows 10 version 2004+ (build 19041+)
            # We can check by attempting the API call
            hwnd = user32.GetDesktopWindow()
            if not hwnd:
                return False

            # Try to check if the constant is available
            # This is a best-effort check
            logger.info("Capture exclusion support check: platform is win32")
            return True
        except Exception as e:
            logger.warning("Capture exclusion not supported: %s", e)
            return False

    @property
    def is_supported(self) -> bool:
        """Whether capture exclusion is supported on this system."""
        return self._supported

    def enable(self, hwnd: int) -> bool:
        """Enable capture exclusion for a window handle."""
        if not self._supported:
            logger.warning("Capture exclusion not supported, skipping enable")
            return False

        if hwnd <= 0:
            logger.error("Invalid window handle: %s", hwnd)
            return False

        try:
            result = SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)
            if result:
                self._active_exclusions.add(hwnd)
                logger.info("Capture exclusion enabled for hwnd=%s", hwnd)
                return True
            else:
                error = ctypes.get_last_error()
                logger.error(
                    "SetWindowDisplayAffinity failed for hwnd=%s, error=%s",
                    hwnd, error
                )
                return False
        except Exception as e:
            logger.error("Exception enabling capture exclusion: %s", e)
            return False

    def disable(self, hwnd: int) -> bool:
        """Disable capture exclusion for a window handle."""
        if not self._supported:
            return False

        try:
            result = SetWindowDisplayAffinity(hwnd, WDA_NONE)
            if result:
                self._active_exclusions.discard(hwnd)
                logger.info("Capture exclusion disabled for hwnd=%s", hwnd)
                return True
            else:
                error = ctypes.get_last_error()
                logger.error(
                    "SetWindowDisplayAffinity disable failed for hwnd=%s, error=%s",
                    hwnd, error
                )
                return False
        except Exception as e:
            logger.error("Exception disabling capture exclusion: %s", e)
            return False

    def is_enabled(self, hwnd: int) -> bool:
        """Check if capture exclusion is currently enabled for a window."""
        if not self._supported:
            return False

        try:
            affinity = wintypes.DWORD()
            result = GetWindowDisplayAffinity(hwnd, ctypes.byref(affinity))
            if result:
                return affinity.value == WDA_EXCLUDEFROMCAPTURE
            return False
        except Exception:
            return hwnd in self._active_exclusions

    def get_status_message(self) -> str:
        """Get a human-readable status message."""
        if not self._supported:
            return (
                "⚠ Capture exclusion is NOT supported on this system. "
                "Overlay may be visible in screen captures. "
                "Requires Windows 10 2004+ (build 19041+)."
            )
        if self._active_exclusions:
            return (
                f"✓ Capture exclusion is ACTIVE for {len(self._active_exclusions)} window(s). "
                "Overlay is excluded from supported capture mechanisms."
            )
        return "○ Capture exclusion is available but not currently active."
