# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Private AI Copilot.

Build with:
    pyinstaller build/PrivateAICopilot.spec

Or use the build script:
    build\build.bat

Output:
    dist/PrivateAICopilot/PrivateAICopilot.exe
"""

import os
import sys
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────
SPEC_DIR = Path(SPECPATH) if 'SPECPATH' in dir() else Path(os.path.dirname(SPECPATH))
PROJECT_ROOT = SPEC_DIR.parent
ICON_PATH = SPEC_DIR / "icons" / "app_icon.ico"

# ── Data files to bundle ───────────────────────────────────────────────────
# Format: (source, destination_in_bundle)
datas = [
    # Default config
    (str(PROJECT_ROOT / "config" / "defaults.yaml"), "config"),

    # .env example
    (str(PROJECT_ROOT / ".env.example"), "."),

    # README
    (str(PROJECT_ROOT / "README.md"), "."),

    # Create data directory at runtime
    # (The app creates data/ and logs/ at runtime, but we ensure the dir exists)
]

# ── Hidden imports ─────────────────────────────────────────────────────────
# PyInstaller can't always detect these dynamic imports
hiddenimports = [
    # PySide6
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",

    # Audio
    "sounddevice",
    "soundfile",
    "pyaudiowpatch",

    # Screen capture
    "mss",
    "mss.tools",

    # OCR (optional — may not be installed)
    "paddleocr",
    "paddlepaddle",

    # Whisper (optional)
    "faster_whisper",

    # AI
    "aiohttp",
    "aiohttp.client_ws",

    # Windows
    "comtypes",
    "comtypes.client",
    "win32gui",
    "win32con",
    "win32api",

    # Core
    "numpy",
    "PIL",
    "yaml",
    "psutil",

    # Markdown rendering
    "markdown",
    "pygments",
    "pygments.lexers",
    "pygments.formatters",
]

# ── Exclude heavy modules not needed ───────────────────────────────────────
excludes = [
    "tkinter",
    "matplotlib",
    "scipy",
    "pandas",
    "notebook",
    "IPython",
    "jupyter",
    "pytest",
    "unittest",
    "xmlrpc",
    "pydoc",
    "doctest",
]

# ── Analysis ───────────────────────────────────────────────────────────────
a = Analysis(
    [str(PROJECT_ROOT / "main.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,  # -O1 optimization
)

# ── PYZ (Python bytecode archive) ──────────────────────────────────────────
pyz = PYZ(a.pure, a.zipped_data)

# ── EXE ────────────────────────────────────────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # We want a folder (onedir), not a single file
    name="PrivateAICopilot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,              # Compress with UPX if available
    upx_exclude=[],
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_PATH) if ICON_PATH.exists() else None,
    version_info=None,      # Could add a version-info file here
    console=False,          # No console window (GUI app)
    disable_windowed_traceback=False,
)

# ── COLLECT ────────────────────────────────────────────────────────────────
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PrivateAICopilot",
)
