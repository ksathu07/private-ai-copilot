"""Compact floating overlay bar."""

import logging
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QLineEdit, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, QPoint, QPropertyAnimation, QEasingCurve, Signal
from PySide6.QtGui import QColor, QKeyEvent

logger = logging.getLogger(__name__)


class FloatingOverlay(QWidget):
    """Compact floating search/chat bar that stays on top."""

    # Signals
    submit_query = Signal(str)       # User submitted a query
    expand_requested = Signal()      # User wants the full chat
    toggle_mic = Signal()            # Toggle microphone
    open_settings = Signal()         # Open settings
    toggle_visibility = Signal()     # Show/hide overlay

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos: QPoint | None = None
        self._setup_ui()
        self._apply_styling()

    def _setup_ui(self) -> None:
        """Build the compact overlay UI."""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Window
        )
        # self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(420, 48)

        # Main container
        self._container = QWidget(self)
        self._container.setObjectName("overlayContainer")

        layout = QHBoxLayout(self._container)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

        # Logo / brand
        self._logo = QLabel("✦")
        self._logo.setObjectName("overlayLogo")
        self._logo.setFixedSize(24, 24)
        self._logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._logo)

        # Search/input field
        self._input = QLineEdit()
        self._input.setObjectName("overlayInput")
        self._input.setPlaceholderText("Ask AI...")
        self._input.setFrame(False)
        self._input.returnPressed.connect(self._on_submit)
        layout.addWidget(self._input, 1)

        # Mic button
        self._mic_btn = QPushButton("🎙")
        self._mic_btn.setObjectName("overlayMicBtn")
        self._mic_btn.setFixedSize(28, 28)
        self._mic_btn.setToolTip("Toggle microphone")
        self._mic_btn.clicked.connect(self.toggle_mic)
        layout.addWidget(self._mic_btn)

        # Settings button
        self._settings_btn = QPushButton("⚙")
        self._settings_btn.setObjectName("overlaySettingsBtn")
        self._settings_btn.setFixedSize(28, 28)
        self._settings_btn.setToolTip("Settings")
        self._settings_btn.clicked.connect(self.open_settings)
        layout.addWidget(self._settings_btn)

        # Expand button
        self._expand_btn = QPushButton("⤢")
        self._expand_btn.setObjectName("overlayExpandBtn")
        self._expand_btn.setFixedSize(28, 28)
        self._expand_btn.setToolTip("Expand chat")
        self._expand_btn.clicked.connect(self.expand_requested)
        layout.addWidget(self._expand_btn)

        container_layout = QVBoxLayout(self)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.addWidget(self._container)

        # Drop shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 80))
        self._container.setGraphicsEffect(shadow)

    def _apply_styling(self) -> None:
        """Apply dark theme styling."""
        self.setStyleSheet("""
            FloatingOverlay {
                background-color: #1e1e1e;
                border-radius: 12px;
                border: 3px solid #ff00ff;
            }
            #overlayContainer {
                background-color: #1e1e1e;
                border-radius: 12px;
                border: 3px solid #ff00ff;
            }
            #overlayLogo {
                color: #ff00ff;
                font-size: 18px;
                font-weight: bold;
            }
            #overlayInput {
                background: #2d2d2d;
                color: #ffffff;
                font-size: 16px;
                padding: 8px 12px;
                border: 2px solid #ff00ff;
                border-radius: 8px;
            }
            #overlayInput::placeholder {
                color: #aaaaaa;
            }
            #overlayMicBtn, #overlaySettingsBtn, #overlayExpandBtn {
                background: #2d2d2d;
                border: 2px solid #ff00ff;
                border-radius: 8px;
                font-size: 18px;
                color: #ff00ff;
                min-width: 36px;
            }
            #overlayMicBtn:hover, #overlaySettingsBtn:hover, #overlayExpandBtn:hover {
                background: #ff00ff;
                color: #000000;
            }
            #overlayMicBtn:pressed, #overlaySettingsBtn:pressed, #overlayExpandBtn:pressed {
                background: #cc00cc;
            }
        """)

    def _on_submit(self) -> None:
        """Handle query submission."""
        text = self._input.text().strip()
        if text:
            self.submit_query.emit(text)
            self._input.clear()

    def set_focus_input(self) -> None:
        """Focus the input field."""
        self._input.setFocus()
        self.activateWindow()

    def set_mic_active(self, active: bool) -> None:
        """Update mic button visual state."""
        self._mic_btn.setStyleSheet(
            "background: rgba(124, 106, 239, 0.4); border-radius: 6px;"
            if active else ""
        )

    # --- Drag support ---

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.toggle_visibility.emit()
        elif event.key() == Qt.Key.Key_Space and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.expand_requested.emit()
        else:
            super().keyPressEvent(event)
