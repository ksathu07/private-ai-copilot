"""Windows window manager for detecting foreground applications."""

import logging
import ctypes
from ctypes import wintypes
from dataclasses import dataclass

logger = logging.getLogger(__name__)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

GetForegroundWindow = user32.GetForegroundWindow
GetWindowTextW = user32.GetWindowTextW
GetWindowTextLengthW = user32.GetWindowTextLengthW
GetWindowThreadProcessId = user32.GetWindowThreadProcessId
GetClassNameW = user32.GetClassNameW

# For process name
OpenProcess = kernel32.OpenProcess
QueryFullProcessImageNameW = kernel32.QueryFullProcessImageNameW
CloseHandle = kernel32.CloseHandle

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass
class WindowInfo:
    """Information about a detected window."""
    hwnd: int
    title: str
    process_name: str
    class_name: str
    pid: int


class WindowManager:
    """Windows window detection and management."""

    def __init__(self):
        self._cached_exclusions: set[str] = {
            "PrivateAICopilot_Hotkey",
            "Shell_TrayWnd",
            "Progman",
        }

    def get_foreground_window(self) -> WindowInfo | None:
        """Get information about the currently focused window."""
        try:
            hwnd = GetForegroundWindow()
            if not hwnd:
                return None

            # Get window title
            length = GetWindowTextLengthW(hwnd)
            if length == 0:
                return None

            buf = ctypes.create_unicode_buffer(length + 1)
            GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value

            # Get class name
            class_buf = ctypes.create_unicode_buffer(256)
            GetClassNameW(hwnd, class_buf, 256)
            class_name = class_buf.value

            # Get process info
            pid = wintypes.DWORD()
            GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

            process_name = self._get_process_name(pid.value)

            return WindowInfo(
                hwnd=hwnd,
                title=title,
                process_name=process_name,
                class_name=class_name,
                pid=pid.value,
            )
        except Exception as e:
            logger.error("Error getting foreground window: %s", e)
            return None

    def _get_process_name(self, pid: int) -> str:
        """Get process executable name from PID."""
        try:
            process_handle = OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION, False, pid
            )
            if not process_handle:
                return "unknown"

            buf = ctypes.create_unicode_buffer(260)
            size = wintypes.DWORD(260)
            result = QueryFullProcessImageNameW(
                process_handle, 0, buf, ctypes.byref(size)
            )
            CloseHandle(process_handle)

            if result:
                path = buf.value
                return path.split("\\")[-1].replace(".exe", "")
            return "unknown"
        except Exception:
            return "unknown"

    def get_window_by_hwnd(self, hwnd: int) -> WindowInfo | None:
        """Get window info by handle."""
        try:
            length = GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value

            class_buf = ctypes.create_unicode_buffer(256)
            GetClassNameW(hwnd, class_buf, 256)
            class_name = class_buf.value

            pid = wintypes.DWORD()
            GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            process_name = self._get_process_name(pid.value)

            return WindowInfo(
                hwnd=hwnd,
                title=title,
                process_name=process_name,
                class_name=class_name,
                pid=pid.value,
            )
        except Exception as e:
            logger.error("Error getting window info for hwnd %s: %s", hwnd, e)
            return None

    def is_excluded(self, window_info: WindowInfo) -> bool:
        """Check if a window should be excluded from capture."""
        return (
            window_info.class_name in self._cached_exclusions
            or window_info.process_name.lower() in ("privateai", "copilot")
        )

    def get_application_context(self) -> dict:
        """Get current application context for AI processing."""
        window = self.get_foreground_window()
        if not window:
            return {"application": "unknown", "title": ""}

        return {
            "application": window.process_name,
            "title": window.title,
            "hwnd": window.hwnd,
            "class": window.class_name,
        }
