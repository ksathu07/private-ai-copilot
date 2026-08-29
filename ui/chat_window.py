"""Expanded chat interface window."""

import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QPushButton, QComboBox, QScrollArea, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont, QTextCursor

logger = logging.getLogger(__name__)


class ChatMessage(QFrame):
    """A single chat message bubble."""

    def __init__(self, role: str, content: str, parent=None):
        super().__init__(parent)
        self.role = role
        self._setup_ui(content)

    def _setup_ui(self, content: str) -> None:
        self.setObjectName("chatMessage")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)

        # Role label
        role_label = QLabel("You" if self.role == "user" else "AI")
        role_label.setObjectName("chatRole")
        role_label.setStyleSheet(
            "color: #7c6aef; font-weight: bold; font-size: 12px;"
            if self.role == "assistant" else
            "color: #4a9eff; font-weight: bold; font-size: 12px;"
        )
        layout.addWidget(role_label)

        # Content
        content_label = QLabel(content)
        content_label.setObjectName("chatContent")
        content_label.setWordWrap(True)
        content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        content_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(content_label)

        # Actions
        actions = QHBoxLayout()
        actions.setSpacing(4)

        copy_btn = QPushButton("📋")
        copy_btn.setObjectName("chatAction")
        copy_btn.setToolTip("Copy")
        copy_btn.setFixedSize(24, 24)
        copy_btn.clicked.connect(lambda: self._copy_text(content))
        actions.addWidget(copy_btn)

        if self.role == "assistant":
            regen_btn = QPushButton("🔄")
            regen_btn.setObjectName("chatAction")
            regen_btn.setToolTip("Regenerate")
            regen_btn.setFixedSize(24, 24)
            actions.addWidget(regen_btn)

        actions.addStretch()
        layout.addLayout(actions)

    def _copy_text(self, text: str) -> None:
        from PySide6.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(text)


class ChatWindow(QWidget):
    """Full expanded chat interface."""

    # Signals
    send_message = Signal(str)
    request_screen_capture = Signal()
    toggle_mic = Signal()
    clear_context = Signal()
    new_session = Signal()
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._messages: list[ChatMessage] = []
        self._setup_ui()
        self._apply_styling()

    def _setup_ui(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(500, 500)

        # Main container
        self._container = QWidget(self)
        self._container.setObjectName("chatContainer")

        main_layout = QVBoxLayout(self._container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Header ---
        header = QWidget()
        header.setObjectName("chatHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 10, 16, 10)

        title = QLabel("✦ Private AI Copilot")
        title.setObjectName("chatTitle")
        header_layout.addWidget(title)

        header_layout.addStretch()

        # Minimize
        min_btn = QPushButton("−")
        min_btn.setObjectName("chatHeaderBtn")
        min_btn.setFixedSize(28, 28)
        min_btn.clicked.connect(self.close_requested)
        header_layout.addWidget(min_btn)

        # Close
        close_btn = QPushButton("×")
        close_btn.setObjectName("chatHeaderBtn")
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.close_requested)
        header_layout.addWidget(close_btn)

        main_layout.addWidget(header)

        # --- Status bar ---
        status = QWidget()
        status.setObjectName("chatStatusBar")
        status_layout = QHBoxLayout(status)
        status_layout.setContentsMargins(16, 6, 16, 6)

        self._context_label = QLabel("● Screen  ● System Audio  ○ Microphone  ● Local AI")
        self._context_label.setObjectName("contextIndicator")
        status_layout.addWidget(self._context_label)
        status_layout.addStretch()

        main_layout.addWidget(status)

        # Separator
        sep = QFrame()
        sep.setObjectName("chatSep")
        sep.setFrameShape(QFrame.Shape.HLine)
        main_layout.addWidget(sep)

        # --- Messages area ---
        scroll = QScrollArea()
        scroll.setObjectName("chatScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._messages_widget = QWidget()
        self._messages_layout = QVBoxLayout(self._messages_widget)
        self._messages_layout.setContentsMargins(16, 12, 16, 12)
        self._messages_layout.setSpacing(8)
        self._messages_layout.addStretch()

        scroll.setWidget(self._messages_widget)
        main_layout.addWidget(scroll, 1)

        # Separator
        sep2 = QFrame()
        sep2.setObjectName("chatSep")
        sep2.setFrameShape(QFrame.Shape.HLine)
        main_layout.addWidget(sep2)

        # --- Context info ---
        ctx_widget = QWidget()
        ctx_layout = QHBoxLayout(ctx_widget)
        ctx_layout.setContentsMargins(16, 8, 16, 4)

        # Model selector
        self._model_combo = QComboBox()
        self._model_combo.setObjectName("modelSelector")
        self._model_combo.setFixedWidth(160)
        self._model_combo.addItems(["llama3.2", "llava", "phi3"])
        ctx_layout.addWidget(self._model_combo)

        ctx_layout.addStretch()

        # New session button
        new_btn = QPushButton("New Session")
        new_btn.setObjectName("chatActionBtn")
        new_btn.clicked.connect(self.new_session)
        ctx_layout.addWidget(new_btn)

        # Clear context button
        clear_btn = QPushButton("Clear Context")
        clear_btn.setObjectName("chatActionBtn")
        clear_btn.clicked.connect(self.clear_context)
        ctx_layout.addWidget(clear_btn)

        main_layout.addWidget(ctx_widget)

        # --- Input area ---
        input_area = QWidget()
        input_area.setObjectName("chatInputArea")
        input_layout = QVBoxLayout(input_area)
        input_layout.setContentsMargins(16, 8, 16, 12)

        # Action buttons
        actions_row = QHBoxLayout()
        actions_row.setSpacing(6)

        self._screen_btn = QPushButton("📷 Screen")
        self._screen_btn.setObjectName("chatInputAction")
        self._screen_btn.setCheckable(True)
        self._screen_btn.clicked.connect(self.request_screen_capture)
        actions_row.addWidget(self._screen_btn)

        self._audio_btn = QPushButton("🎙 Audio")
        self._audio_btn.setObjectName("chatInputAction")
        self._audio_btn.setCheckable(True)
        self._audio_btn.clicked.connect(self.toggle_mic)
        actions_row.addWidget(self._audio_btn)

        self._file_btn = QPushButton("📎 File")
        self._file_btn.setObjectName("chatInputAction")
        self._file_btn.setCheckable(True)
        actions_row.addWidget(self._file_btn)

        actions_row.addStretch()
        input_layout.addLayout(actions_row)

        # Text input + send
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self._input = QTextEdit()
        self._input.setObjectName("chatInput")
        self._input.setPlaceholderText("Ask about your screen...")
        self._input.setMaximumHeight(80)
        self._input.installEventFilter(self)
        input_row.addWidget(self._input, 1)

        send_container = QVBoxLayout()
        send_container.setSpacing(4)

        self._send_btn = QPushButton("➤")
        self._send_btn.setObjectName("chatSendBtn")
        self._send_btn.setFixedSize(36, 36)
        self._send_btn.clicked.connect(self._on_send)
        send_container.addWidget(self._send_btn)

        self._stop_btn = QPushButton("■")
        self._stop_btn.setObjectName("chatStopBtn")
        self._stop_btn.setFixedSize(36, 28)
        self._stop_btn.setVisible(False)
        send_container.addWidget(self._stop_btn)

        send_container.addStretch()
        input_row.addLayout(send_container)

        input_layout.addLayout(input_row)
        main_layout.addWidget(input_area)

        # Set main layout on self
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._container)

    def eventFilter(self, obj, event):
        """Handle Enter key in input."""
        if obj == self._input and event.type() == event.Type.KeyPress:
            if event.key() == Qt.Key.Key_Return and not (
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            ):
                self._on_send()
                return True
        return super().eventFilter(obj, event)

    def _on_send(self) -> None:
        """Send the current message."""
        text = self._input.toPlainText().strip()
        if text:
            self.add_message("user", text)
            self._input.clear()
            self.send_message.emit(text)

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the chat."""
        msg = ChatMessage(role, content)
        self._messages.append(msg)
        # Insert before the stretch
        self._messages_layout.insertWidget(self._messages_layout.count() - 1, msg)

        # Scroll to bottom
        QTimer.singleShot(50, self._scroll_to_bottom)

    def append_to_last(self, text: str) -> None:
        """Append text to the last assistant message (streaming)."""
        if self._messages and self._messages[-1].role == "assistant":
            content_label = self._messages[-1].findChild(QLabel, "chatContent")
            if content_label:
                content_label.setText(content_label.text() + text)

    def set_streaming(self, is_streaming: bool) -> None:
        """Toggle streaming mode UI."""
        self._send_btn.setVisible(not is_streaming)
        self._stop_btn.setVisible(is_streaming)
        self._input.setEnabled(not is_streaming)

    def set_models(self, models: list[str]) -> None:
        """Update the model selector."""
        self._model_combo.clear()
        self._model_combo.addItems(models)

    def get_selected_model(self) -> str:
        """Get currently selected model."""
        return self._model_combo.currentText()

    def set_context_status(self, screen: bool, system_audio: bool, mic: bool, local_ai: bool) -> None:
        """Update the context indicator."""
        parts = []
        parts.append(f"{'●' if screen else '○'} Screen")
        parts.append(f"{'●' if system_audio else '○'} System Audio")
        parts.append(f"{'●' if mic else '○'} Microphone")
        parts.append(f"{'●' if local_ai else '○'} Local AI")
        self._context_label.setText("  ".join(parts))

    def _scroll_to_bottom(self) -> None:
        """Scroll chat to bottom."""
        scroll = self.findChild(QScrollArea, "chatScroll")
        if scroll:
            scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())

    def _apply_styling(self) -> None:
        self.setStyleSheet("""
            #chatContainer {
                background-color: rgba(24, 24, 28, 245);
                border-radius: 12px;
                border: 1px solid rgba(255, 255, 255, 0.06);
            }
            #chatHeader {
                background: rgba(30, 30, 35, 240);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom: 1px solid rgba(255, 255, 255, 0.06);
            }
            #chatTitle {
                color: #e0e0e0;
                font-size: 15px;
                font-weight: bold;
            }
            #chatHeaderBtn {
                background: transparent;
                border: none;
                border-radius: 6px;
                color: #888;
                font-size: 16px;
            }
            #chatHeaderBtn:hover {
                background: rgba(255, 255, 255, 0.08);
                color: #fff;
            }
            #chatStatusBar {
                background: rgba(30, 30, 35, 200);
            }
            #contextIndicator {
                color: #888;
                font-size: 11px;
            }
            #chatSep {
                border: none;
                background: rgba(255, 255, 255, 0.06);
                max-height: 1px;
            }
            #chatScroll {
                background: transparent;
                border: none;
            }
            #chatMessage {
                background: rgba(40, 40, 48, 180);
                border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 0.04);
            }
            #chatRole {
                margin-bottom: 4px;
            }
            #chatContent {
                color: #ddd;
                font-size: 14px;
                line-height: 1.4;
            }
            #chatAction {
                background: transparent;
                border: none;
                font-size: 12px;
            }
            #chatAction:hover {
                background: rgba(255, 255, 255, 0.08);
                border-radius: 4px;
            }
            #chatActionBtn {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                color: #aaa;
                font-size: 12px;
                padding: 4px 10px;
            }
            #chatActionBtn:hover {
                background: rgba(255, 255, 255, 0.1);
                color: #ddd;
            }
            #modelSelector {
                background: rgba(40, 40, 48, 200);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                color: #ccc;
                font-size: 12px;
                padding: 2px 8px;
            }
            #chatInputArea {
                background: rgba(30, 30, 35, 240);
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }
            #chatInputAction {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 6px;
                color: #999;
                font-size: 12px;
                padding: 4px 10px;
            }
            #chatInputAction:checked {
                background: rgba(124, 106, 239, 0.2);
                border-color: rgba(124, 106, 239, 0.4);
                color: #ccc;
            }
            #chatInputAction:hover {
                background: rgba(255, 255, 255, 0.08);
            }
            #chatInput {
                background: rgba(40, 40, 48, 200);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                color: #e0e0e0;
                font-size: 14px;
                padding: 8px 12px;
            }
            #chatInput:focus {
                border-color: rgba(124, 106, 239, 0.5);
            }
            #chatSendBtn {
                background: #7c6aef;
                border: none;
                border-radius: 10px;
                color: white;
                font-size: 16px;
            }
            #chatSendBtn:hover {
                background: #6b5ae0;
            }
            #chatStopBtn {
                background: #e74c3c;
                border: none;
                border-radius: 8px;
                color: white;
                font-size: 12px;
            }
        """)
