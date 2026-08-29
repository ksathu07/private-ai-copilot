"""Suggested answer overlay panel.

A compact, non-intrusive floating panel that appears when a question is
detected on screen or in audio. Supports expand, copy, dismiss, pin,
and follow-up ask.

Layout (compact):
┌──────────────────────────────────┐
│ ✦ 💡 Suggested Answer      ─ ✕  │
├──────────────────────────────────┤
│ A thread is a lightweight        │
│ execution unit within a process. │
│                                  │
│ [Expand] [Copy] [📌] [Ask ➤]    │
└──────────────────────────────────┘

Layout (expanded):
┌──────────────────────────────────┐
│ ✦ 💡 Suggested Answer      ─ ✕  │
├──────────────────────────────────┤
│ A thread is a lightweight        │
│ execution unit within a process. │
│                                  │
│ Processes → independent memory   │
│ Threads   → shared process memory│
│                                  │
│ Confidence: 92%  Source: Screen   │
│ Model: llama3.2                  │
├──────────────────────────────────┤
│ [Collapse] [Copy] [📌] [Ask ➤]  │
└──────────────────────────────────┘
"""

import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QFrame, QSizePolicy, QGraphicsDropShadowEffect,
    QApplication,
)
from PySide6.QtCore import (
    Qt, Signal, QTimer, QPropertyAnimation, QEasingCurve,
    QPoint, QSize, QParallelAnimationGroup,
)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QFont

logger = logging.getLogger(__name__)

# Animation constants
FADE_DURATION_MS = 200
EXPAND_DURATION_MS = 180
COMPACT_MAX_HEIGHT = 180
EXPANDED_MAX_HEIGHT = 420
COMPACT_WIDTH = 380
EXPANDED_WIDTH = 420


class AnswerOverlay(QWidget):
    """Floating overlay showing a suggested answer to a detected question.

    Signals:
        dismissed: User clicked dismiss (panel should be removed).
        expand_requested: User clicked expand (show full answer).
        collapse_requested: User clicked collapse (return to compact).
        copy_clicked: User clicked copy (answer text emitted).
        pin_clicked: User clicked pin (answer should stay visible).
        follow_up_clicked: User clicked "Ask" (question text emitted for further chat).
    """

    dismissed = Signal()
    expand_requested = Signal()
    collapse_requested = Signal()
    copy_clicked = Signal(str)        # emits the answer text
    pin_clicked = Signal(bool)        # emits True if pinned
    follow_up_clicked = Signal(str)   # emits the original question

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_expanded = False
        self._is_pinned = False
        self._answer_text = ""
        self._question_text = ""
        self._confidence: float = 0.0
        self._source: str = ""
        self._model: str = ""
        self._drag_pos: QPoint | None = None
        self._auto_dismiss_timer: QTimer | None = None

        self._setup_ui()
        self._apply_styling()
        self._setup_auto_dismiss()

    # =================================================================
    # UI Setup
    # =================================================================

    def _setup_ui(self) -> None:
        """Build the overlay UI."""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(COMPACT_WIDTH)
        self.setMaximumHeight(COMPACT_MAX_HEIGHT)

        # Outer container (for rounded corners + shadow)
        self._outer = QWidget(self)
        self._outer.setObjectName("answerOverlayOuter")

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(self._outer)

        # Drop shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(124, 106, 239, 60))
        self._outer.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self._outer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --- Header ---
        header = QWidget()
        header.setObjectName("answerHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 8, 10, 8)

        icon_label = QLabel("✦ 💡")
        icon_label.setObjectName("answerIcon")
        header_layout.addWidget(icon_label)

        title = QLabel("Suggested Answer")
        title.setObjectName("answerTitle")
        header_layout.addWidget(title)

        header_layout.addStretch()

        # Confidence badge
        self._confidence_badge = QLabel("")
        self._confidence_badge.setObjectName("answerConfBadge")
        self._confidence_badge.setFixedHeight(20)
        header_layout.addWidget(self._confidence_badge)

        # Close button
        close_btn = QPushButton("✕")
        close_btn.setObjectName("answerCloseBtn")
        close_btn.setFixedSize(22, 22)
        close_btn.clicked.connect(self._on_dismiss)
        header_layout.addWidget(close_btn)

        layout.addWidget(header)

        # --- Separator ---
        sep = QFrame()
        sep.setObjectName("answerSep")
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        # --- Content area ---
        self._content_widget = QWidget()
        self._content_widget.setObjectName("answerContent")
        content_layout = QVBoxLayout(self._content_widget)
        content_layout.setContentsMargins(14, 10, 14, 8)
        content_layout.setSpacing(6)

        # Question label (small, above answer)
        self._question_label = QLabel("")
        self._question_label.setObjectName("answerQuestion")
        self._question_label.setWordWrap(True)
        self._question_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        content_layout.addWidget(self._question_label)

        # Answer text
        self._answer_label = QLabel("")
        self._answer_label.setObjectName("answerText")
        self._answer_label.setWordWrap(True)
        self._answer_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._answer_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        content_layout.addWidget(self._answer_label)

        # Metadata row (visible in expanded mode)
        self._meta_widget = QWidget()
        self._meta_widget.setObjectName("answerMeta")
        meta_layout = QHBoxLayout(self._meta_widget)
        meta_layout.setContentsMargins(0, 4, 0, 0)
        meta_layout.setSpacing(12)

        self._source_label = QLabel("")
        self._source_label.setObjectName("answerMetaLabel")
        meta_layout.addWidget(self._source_label)

        self._model_label = QLabel("")
        self._model_label.setObjectName("answerMetaLabel")
        meta_layout.addWidget(self._model_label)

        meta_layout.addStretch()
        self._meta_widget.setVisible(False)
        content_layout.addWidget(self._meta_widget)

        layout.addWidget(self._content_widget, 1)

        # --- Separator ---
        sep2 = QFrame()
        sep2.setObjectName("answerSep")
        sep2.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep2)

        # --- Action bar ---
        actions = QWidget()
        actions.setObjectName("answerActions")
        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(14, 8, 14, 10)
        actions_layout.setSpacing(6)

        # Expand/Collapse button
        self._expand_btn = QPushButton("⤢ Expand")
        self._expand_btn.setObjectName("answerActionBtn")
        self._expand_btn.clicked.connect(self._on_expand_toggle)
        actions_layout.addWidget(self._expand_btn)

        # Copy button
        self._copy_btn = QPushButton("📋 Copy")
        self._copy_btn.setObjectName("answerActionBtn")
        self._copy_btn.clicked.connect(self._on_copy)
        actions_layout.addWidget(self._copy_btn)

        # Pin button
        self._pin_btn = QPushButton("📌 Pin")
        self._pin_btn.setObjectName("answerActionBtn")
        self._pin_btn.setCheckable(True)
        self._pin_btn.clicked.connect(self._on_pin)
        actions_layout.addWidget(self._pin_btn)

        actions_layout.addStretch()

        # Ask follow-up button
        self._followup_btn = QPushButton("Ask ➤")
        self._followup_btn.setObjectName("answerFollowUpBtn")
        self._followup_btn.clicked.connect(self._on_follow_up)
        actions_layout.addWidget(self._followup_btn)

        layout.addWidget(actions)

    def _apply_styling(self) -> None:
        """Apply dark theme styling matching the app."""
        self.setStyleSheet("""
            #answerOverlayOuter {
                background-color: rgba(26, 26, 32, 242);
                border-radius: 12px;
                border: 1px solid rgba(124, 106, 239, 0.25);
            }
            #answerHeader {
                background: transparent;
            }
            #answerIcon {
                font-size: 14px;
            }
            #answerTitle {
                color: #c8b8f0;
                font-size: 13px;
                font-weight: bold;
            }
            #answerConfBadge {
                color: #7c6aef;
                font-size: 10px;
                background: rgba(124, 106, 239, 0.15);
                border-radius: 10px;
                padding: 2px 8px;
            }
            #answerCloseBtn {
                background: transparent;
                border: none;
                border-radius: 4px;
                color: #777;
                font-size: 13px;
            }
            #answerCloseBtn:hover {
                background: rgba(231, 76, 60, 0.2);
                color: #e74c3c;
            }
            #answerSep {
                border: none;
                background: rgba(255, 255, 255, 0.05);
                max-height: 1px;
            }
            #answerContent {
                background: transparent;
            }
            #answerQuestion {
                color: #999;
                font-size: 11px;
                font-style: italic;
                padding: 2px 0;
            }
            #answerText {
                color: #ddd;
                font-size: 13px;
                line-height: 1.45;
            }
            #answerMeta {
                background: transparent;
            }
            #answerMetaLabel {
                color: #666;
                font-size: 10px;
            }
            #answerActions {
                background: transparent;
            }
            #answerActionBtn {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.07);
                border-radius: 6px;
                color: #aaa;
                font-size: 11px;
                padding: 4px 10px;
            }
            #answerActionBtn:hover {
                background: rgba(255, 255, 255, 0.09);
                color: #ddd;
            }
            #answerActionBtn:checked {
                background: rgba(124, 106, 239, 0.2);
                border-color: rgba(124, 106, 239, 0.4);
                color: #c8b8f0;
            }
            #answerFollowUpBtn {
                background: rgba(124, 106, 239, 0.15);
                border: 1px solid rgba(124, 106, 239, 0.3);
                border-radius: 6px;
                color: #c8b8f0;
                font-size: 11px;
                font-weight: bold;
                padding: 4px 12px;
            }
            #answerFollowUpBtn:hover {
                background: rgba(124, 106, 239, 0.3);
            }
        """)

    def paintEvent(self, event) -> None:
        """Custom paint for rounded corners."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        painter.drawPath(path)

    # =================================================================
    # Public API
    # =================================================================

    def show_answer(
        self,
        question: str,
        answer: str,
        confidence: float = 0.0,
        source: str = "",
        model: str = "",
    ) -> None:
        """Display a suggested answer in the overlay.

        Args:
            question: The detected question text.
            answer: The AI-generated answer.
            confidence: Detection confidence (0.0–1.0).
            source: Where the question was detected ("screen", "audio").
            model: Which model generated the answer.
        """
        self._question_text = question
        self._answer_text = answer
        self._confidence = confidence
        self._source = source
        self._model = model

        # Set content
        self._question_label.setText(f'Q: "{question}"')

        # Truncate for compact mode, show full in expanded
        if self._is_expanded:
            self._answer_label.setText(answer)
        else:
            truncated = answer if len(answer) <= 200 else answer[:197] + "…"
            self._answer_label.setText(truncated)

        # Confidence badge
        if confidence > 0:
            pct = int(confidence * 100)
            self._confidence_badge.setText(f"{pct}%")
            if confidence >= 0.8:
                self._confidence_badge.setStyleSheet(
                    "color: #2ecc71; font-size: 10px; background: rgba(46,204,113,0.15); "
                    "border-radius: 10px; padding: 2px 8px;"
                )
            elif confidence >= 0.5:
                self._confidence_badge.setStyleSheet(
                    "color: #f39c12; font-size: 10px; background: rgba(243,156,18,0.15); "
                    "border-radius: 10px; padding: 2px 8px;"
                )
            else:
                self._confidence_badge.setStyleSheet(
                    "color: #e74c3c; font-size: 10px; background: rgba(231,76,60,0.15); "
                    "border-radius: 10px; padding: 2px 8px;"
                )
        else:
            self._confidence_badge.setText("")

        # Metadata
        self._source_label.setText(f"Source: {source}" if source else "")
        self._model_label.setText(f"Model: {model}" if model else "")

        # Position near the overlay if visible, otherwise center of primary screen
        self._position_near_overlay()

        # Show with animation
        self.show()
        self.raise_()
        self.activateWindow()

        # Reset auto-dismiss timer (unless pinned)
        if not self._is_pinned:
            self._reset_auto_dismiss()

    def set_answer_loading(self, question: str, confidence: float = 0.0, source: str = "") -> None:
        """Show a loading state while the answer is being generated."""
        self._question_text = question
        self._confidence = confidence
        self._source = source

        self._question_label.setText(f'Q: "{question}"')
        self._answer_label.setText("⏳ Generating answer…")
        self._confidence_badge.setText(f"{int(confidence * 100)}%" if confidence > 0 else "")
        self._source_label.setText(f"Source: {source}" if source else "")
        self._model_label.setText("")

        self._position_near_overlay()
        self.show()
        self.raise_()

    def update_answer(self, answer: str) -> None:
        """Update the answer text (e.g. during streaming)."""
        self._answer_text = answer
        if self._is_expanded:
            self._answer_label.setText(answer)
        else:
            truncated = answer if len(answer) <= 200 else answer[:197] + "…"
            self._answer_label.setText(truncated)

    def append_answer_chunk(self, chunk: str) -> None:
        """Append a streaming chunk to the answer."""
        self._answer_text += chunk
        self.update_answer(self._answer_text)

    def finish_answer(self, answer: str, model: str = "") -> None:
        """Mark the answer as complete."""
        self._answer_text = answer
        self._model = model
        self.update_answer(answer)
        self._model_label.setText(f"Model: {model}" if model else "")

        # Reset auto-dismiss
        if not self._is_pinned:
            self._reset_auto_dismiss()

    def dismiss(self) -> None:
        """Dismiss the overlay."""
        self._on_dismiss()

    # =================================================================
    # Positioning
    # =================================================================

    def _position_near_overlay(self) -> None:
        """Position the panel near the main overlay, or center of screen."""
        try:
            app = QApplication.instance()
            if app is None:
                return

            # Try to find the main overlay
            for widget in app.topLevelWidgets():
                if widget.__class__.__name__ == "FloatingOverlay" and widget.isVisible():
                    overlay_pos = widget.pos()
                    overlay_size = widget.size()

                    # Place below the overlay, offset to the right
                    x = overlay_pos.x() + overlay_size.width() + 12
                    y = overlay_pos.y()

                    # Ensure it fits on screen
                    screen = app.primaryScreen()
                    if screen:
                        geo = screen.availableGeometry()
                        if x + self.width() > geo.right():
                            x = overlay_pos.x() - self.width() - 12
                        if y + self.height() > geo.bottom():
                            y = geo.bottom() - self.height() - 10
                        if y < geo.top():
                            y = geo.top() + 10

                    self.move(max(0, x), max(0, y))
                    return

            # Fallback: center of primary screen
            screen = QApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                x = geo.center().x() - self.width() // 2
                y = geo.center().y() - self.height() // 2
                self.move(x, y)
        except Exception as e:
            logger.debug("Positioning fallback: %s", e)

    # =================================================================
    # Auto-dismiss
    # =================================================================

    def _setup_auto_dismiss(self) -> None:
        """Set up the auto-dismiss timer (15 seconds)."""
        self._auto_dismiss_timer = QTimer(self)
        self._auto_dismiss_timer.setSingleShot(True)
        self._auto_dismiss_timer.timeout.connect(self._on_auto_dismiss)
        self._auto_dismiss_interval_ms = 15_000

    def _reset_auto_dismiss(self) -> None:
        """Restart the auto-dismiss timer."""
        if self._auto_dismiss_timer and not self._is_pinned:
            self._auto_dismiss_timer.start(self._auto_dismiss_interval_ms)

    def _on_auto_dismiss(self) -> None:
        """Auto-dismiss when timer fires."""
        if not self._is_pinned and not self._is_expanded:
            logger.debug("Auto-dismissing answer overlay")
            self.dismiss()

    # =================================================================
    # User interactions
    # =================================================================

    def _on_dismiss(self) -> None:
        """Handle dismiss button."""
        if self._auto_dismiss_timer:
            self._auto_dismiss_timer.stop()
        self.hide()
        self.dismissed.emit()

    def _on_expand_toggle(self) -> None:
        """Toggle between compact and expanded view."""
        if self._is_expanded:
            self._collapse()
        else:
            self._expand()

    def _expand(self) -> None:
        """Expand to show full answer."""
        self._is_expanded = True
        self._answer_label.setText(self._answer_text)
        self._meta_widget.setVisible(True)
        self._expand_btn.setText("⤡ Collapse")
        self.setMaximumHeight(EXPANDED_MAX_HEIGHT)
        self.expand_requested.emit()

        if self._auto_dismiss_timer:
            self._auto_dismiss_timer.stop()

    def _collapse(self) -> None:
        """Collapse to compact view."""
        self._is_expanded = False
        truncated = self._answer_text if len(self._answer_text) <= 200 else self._answer_text[:197] + "…"
        self._answer_label.setText(truncated)
        self._meta_widget.setVisible(False)
        self._expand_btn.setText("⤢ Expand")
        self.setMaximumHeight(COMPACT_MAX_HEIGHT)
        self.collapse_requested.emit()

        if not self._is_pinned:
            self._reset_auto_dismiss()

    def _on_copy(self) -> None:
        """Copy the answer text to clipboard."""
        clipboard = QApplication.clipboard()
        if clipboard and self._answer_text:
            clipboard.setText(self._answer_text)
            # Brief visual feedback
            self._copy_btn.setText("✓ Copied!")
            QTimer.singleShot(1200, lambda: self._copy_btn.setText("📋 Copy"))
            self.copy_clicked.emit(self._answer_text)

    def _on_pin(self, checked: bool) -> None:
        """Toggle pin state."""
        self._is_pinned = checked
        if checked:
            if self._auto_dismiss_timer:
                self._auto_dismiss_timer.stop()
            self._pin_btn.setText("📌 Pinned")
        else:
            self._pin_btn.setText("📌 Pin")
            self._reset_auto_dismiss()
        self.pin_clicked.emit(checked)

    def _on_follow_up(self) -> None:
        """Emit follow-up signal with the question."""
        self.follow_up_clicked.emit(self._question_text)

    # =================================================================
    # Drag support
    # =================================================================

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    # =================================================================
    # Properties
    # =================================================================

    @property
    def is_pinned(self) -> bool:
        return self._is_pinned

    @property
    def answer_text(self) -> str:
        return self._answer_text

    @property
    def question_text(self) -> str:
        return self._question_text
