"""Status indicator showing what the application is currently monitoring."""

import logging
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Qt, Signal

logger = logging.getLogger(__name__)


class StatusIndicator(QWidget):
    """Compact status dots showing monitoring state."""

    click_status = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._screen_active = False
        self._audio_active = False
        self._mic_active = False
        self._ai_active = False
        self._capture_protected = False
        self._setup_ui()
        self._apply_styling()

    def _setup_ui(self) -> None:
        self.setFixedHeight(28)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 8, 2)
        layout.setSpacing(12)

        self._screen_label = self._make_indicator("Screen")
        self._audio_label = self._make_indicator("System Audio")
        self._mic_label = self._make_indicator("Microphone")
        self._ai_label = self._make_indicator("Local AI")
        self._capture_label = self._make_indicator("Capture Protection")

        for lbl in [
            self._screen_label, self._audio_label, self._mic_label,
            self._ai_label, self._capture_label
        ]:
            layout.addWidget(lbl)

        layout.addStretch()

        click_btn = QPushButton("📋 Status")
        click_btn.setObjectName("statusClickBtn")
        click_btn.clicked.connect(self.click_status)
        layout.addWidget(click_btn)

    def _make_indicator(self, name: str) -> QLabel:
        """Create a status indicator label."""
        label = QLabel(f"○ {name}")
        label.setObjectName("statusDot")
        label.setStyleSheet("color: #666; font-size: 11px;")
        return label

    def update_status(
        self, screen: bool = False, audio: bool = False,
        mic: bool = False, ai: bool = False, capture_protected: bool = False
    ) -> None:
        """Update all status indicators."""
        self._screen_active = screen
        self._audio_active = audio
        self._mic_active = mic
        self._ai_active = ai
        self._capture_protected = capture_protected

        self._update_label(self._screen_label, "Screen", screen)
        self._update_label(self._audio_label, "System Audio", audio)
        self._update_label(self._mic_label, "Microphone", mic)
        self._update_label(self._ai_label, "Local AI", ai)
        self._update_label(self._capture_label, "Capture Protection", capture_protected, error=False)

    def _update_label(self, label: QLabel, name: str, active: bool, error: bool = False) -> None:
        """Update a single indicator."""
        if error:
            symbol = "●"
            color = "#e74c3c"
        elif active:
            symbol = "●"
            color = "#2ecc71"
        else:
            symbol = "○"
            color = "#666"

        label.setText(f"{symbol} {name}")
        label.setStyleSheet(f"color: {color}; font-size: 11px;")

    def set_error(self, label_name: str, error_msg: str = "") -> None:
        """Mark a specific indicator as error state."""
        mapping = {
            "screen": self._screen_label,
            "audio": self._audio_label,
            "mic": self._mic_label,
            "ai": self._ai_label,
            "capture": self._capture_label,
        }
        label = mapping.get(label_name)
        if label:
            tooltip = f"Error: {error_msg}" if error_msg else "Error"
            label.setStyleSheet("color: #e74c3c; font-size: 11px;")
            label.setText(f"● {label_name.title()}")
            label.setToolTip(tooltip)

    def _apply_styling(self) -> None:
        self.setStyleSheet("""
            #statusClickBtn {
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 4px;
                color: #888;
                font-size: 10px;
                padding: 2px 8px;
            }
            #statusClickBtn:hover {
                background: rgba(255, 255, 255, 0.06);
                color: #aaa;
            }
        """)
