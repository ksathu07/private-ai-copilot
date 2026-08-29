"""Global keyboard hotkey manager using ctypes."""

import logging
import ctypes
from ctypes import wintypes
from typing import Callable
import threading

logger = logging.getLogger(__name__)

# Win32 constants
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_ALT = 0x0001
MOD_NOREPEAT = 0x4000

VK_SPACE = 0x20
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
VK_A = 0x41
VK_S = 0x53
VK_M = 0x4D
VK_L = 0x4C

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Get DefWindowProcW for proper window procedure
DefWindowProcW = user32.DefWindowProcW

RegisterHotKey = user32.RegisterHotKey
UnregisterHotKey = user32.UnregisterHotKey
GetMessageW = user32.GetMessageW


class HotkeyManager:
    """Manages global keyboard hotkeys on Windows."""

    def __init__(self):
        self._hotkeys: dict[int, tuple[str, Callable]] = {}
        self._next_id = 1
        self._thread: threading.Thread | None = None
        self._running = False
        self._hwnd: int | None = None

    def _parse_hotkey(self, combo: str) -> tuple[int, int] | None:
        """Parse a hotkey string like 'Ctrl+Shift+Space' to (modifiers, vk)."""
        parts = [p.strip().lower() for p in combo.split("+")]
        modifiers = 0
        vk = 0

        for part in parts:
            if part == "ctrl" or part == "control":
                modifiers |= MOD_CONTROL
            elif part == "shift":
                modifiers |= MOD_SHIFT
            elif part == "alt":
                modifiers |= MOD_ALT
            elif part == "space":
                vk = VK_SPACE
            elif part == "enter":
                vk = VK_RETURN
            elif part == "escape" or part == "esc":
                vk = VK_ESCAPE
            elif part == "a":
                vk = VK_A
            elif part == "s":
                vk = VK_S
            elif part == "m":
                vk = VK_M
            elif part == "l":
                vk = VK_L
            else:
                try:
                    vk = int(part)
                except ValueError:
                    logger.warning("Unknown key in combo: %s", part)
                    return None

        if modifiers == 0 and vk == 0:
            return None
        return (modifiers, vk)

    def register(self, combo: str, callback: Callable) -> bool:
        """Register a global hotkey."""
        parsed = self._parse_hotkey(combo)
        if parsed is None:
            logger.error("Failed to parse hotkey: %s", combo)
            return False

        modifiers, vk = parsed
        hotkey_id = self._next_id
        self._next_id += 1

        try:
            # Use a message-only window
            hwnd = self._get_message_hwnd()
            if not hwnd:
                return False

            if not RegisterHotKey(hwnd, hotkey_id, modifiers, vk):
                logger.error("Failed to register hotkey: %s (maybe already in use)", combo)
                return False

            self._hotkeys[hotkey_id] = (combo, callback)
            logger.info("Registered hotkey: %s (id=%d)", combo, hotkey_id)
            return True
        except Exception as e:
            logger.error("Error registering hotkey %s: %s", combo, e)
            return False

    def unregister(self, combo: str) -> None:
        """Unregister a hotkey by combo string."""
        for hid, (c, _) in list(self._hotkeys.items()):
            if c == combo:
                try:
                    UnregisterHotKey(self._hwnd, hid)
                except Exception:
                    pass
                del self._hotkeys[hid]
                logger.info("Unregistered hotkey: %s", combo)
                break

    def _get_message_hwnd(self) -> int | None:
        """Create or get a hidden window for hotkey messages."""
        if self._hwnd:
            return self._hwnd

        WNDCLASS = "PrivateAICopilot_Hotkey"
        msg_hwnd = user32.FindWindowW(None, WNDCLASS)
        if msg_hwnd:
            self._hwnd = msg_hwnd
            return msg_hwnd

        # Create a hidden window (not message-only, as HWND_MESSAGE fails on 64-bit Python)
        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("style", wintypes.UINT),
                ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HANDLE),
                ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
                ("hIconSm", wintypes.HANDLE),
            ]

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpszClassName = WNDCLASS
        wc.hInstance = kernel32.GetModuleHandleW(None)
        wc.lpfnWndProc = ctypes.cast(DefWindowProcW, ctypes.c_void_p)
        wc.style = 0
        wc.cbClsExtra = 0
        wc.cbWndExtra = 0
        wc.hIcon = 0
        wc.hCursor = 0
        wc.hbrBackground = 0
        wc.lpszMenuName = None

        atom = user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            logger.error("Failed to register window class: %d", ctypes.GetLastError())
            return None

        # Create hidden window (parent=0 means desktop)
        self._hwnd = user32.CreateWindowExW(
            0, WNDCLASS, WNDCLASS, 0,
            0, 0, 0, 0,
            0, None, kernel32.GetModuleHandleW(None), None
        )

        if not self._hwnd:
            logger.error("Failed to create window: %d", ctypes.GetLastError())
            return None

        return self._hwnd

    def start(self) -> None:
        """Start the hotkey message loop in a background thread."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._message_loop, daemon=True)
        self._thread.start()

    def _message_loop(self) -> None:
        """Win32 message loop for receiving hotkey events."""
        msg = wintypes.MSG()
        while self._running:
            result = GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result == 0 or result == -1:
                break
            if msg.message == 0x0312:  # WM_HOTKEY
                hotkey_id = msg.wParam
                if hotkey_id in self._hotkeys:
                    combo, callback = self._hotkeys[hotkey_id]
                    try:
                        callback()
                    except Exception as e:
                        logger.error("Hotkey callback error for %s: %s", combo, e)

    def stop(self) -> None:
        """Stop the hotkey manager and unregister all hotkeys."""
        self._running = False
        for hid in self._hotkeys:
            try:
                UnregisterHotKey(self._hwnd, hid)
            except Exception:
                pass
        self._hotkeys.clear()
        if self._hwnd:
            try:
                user32.DestroyWindow(self._hwnd)
            except Exception:
                pass
            self._hwnd = None
        logger.info("Hotkey manager stopped")



