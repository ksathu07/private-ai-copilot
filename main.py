"""Private AI Copilot - Main entry point.

A local-first, real-time AI desktop assistant for Windows.
Uses the async_bridge module to properly integrate asyncio with Qt's event loop.
"""

import sys
import asyncio
import logging
import logging.handlers
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, Signal, Slot, QTimer

from async_bridge import AsyncBridge, AsyncTaskManager, asyncSlot, run_app
from config.settings import get_settings, save_settings
from database.database import Database
from event_bus import get_event_bus, Event, EventType
from ai.ollama_client import OllamaClient
from ai.prompt_manager import PromptManager
from ai.answer_engine import AnswerEngine
from context.context_manager import ContextManager
from context.transcript_buffer import TranscriptBuffer
from context.session_memory import SessionMemory
from detection.question_detector import QuestionDetector
from detection.event_classifier import EventClassifier
from security.privacy import PrivacyManager
from security.permissions import PermissionManager
from windows.window_manager import WindowManager
from windows.capture_exclusion import CaptureExclusion
from windows.hotkeys import HotkeyManager
from screen.capture import ScreenCapture
from screen.change_detector import ChangeDetector
from screen.screen_context import ScreenContextManager
from vision.ocr import OCREngine
from ui.main_window import MainWindow

logger = logging.getLogger("private_ai_copilot")


def setup_logging(level: str = "INFO", log_dir: str = "logs") -> None:
    """Configure structured logging."""
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-5s %(name)-20s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(getattr(logging, level.upper(), logging.INFO))
    console.setFormatter(formatter)

    file_handler = logging.handlers.RotatingFileHandler(
        log_path / "copilot.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console)
    root_logger.addHandler(file_handler)

    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("aiohttp").setLevel(logging.WARNING)


class CopilotApp(QObject):
    """Main application controller.

    All async operations are scheduled on the asyncio loop via the AsyncBridge.
    UI updates happen through Qt signals — never from inside coroutines directly.
    """

    # Signals for marshalling async results to the UI thread
    ai_chunk_ready = Signal(str)        # A streaming token arrived
    ai_response_done = Signal(str)      # Full response text
    ai_response_error = Signal(str)     # Error message
    ollama_status_changed = Signal(bool)  # connected?
    answer_overlay_result = Signal(str, str, float, str, str)  # question, answer, conf, source, model
    answer_overlay_stream_chunk = Signal(str)
    answer_overlay_stream_done = Signal(str, str)  # full_answer, model

    def __init__(self):
        super().__init__()

        # --- Settings ---
        self._settings_data = get_settings().to_dict()

        # --- Core systems ---
        self._db = Database("data/copilot.db")
        self._event_bus = get_event_bus()
        self._privacy = PrivacyManager()
        self._permissions = PermissionManager()
        self._window_manager = WindowManager()
        self._capture_exclusion = CaptureExclusion()

        # --- AI systems ---
        self._ollama = OllamaClient(
            base_url=self._settings_data.get("ai", {}).get(
                "ollama_base_url", "http://localhost:11434"
            )
        )
        self._prompt_manager = PromptManager()
        self._answer_engine = AnswerEngine(self._ollama, self._prompt_manager)

        # --- Context systems ---
        window_sec = self._settings_data.get("context", {}).get("window_seconds", 120)
        self._context_manager = ContextManager(window_seconds=window_sec)
        self._transcript_buffer = TranscriptBuffer(max_seconds=window_sec)
        self._session_memory = SessionMemory()

        # --- Detection ---
        self._question_detector = QuestionDetector()
        self._event_classifier = EventClassifier()

        # --- Screen capture ---
        self._screen_capture = ScreenCapture(
            max_width=self._settings_data.get("screen", {}).get("resize_max_width", 1280),
            max_height=self._settings_data.get("screen", {}).get("resize_max_height", 720),
        )
        self._change_detector = ChangeDetector(
            threshold=self._settings_data.get("screen", {}).get("change_threshold", 0.05)
        )
        self._screen_context = ScreenContextManager(window_seconds=window_sec)

        # --- OCR ---
        self._ocr = OCREngine(
            engine=self._settings_data.get("ocr", {}).get("engine", "paddleocr"),
            language=self._settings_data.get("ocr", {}).get("language", "en"),
        )

        # --- Hotkeys ---
        self._hotkey_manager = HotkeyManager()

        # --- UI ---
        self._main_window = MainWindow(self._settings_data)

        # --- Session ---
        self._current_session_id = self._db.get_current_session()
        self._session_memory.start_session(session_id=self._current_session_id)

        # --- State ---
        self._ollama_connected = False
        self._screen_capturing = False
        self._mic_capturing = False
        self._streaming = False

        # --- Async bridge reference (set before use) ---
        self._async_bridge: AsyncBridge | None = None
        self._task_manager: AsyncTaskManager | None = None

        # --- Wire up Qt signals ---
        self._connect_signals()
        self._setup_hotkeys()

        # Wire up async result signals to UI updates
        self.ai_chunk_ready.connect(self._on_ai_chunk)
        self.ai_response_done.connect(self._on_ai_response_done)
        self.ai_response_error.connect(self._on_ai_response_error)
        self.ollama_status_changed.connect(self._on_ollama_status)
        self.answer_overlay_result.connect(self._on_answer_overlay_result)
        self.answer_overlay_stream_chunk.connect(self._on_answer_overlay_chunk)
        self.answer_overlay_stream_done.connect(self._on_answer_overlay_done)
        self._main_window.follow_up_asked.connect(self._on_follow_up_sync)

    def _connect_signals(self) -> None:
        """Connect Qt signals between components (sync slots only)."""
        self._main_window.query_submitted.connect(self._on_user_query_sync)
        self._main_window.settings_saved.connect(self._on_settings_saved)
        self._main_window.screen_capture_requested.connect(self._on_screen_capture_sync)

    def _setup_hotkeys(self) -> None:
        """Register global hotkeys."""
        keyboard = self._settings_data.get("keyboard", {})
        toggle_key = keyboard.get("toggle_overlay", "Ctrl+Space")
        self._hotkey_manager.register(toggle_key, self._main_window._toggle_overlay)
        expand_key = keyboard.get("expand_overlay", "Ctrl+Shift+Space")
        self._hotkey_manager.register(expand_key, self._main_window._expand_chat)

    # =====================================================================
    # Async initialization — called once at startup
    # =====================================================================

    async def initialize(self, bridge: AsyncBridge) -> None:
        """Initialize all async subsystems. Runs once at startup."""
        self._async_bridge = bridge
        self._task_manager = AsyncTaskManager(bridge, parent=self)

        logger.info("=== Private AI Copilot Starting ===")

        # Start event bus
        logger.info("Starting event bus...")
        await self._event_bus.start()
        logger.info("Event bus started")

        # Check Ollama
        logger.info("Checking Ollama...")
        await self._check_ollama()
        logger.info("Ollama check done")

        # Start hotkey manager
        logger.info("Starting hotkey manager...")
        self._hotkey_manager.start()
        logger.info("Hotkey manager started")

        # Apply capture exclusion (will be done after window is shown)
        # if self._privacy.policy.capture_exclusion:
        #     self._apply_capture_exclusion()

        self._update_status()
        logger.info("=== Application Ready ===")

    async def _check_ollama(self) -> None:
        """Check Ollama connection and models."""
        logger.info("Checking Ollama connection...")
        connected = await self._ollama.check_connection()
        self._ollama_connected = connected

        if connected:
            logger.info("[OK] Ollama connected")
            models = await self._ollama.list_models()
            model_names = [m.get("name", "") for m in models]
            logger.info("Available models: %s", model_names)
            if model_names:
                self._main_window.chat_window.set_models(model_names)
        else:
            logger.warning("[FAIL] Ollama not available")

        self.ollama_status_changed.emit(connected)

    async def shutdown(self) -> None:
        """Clean shutdown of all async subsystems."""
        logger.info("Shutting down...")
        if self._task_manager:
            self._task_manager.cleanup()
        self._hotkey_manager.stop()
        await self._event_bus.stop()
        await self._ollama.close()
        logger.info("Shutdown complete")

    # =====================================================================
    # Slots — sync entry points called by Qt signals
    # =====================================================================

    def _on_user_query_sync(self, query: str) -> None:
        """Sync slot: schedule the async query handler on the event loop.

        This is the critical bridge — Qt calls this synchronously, and we
        immediately schedule the actual async work.
        """
        if self._async_bridge is None:
            logger.error("AsyncBridge not initialized")
            return
        self._async_bridge.run_coroutine(self._handle_user_query(query))

    def _on_screen_capture_sync(self) -> None:
        """Sync slot: schedule screen capture + context query."""
        if self._async_bridge is None:
            return
        self._async_bridge.run_coroutine(self._capture_and_contextualize())

    def _on_follow_up_sync(self, question: str) -> None:
        """Sync slot: schedule a follow-up query from the answer overlay."""
        if self._async_bridge is None:
            return
        self._async_bridge.run_coroutine(self._handle_user_query(question))

    def _on_settings_saved(self, new_settings: dict) -> None:
        """Handle settings update (sync — no async needed)."""
        self._settings_data = new_settings
        settings_obj = get_settings()
        settings_obj.update(new_settings)
        save_settings(settings_obj)

        ai = new_settings.get("ai", {})
        if ai.get("ollama_base_url"):
            self._ollama.base_url = ai["ollama_base_url"]

        self._update_status()
        logger.info("Settings saved and applied")

    # =====================================================================
    # Async handlers — run on the asyncio loop via the bridge
    # =====================================================================

    async def _handle_user_query(self, query: str) -> None:
        """Process a user query: build context → stream response → emit results.

        Streaming chunks are emitted as Qt signals so the UI updates in real time.
        """
        logger.info("User query: %s", query[:100])

        self._session_memory.record_message()
        self._db.add_message(self._current_session_id, "user", query)

        if not self._ollama_connected:
            self._main_window.add_ai_response(
                "⚠ Ollama is not connected. Please start Ollama and ensure "
                "your selected model is installed."
            )
            return

        # Gather context
        ctx = self._context_manager.get_relevant_context(query)
        screen_text = ctx.get("screen_text", "")
        transcript = ctx.get("transcripts", "")
        application = ctx.get("application", "unknown")

        model = self._settings_data.get("ai", {}).get("llm_model", "llama3.2")
        messages = self._prompt_manager.build_messages(
            user_message=query,
            screen_context=screen_text,
            transcript=transcript,
            application=application,
        )

        # Tell UI to enter streaming mode
        self._streaming = True
        self._main_window.set_streaming(True)

        full_response = ""
        try:
            async for chunk in self._ollama.chat_stream(
                messages=messages, model=model
            ):
                full_response += chunk
                # Emit signal — Qt marshals this to the UI thread
                self.ai_chunk_ready.emit(chunk)

            # Streaming complete
            self._db.add_message(
                self._current_session_id, "assistant", full_response
            )
            self.ai_response_done.emit(full_response)

        except Exception as e:
            logger.error("AI response error: %s", e, exc_info=True)
            self.ai_response_error.emit(str(e))

    async def _capture_and_contextualize(self) -> None:
        """Capture the screen and add context for follow-up questions.

        When a high-confidence question is detected, automatically generate
        an answer and show it in the answer overlay.
        """
        result = self._screen_capture.capture_screen()
        if not result:
            return

        change = self._change_detector.detect(result.image)
        if change.changed:
            # Run OCR
            ocr_result = self._ocr.process_image(result.image)
            application = self._window_manager.get_application_context()
            app_name = application.get("application", "unknown")

            self._context_manager.add_screen_context(
                ocr_text=ocr_result.text,
                application=app_name,
            )

            # Check for questions
            questions = self._question_detector.on_screen_text(
                ocr_result.text,
                application=app_name,
            )

            # Find the highest-confidence question
            high_conf_q = None
            for q in questions:
                self._context_manager.add_question(q.question, q.confidence)
                logger.info(
                    "Question detected (conf=%.2f): %s", q.confidence, q.question[:80]
                )
                if q.confidence >= self._settings_data.get("answer", {}).get(
                    "confidence_threshold", 0.7
                ):
                    if high_conf_q is None or q.confidence > high_conf_q.confidence:
                        high_conf_q = q

            # If we found a high-confidence question, auto-answer it
            if high_conf_q is not None:
                mode = self._settings_data.get("answer", {}).get("mode", "manual")
                if mode in ("suggest", "auto"):
                    await self._auto_answer_question(
                        high_conf_q.question,
                        high_conf_q.confidence,
                        ocr_result.text,
                        app_name,
                    )

    async def _auto_answer_question(
        self,
        question: str,
        confidence: float,
        screen_ocr: str,
        application: str,
    ) -> None:
        """Generate an answer for a detected question and show the overlay."""
        model = self._settings_data.get("ai", {}).get("llm_model", "llama3.2")

        # Show loading state
        self._main_window.show_answer_loading(
            question=question,
            confidence=confidence,
            source="screen",
        )

        # Stream the answer
        messages = self._prompt_manager.get_screen_query_prompt(
            question=question,
            application=application,
            ocr_text=screen_ocr,
        )
        # Wrap as chat messages
        chat_messages = [
            {"role": "system", "content": self._prompt_manager.get_system_prompt()},
            {"role": "user", "content": messages},
        ]

        if not self._ollama_connected:
            self._main_window.finish_answer_overlay(
                "⚠ Ollama is not connected.", model=""
            )
            return

        full_response = ""
        try:
            async for chunk in self._ollama.chat_stream(
                messages=chat_messages, model=model
            ):
                full_response += chunk
                # Stream chunks to the answer overlay
                self.answer_overlay_stream_chunk.emit(chunk)

            self.answer_overlay_stream_done.emit(full_response, model)

        except Exception as e:
            logger.error("Auto-answer error: %s", e, exc_info=True)
            self._main_window.finish_answer_overlay(
                f"⚠ Error generating answer: {e}", model=""
            )

    # =====================================================================
    # Async result signal handlers — run on Qt main thread
    # =====================================================================

    @Slot(str)
    def _on_ai_chunk(self, chunk: str) -> None:
        """Append a streaming chunk to the chat UI."""
        self._main_window.stream_ai_chunk(chunk)

    @Slot(str)
    def _on_ai_response_done(self, full_text: str) -> None:
        """Finalize streaming mode."""
        self._streaming = False
        self._main_window.set_streaming(False)

    @Slot(str)
    def _on_ai_response_error(self, error_msg: str) -> None:
        """Handle AI error in the UI."""
        self._streaming = False
        self._main_window.set_streaming(False)
        self._main_window.add_ai_response(f"⚠ Error: {error_msg}")

    @Slot(bool)
    def _on_ollama_status(self, connected: bool) -> None:
        """Update status when Ollama status changes."""
        self._update_status()

    @Slot(str, str, float, str, str)
    def _on_answer_overlay_result(
        self, question: str, answer: str, confidence: float, source: str, model: str
    ) -> None:
        """Show a complete answer in the overlay."""
        self._main_window.show_answer_overlay(
            question=question, answer=answer, confidence=confidence,
            source=source, model=model,
        )

    @Slot(str)
    def _on_answer_overlay_chunk(self, chunk: str) -> None:
        """Append a streaming chunk to the answer overlay."""
        self._main_window.update_answer_overlay(chunk)

    @Slot(str, str)
    def _on_answer_overlay_done(self, full_answer: str, model: str) -> None:
        """Mark the answer overlay as complete."""
        self._main_window.finish_answer_overlay(full_answer, model=model)

    # =====================================================================
    # Helpers
    # =====================================================================

    def _apply_capture_exclusion(self) -> None:
        if not self._capture_exclusion.is_supported:
            logger.warning("Capture exclusion not supported on this system")
            return
        try:
            overlay_hwnd = int(self._main_window.overlay.winId())
            if overlay_hwnd <= 0:
                logger.warning("Overlay window handle not ready, skipping capture exclusion")
                return
            self._capture_exclusion.enable(overlay_hwnd)
        except Exception as e:
            logger.error("Failed to apply capture exclusion: %s", e)

    def _update_status(self) -> None:
        self._main_window.update_status(
            screen=self._privacy.policy.screen_monitoring and self._screen_capturing,
            audio=self._privacy.policy.system_audio and self._mic_capturing,
            mic=self._privacy.policy.microphone,
            ai=self._ollama_connected,
            capture_protected=(
                self._capture_exclusion.is_supported
                and self._privacy.policy.capture_exclusion
            ),
        )


# =============================================================================
# Entry point
# =============================================================================

# Global reference so shutdown callback can access it
_copilot: CopilotApp | None = None


async def _setup(bridge: AsyncBridge, qapp: QApplication) -> None:
    """Async setup callback — called by run_app()."""
    global _copilot
    _copilot = CopilotApp()
    await _copilot.initialize(bridge)
    logger.info("Showing main window...")
    _copilot._main_window.show()
    
    # Center overlay on primary screen
    overlay = _copilot._main_window.overlay
    screen_geo = qapp.primaryScreen().geometry()
    center_x = (screen_geo.width() - overlay.width()) // 2
    center_y = (screen_geo.height() - overlay.height()) // 2
    overlay.move(center_x, center_y)
    overlay.raise_()
    overlay.activateWindow()
    logger.info("Overlay shown at %s, visible=%s", overlay.pos(), overlay.isVisible())

    # Apply capture exclusion now that window is created
    if _copilot._privacy.policy.capture_exclusion:
        _copilot._apply_capture_exclusion()


async def _shutdown() -> None:
    """Async shutdown callback."""
    if _copilot:
        await _copilot.shutdown()


def main() -> None:
    """Application entry point."""
    setup_logging()

    exit_code = run_app(
        setup_fn=_setup,
        shutdown_fn=_shutdown,
    )

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
