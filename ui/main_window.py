"""Main application window that orchestrates all UI components."""

import logging
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, Signal, Slot, QTimer

from .overlay import FloatingOverlay
from .chat_window import ChatWindow
from .settings_window import SettingsWindow
from .status_indicator import StatusIndicator
from .answer_overlay import AnswerOverlay

logger = logging.getLogger(__name__)


class MainWindow(QObject):
    """Main application controller managing all windows."""

    # Signals
    query_submitted = Signal(str)
    settings_saved = Signal(dict)
    mic_toggled = Signal(bool)
    screen_capture_requested = Signal()
    follow_up_asked = Signal(str)  # User clicked 'Ask' on answer overlay

    def __init__(self, settings: dict):
        super().__init__()
        self._settings = settings
        self._is_expanded = False

        # Create UI components
        self._overlay = FloatingOverlay()
        self._chat = ChatWindow()
        self._status = StatusIndicator()
        self._answer_overlay = AnswerOverlay()
        self._settings_win: SettingsWindow | None = None

        self._connect_signals()

    def _connect_signals(self) -> None:
        """Wire up all UI signals."""
        # Overlay signals
        self._overlay.submit_query.connect(self._on_query)
        self._overlay.expand_requested.connect(self._expand_chat)
        self._overlay.toggle_mic.connect(self._on_toggle_mic)
        self._overlay.open_settings.connect(self._open_settings)
        self._overlay.toggle_visibility.connect(self._toggle_overlay)

        # Chat signals
        self._chat.send_message.connect(self._on_query)
        self._chat.request_screen_capture.connect(self.screen_capture_requested)
        self._chat.toggle_mic.connect(self._on_toggle_mic)
        self._chat.clear_context.connect(self._on_clear_context)
        self._chat.new_session.connect(self._on_new_session)
        self._chat.close_requested.connect(self._collapse_chat)

        # Status indicator
        self._status.click_status.connect(self._open_settings)

        # Answer overlay signals
        self._answer_overlay.dismissed.connect(self._on_answer_dismissed)
        self._answer_overlay.copy_clicked.connect(self._on_answer_copied)
        self._answer_overlay.pin_clicked.connect(self._on_answer_pinned)
        self._answer_overlay.follow_up_clicked.connect(self._on_answer_follow_up)

    def show(self) -> None:
        """Show the floating overlay."""
        self._overlay.move(self._settings.get("ui", {}).get("overlay_x", 100),
                           self._settings.get("ui", {}).get("overlay_y", 100))
        self._overlay.show()
        self._status.show()

    def hide(self) -> None:
        """Hide all windows."""
        self._overlay.hide()
        self._chat.hide()

    def _toggle_overlay(self) -> None:
        """Toggle overlay visibility."""
        if self._overlay.isVisible():
            self._overlay.hide()
        else:
            self._overlay.show()
            self._overlay.set_focus_input()

    def _expand_chat(self) -> None:
        """Expand from overlay to full chat."""
        self._is_expanded = True
        # Position chat near overlay
        overlay_pos = self._overlay.pos()
        self._chat.move(overlay_pos.x() - 80, max(0, overlay_pos.y() - 400))
        self._overlay.hide()
        self._chat.show()
        self._chat.activateWindow()

    def _collapse_chat(self) -> None:
        """Collapse back to compact overlay."""
        self._is_expanded = False
        self._chat.hide()
        self._overlay.show()
        self._overlay.set_focus_input()

    def _on_query(self, query: str) -> None:
        """Handle a user query."""
        if not self._is_expanded:
            self._expand_chat()
        self._chat.add_message("user", query)
        self.query_submitted.emit(query)

    def _on_toggle_mic(self) -> None:
        """Toggle microphone state."""
        # This will be connected to the audio system in Milestone 4
        pass

    def _on_clear_context(self) -> None:
        """Clear the current context."""
        logger.info("Context cleared")

    def _on_new_session(self) -> None:
        """Start a new session."""
        self._chat._messages.clear()
        # Clear message layout
        layout = self._chat._messages_layout
        while layout.count() > 1:  # Keep the stretch
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        logger.info("New session started")

    def _open_settings(self) -> None:
        """Open the settings window."""
        if self._settings_win is None or not self._settings_win.isVisible():
            self._settings_win = SettingsWindow(self._settings)
            self._settings_win.settings_changed.connect(self._on_settings_changed)
            self._settings_win.close_requested.connect(self._close_settings)
            self._settings_win.show()
        else:
            self._settings_win.activateWindow()

    def _close_settings(self) -> None:
        if self._settings_win:
            self._settings_win.hide()

    def _on_settings_changed(self, new_settings: dict) -> None:
        """Handle settings update."""
        self._settings = new_settings
        self.settings_saved.emit(new_settings)
        logger.info("Settings updated")

    def add_ai_response(self, text: str) -> None:
        """Add an AI response to the chat."""
        if not self._is_expanded:
            self._expand_chat()
        self._chat.add_message("assistant", text)

    def stream_ai_chunk(self, chunk: str) -> None:
        """Append a streaming chunk to the last AI message."""
        self._chat.append_to_last(chunk)

    def set_streaming(self, active: bool) -> None:
        """Toggle streaming UI state."""
        self._chat.set_streaming(active)

    def update_status(self, **kwargs) -> None:
        """Update the status indicator."""
        self._status.update_status(**kwargs)

    # =====================================================================
    # Answer overlay methods
    # =====================================================================

    def show_answer_overlay(
        self,
        question: str,
        answer: str,
        confidence: float = 0.0,
        source: str = "",
        model: str = "",
    ) -> None:
        """Show the suggested answer overlay panel."""
        self._answer_overlay.show_answer(
            question=question,
            answer=answer,
            confidence=confidence,
            source=source,
            model=model,
        )

    def show_answer_loading(
        self,
        question: str,
        confidence: float = 0.0,
        source: str = "",
    ) -> None:
        """Show the answer overlay in loading state."""
        self._answer_overlay.set_answer_loading(
            question=question,
            confidence=confidence,
            source=source,
        )

    def update_answer_overlay(self, chunk: str) -> None:
        """Append a streaming chunk to the answer overlay."""
        self._answer_overlay.append_answer_chunk(chunk)

    def finish_answer_overlay(self, answer: str, model: str = "") -> None:
        """Mark the answer overlay as complete."""
        self._answer_overlay.finish_answer(answer, model=model)

    def dismiss_answer_overlay(self) -> None:
        """Dismiss the answer overlay."""
        self._answer_overlay.dismiss()

    def _on_answer_dismissed(self) -> None:
        """Handle answer overlay dismissal."""
        logger.debug("Answer overlay dismissed")

    def _on_answer_copied(self, text: str) -> None:
        """Handle answer copy."""
        logger.debug("Answer copied (%d chars)", len(text))

    def _on_answer_pinned(self, pinned: bool) -> None:
        """Handle answer pin toggle."""
        logger.debug("Answer pinned=%s", pinned)

    def _on_answer_follow_up(self, question: str) -> None:
        """Handle follow-up from answer overlay — open chat with question."""
        if not self._is_expanded:
            self._expand_chat()
        self._chat.add_message("user", question)
        self.follow_up_asked.emit(question)

    # =====================================================================
    # Properties
    # =====================================================================

    @property
    def overlay(self) -> FloatingOverlay:
        return self._overlay

    @property
    def chat_window(self) -> ChatWindow:
        return self._chat

    @property
    def status_indicator(self) -> StatusIndicator:
        return self._status

    @property
    def answer_overlay(self) -> AnswerOverlay:
        return self._answer_overlay
