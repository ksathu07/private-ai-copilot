"""Settings window with tabbed interface."""

import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTabWidget,
    QCheckBox, QComboBox, QLineEdit, QSpinBox, QSlider, QGroupBox,
    QFormLayout, QScrollArea, QFrame, QSizePolicy, QMessageBox
)
from PySide6.QtCore import Qt, Signal

logger = logging.getLogger(__name__)


class SettingsWindow(QWidget):
    """Application settings window."""

    settings_changed = Signal(dict)
    close_requested = Signal()

    def __init__(self, settings: dict, parent=None):
        super().__init__(parent)
        self._settings = settings.copy()
        self._setup_ui()
        self._apply_styling()
        self._load_values()

    def _setup_ui(self) -> None:
        self.setWindowTitle("Settings - Private AI Copilot")
        self.setMinimumSize(600, 550)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Tabs
        self._tabs = QTabWidget()
        self._tabs.setObjectName("settingsTabs")
        layout.addWidget(self._tabs)

        # Create tabs
        self._tabs.addTab(self._create_general_tab(), "General")
        self._tabs.addTab(self._create_ai_tab(), "AI Models")
        self._tabs.addTab(self._create_screen_tab(), "Screen")
        self._tabs.addTab(self._create_audio_tab(), "Audio")
        self._tabs.addTab(self._create_auto_answer_tab(), "Auto Answer")
        self._tabs.addTab(self._create_privacy_tab(), "Privacy")
        self._tabs.addTab(self._create_keyboard_tab(), "Keyboard")
        self._tabs.addTab(self._create_performance_tab(), "Performance")
        self._tabs.addTab(self._create_about_tab(), "About")

        # Button row
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("settingsCancelBtn")
        cancel_btn.clicked.connect(self.close_requested)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Save")
        save_btn.setObjectName("settingsSaveBtn")
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(save_btn)

        layout.addLayout(btn_row)

    def _create_general_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Appearance
        appearance = QGroupBox("Appearance")
        form = QFormLayout()

        self._theme_combo = QComboBox()
        self._theme_combo.addItems(["dark", "light", "system"])
        form.addRow("Theme:", self._theme_combo)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(50, 100)
        self._opacity_slider.setValue(95)
        self._opacity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        form.addRow("Opacity:", self._opacity_slider)

        self._font_spin = QSpinBox()
        self._font_spin.setRange(10, 24)
        self._font_spin.setValue(14)
        form.addRow("Font size:", self._font_spin)

        appearance.setLayout(form)
        layout.addWidget(appearance)

        # Application
        app_group = QGroupBox("Application")
        app_form = QFormLayout()

        self._start_minimized = QCheckBox("Start minimized")
        app_form.addRow(self._start_minimized)

        self._auto_start = QCheckBox("Start with Windows")
        app_form.addRow(self._auto_start)

        self._close_to_tray = QCheckBox("Close to system tray")
        self._close_to_tray.setChecked(True)
        app_form.addRow(self._close_to_tray)

        app_group.setLayout(app_form)
        layout.addWidget(app_group)

        layout.addStretch()
        return tab

    def _create_ai_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        models_group = QGroupBox("Ollama Models")
        form = QFormLayout()

        self._ollama_url = QLineEdit("http://localhost:11434")
        form.addRow("Ollama URL:", self._ollama_url)

        self._llm_model = QLineEdit("llama3.2")
        form.addRow("LLM Model:", self._llm_model)

        self._vision_model = QLineEdit("llava")
        form.addRow("Vision Model:", self._vision_model)

        self._embedding_model = QLineEdit("nomic-embed-text")
        form.addRow("Embedding Model:", self._embedding_model)

        models_group.setLayout(form)
        layout.addWidget(models_group)

        params_group = QGroupBox("Parameters")
        params_form = QFormLayout()

        self._max_tokens = QSpinBox()
        self._max_tokens.setRange(256, 8192)
        self._max_tokens.setValue(2048)
        params_form.addRow("Max tokens:", self._max_tokens)

        self._temperature = QSlider(Qt.Orientation.Horizontal)
        self._temperature.setRange(0, 100)
        self._temperature.setValue(70)
        params_form.addRow("Temperature:", self._temperature)

        self._timeout = QSpinBox()
        self._timeout.setRange(10, 300)
        self._timeout.setValue(60)
        params_form.addRow("Timeout (s):", self._timeout)

        params_group.setLayout(params_form)
        layout.addWidget(params_group)

        # Connection test
        test_row = QHBoxLayout()
        test_row.addStretch()
        test_btn = QPushButton("Test Connection")
        test_btn.clicked.connect(self._test_connection)
        test_row.addWidget(test_btn)
        layout.addLayout(test_row)

        layout.addStretch()
        return tab

    def _create_screen_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Screen Capture")
        form = QFormLayout()

        self._screen_enabled = QCheckBox("Enable screen capture")
        self._screen_enabled.setChecked(True)
        form.addRow(self._screen_enabled)

        self._capture_interval = QSlider(Qt.Orientation.Horizontal)
        self._capture_interval.setRange(100, 5000)
        self._capture_interval.setValue(1000)
        self._capture_interval.setTickPosition(QSlider.TickPosition.TicksBelow)
        form.addRow("Capture interval (ms):", self._capture_interval)

        self._target_monitor = QComboBox()
        self._target_monitor.addItems(["Primary", "All monitors", "Specific"])
        form.addRow("Target:", self._target_monitor)

        self._change_threshold = QSlider(Qt.Orientation.Horizontal)
        self._change_threshold.setRange(1, 50)
        self._change_threshold.setValue(5)
        form.addRow("Change threshold:", self._change_threshold)

        group.setLayout(form)
        layout.addWidget(group)

        ocr_group = QGroupBox("OCR")
        ocr_form = QFormLayout()

        self._ocr_engine = QComboBox()
        self._ocr_engine.addItems(["PaddleOCR", "Windows OCR", "Tesseract"])
        ocr_form.addRow("Engine:", self._ocr_engine)

        self._ocr_lang = QLineEdit("en")
        ocr_form.addRow("Language:", self._ocr_lang)

        ocr_group.setLayout(ocr_form)
        layout.addWidget(ocr_group)

        layout.addStretch()
        return tab

    def _create_audio_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        system_group = QGroupBox("System Audio")
        sys_form = QFormLayout()

        self._system_audio_enabled = QCheckBox("Capture system audio")
        self._system_audio_enabled.setChecked(False)
        sys_form.addRow(self._system_audio_enabled)

        system_group.setLayout(sys_form)
        layout.addWidget(system_group)

        mic_group = QGroupBox("Microphone")
        mic_form = QFormLayout()

        self._mic_enabled = QCheckBox("Enable microphone")
        self._mic_enabled.setChecked(False)
        mic_form.addRow(self._mic_enabled)

        mic_group.setLayout(mic_form)
        layout.addWidget(mic_group)

        whisper_group = QGroupBox("Whisper (Speech-to-Text)")
        whisper_form = QFormLayout()

        self._whisper_model_size = QComboBox()
        self._whisper_model_size.addItems(["tiny", "base", "small", "medium", "large"])
        self._whisper_model_size.setCurrentText("base")
        whisper_form.addRow("Model size:", self._whisper_model_size)

        self._whisper_device = QComboBox()
        self._whisper_device.addItems(["auto", "cpu", "cuda"])
        whisper_form.addRow("Device:", self._whisper_device)

        self._whisper_compute = QComboBox()
        self._whisper_compute.addItems(["auto", "int8", "float16", "float32"])
        whisper_form.addRow("Compute type:", self._whisper_compute)

        whisper_group.setLayout(whisper_form)
        layout.addWidget(whisper_group)

        layout.addStretch()
        return tab

    def _create_auto_answer_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Automatic Answer Mode")
        form = QFormLayout()

        self._answer_mode = QComboBox()
        self._answer_mode.addItems(["manual", "suggest", "auto"])
        form.addRow("Mode:", self._answer_mode)

        self._confidence_threshold = QSlider(Qt.Orientation.Horizontal)
        self._confidence_threshold.setRange(50, 100)
        self._confidence_threshold.setValue(70)
        form.addRow("Confidence threshold:", self._confidence_threshold)

        self._max_answer_length = QSpinBox()
        self._max_answer_length.setRange(128, 4096)
        self._max_answer_length.setValue(1024)
        form.addRow("Max answer length:", self._max_answer_length)

        group.setLayout(form)
        layout.addWidget(group)

        # Warning for auto mode
        warning = QLabel(
            "⚠ Auto mode will automatically generate and display answers "
            "when questions are detected. This is disabled by default."
        )
        warning.setWordWrap(True)
        warning.setStyleSheet("color: #e8a838; padding: 12px;")
        layout.addWidget(warning)

        layout.addStretch()
        return tab

    def _create_privacy_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Privacy Controls")
        form = QFormLayout()

        self._save_transcripts = QCheckBox("Save transcripts to database")
        form.addRow(self._save_transcripts)

        self._save_screenshots = QCheckBox("Save screenshots to database")
        form.addRow(self._save_screenshots)

        self._cloud_ai = QCheckBox("Allow cloud AI (requires explicit opt-in)")
        form.addRow(self._cloud_ai)

        self._capture_exclusion = QCheckBox("Enable capture exclusion")
        self._capture_exclusion.setChecked(True)
        form.addRow(self._capture_exclusion)

        group.setLayout(form)
        layout.addWidget(group)

        data_group = QGroupBox("Data Management")
        data_layout = QVBoxLayout()

        clear_btn = QPushButton("Clear Current Session")
        clear_btn.clicked.connect(self._clear_session)
        data_layout.addWidget(clear_btn)

        clear_all_btn = QPushButton("Clear All History")
        clear_all_btn.clicked.connect(self._clear_all)
        data_layout.addWidget(clear_all_btn)

        del_db_btn = QPushButton("Delete Database")
        del_db_btn.setObjectName("dangerBtn")
        del_db_btn.clicked.connect(self._delete_database)
        data_layout.addWidget(del_db_btn)

        group.setLayout(data_layout)
        layout.addWidget(group)

        layout.addStretch()
        return tab

    def _create_keyboard_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Keyboard Shortcuts")
        form = QFormLayout()

        self._hotkey_toggle = QLineEdit("Ctrl+Space")
        form.addRow("Toggle overlay:", self._hotkey_toggle)

        self._hotkey_expand = QLineEdit("Ctrl+Shift+Space")
        form.addRow("Expand overlay:", self._hotkey_expand)

        self._hotkey_ask = QLineEdit("Ctrl+Enter")
        form.addRow("Ask question:", self._hotkey_ask)

        self._hotkey_hide = QLineEdit("Escape")
        form.addRow("Hide overlay:", self._hotkey_hide)

        self._hotkey_auto = QLineEdit("Ctrl+Shift+A")
        form.addRow("Toggle auto-answer:", self._hotkey_auto)

        self._hotkey_screen = QLineEdit("Ctrl+Shift+S")
        form.addRow("Capture & ask:", self._hotkey_screen)

        self._hotkey_mic = QLineEdit("Ctrl+Shift+M")
        form.addRow("Toggle mic:", self._hotkey_mic)

        self._hotkey_audio = QLineEdit("Ctrl+Shift+L")
        form.addRow("Toggle system audio:", self._hotkey_audio)

        group.setLayout(form)
        layout.addWidget(group)

        layout.addStretch()
        return tab

    def _create_performance_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group = QGroupBox("Performance")
        form = QFormLayout()

        self._gpu_enabled = QCheckBox("Enable GPU acceleration")
        self._gpu_enabled.setChecked(True)
        form.addRow(self._gpu_enabled)

        self._max_memory = QSpinBox()
        self._max_memory.setRange(512, 16384)
        self._max_memory.setValue(2048)
        self._max_memory.setSuffix(" MB")
        form.addRow("Max memory:", self._max_memory)

        self._bg_threads = QSpinBox()
        self._bg_threads.setRange(1, 16)
        self._bg_threads.setValue(4)
        form.addRow("Background threads:", self._bg_threads)

        self._context_window = QSpinBox()
        self._context_window.setRange(30, 600)
        self._context_window.setValue(120)
        self._context_window.setSuffix(" seconds")
        form.addRow("Context window:", self._context_window)

        group.setLayout(form)
        layout.addWidget(group)

        layout.addStretch()
        return tab

    def _create_about_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("✦ Private AI Copilot")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #7c6aef;")
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)

        version = QLabel("Version 1.0.0")
        version.setStyleSheet("color: #888; font-size: 14px;")
        layout.addWidget(version, alignment=Qt.AlignmentFlag.AlignCenter)

        desc = QLabel(
            "A local-first, real-time AI desktop assistant.\n"
            "All processing stays on your device."
        )
        desc.setStyleSheet("color: #aaa; font-size: 13px; padding: 20px;")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc)

        layout.addStretch()
        return tab

    def _load_values(self) -> None:
        """Load current settings into UI widgets."""
        ai = self._settings.get("ai", {})
        screen = self._settings.get("screen", {})
        audio = self._settings.get("audio", {})
        answer = self._settings.get("answer", {})
        privacy = self._settings.get("privacy", {})
        ui = self._settings.get("ui", {})
        keyboard = self._settings.get("keyboard", {})
        perf = self._settings.get("performance", {})
        ocr = self._settings.get("ocr", {})

        # AI tab
        if ai.get("ollama_base_url"):
            self._ollama_url.setText(ai["ollama_base_url"])
        if ai.get("llm_model"):
            self._llm_model.setText(ai["llm_model"])
        if ai.get("vision_model"):
            self._vision_model.setText(ai["vision_model"])
        if ai.get("embedding_model"):
            self._embedding_model.setText(ai["embedding_model"])
        if ai.get("max_tokens"):
            self._max_tokens.setValue(ai["max_tokens"])
        if ai.get("timeout_seconds"):
            self._timeout.setValue(ai["timeout_seconds"])

        # Screen tab
        self._screen_enabled.setChecked(screen.get("enabled", True))

        # Audio tab
        self._system_audio_enabled.setChecked(audio.get("system_audio_enabled", False))
        self._mic_enabled.setChecked(audio.get("microphone_enabled", False))
        if audio.get("whisper_model_size"):
            self._whisper_model_size.setCurrentText(audio["whisper_model_size"])

        # Auto answer
        if answer.get("mode"):
            self._answer_mode.setCurrentText(answer["mode"])

        # Privacy
        self._save_transcripts.setChecked(privacy.get("save_transcripts", False))
        self._save_screenshots.setChecked(privacy.get("save_screenshots", False))
        self._capture_exclusion.setChecked(privacy.get("capture_exclusion_enabled", True))

        # Keyboard
        for attr, key in [
            ("_hotkey_toggle", "toggle_overlay"),
            ("_hotkey_expand", "expand_overlay"),
            ("_hotkey_ask", "ask_question"),
            ("_hotkey_hide", "hide_overlay"),
            ("_hotkey_auto", "toggle_auto_answer"),
            ("_hotkey_screen", "capture_and_ask"),
            ("_hotkey_mic", "toggle_microphone"),
            ("_hotkey_audio", "toggle_system_audio"),
        ]:
            val = keyboard.get(key, "")
            if val:
                getattr(self, attr).setText(val)

    def _on_save(self) -> None:
        """Collect all settings and emit."""
        self._settings["ai"] = {
            "ollama_base_url": self._ollama_url.text(),
            "llm_model": self._llm_model.text(),
            "vision_model": self._vision_model.text(),
            "embedding_model": self._embedding_model.text(),
            "max_tokens": self._max_tokens.value(),
            "timeout_seconds": self._timeout.value(),
        }
        self._settings["screen"] = {
            "enabled": self._screen_enabled.isChecked(),
        }
        self._settings["audio"] = {
            "system_audio_enabled": self._system_audio_enabled.isChecked(),
            "microphone_enabled": self._mic_enabled.isChecked(),
            "whisper_model_size": self._whisper_model_size.currentText(),
        }
        self._settings["answer"] = {
            "mode": self._answer_mode.currentText(),
        }
        self._settings["privacy"] = {
            "save_transcripts": self._save_transcripts.isChecked(),
            "save_screenshots": self._save_screenshots.isChecked(),
            "capture_exclusion_enabled": self._capture_exclusion.isChecked(),
        }
        self._settings["keyboard"] = {
            "toggle_overlay": self._hotkey_toggle.text(),
            "expand_overlay": self._hotkey_expand.text(),
            "ask_question": self._hotkey_ask.text(),
            "hide_overlay": self._hotkey_hide.text(),
            "toggle_auto_answer": self._hotkey_auto.text(),
            "capture_and_ask": self._hotkey_screen.text(),
            "toggle_microphone": self._hotkey_mic.text(),
            "toggle_system_audio": self._hotkey_audio.text(),
        }
        self._settings["performance"] = {
            "gpu_enabled": self._gpu_enabled.isChecked(),
            "max_memory_mb": self._max_memory.value(),
            "background_threads": self._bg_threads.value(),
        }

        self.settings_changed.emit(self._settings)
        self.close_requested.emit()

    def _test_connection(self) -> None:
        """Test Ollama connection."""
        try:
            import urllib.request
            url = self._ollama_url.text().strip()
            req = urllib.request.Request(f"{url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    QMessageBox.information(self, "Connection Test", "✓ Connected to Ollama!")
                else:
                    QMessageBox.warning(self, "Connection Test", f"Unexpected response: {resp.status}")
        except Exception as e:
            QMessageBox.critical(self, "Connection Test", f"✗ Failed to connect: {e}")

    def _clear_session(self) -> None:
        reply = QMessageBox.question(
            self, "Clear Session", "Clear all data for the current session?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            logger.info("User cleared session data")

    def _clear_all(self) -> None:
        reply = QMessageBox.warning(
            self, "Clear All History",
            "This will delete ALL conversation history, transcripts, and saved data. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            logger.info("User cleared all history")

    def _delete_database(self) -> None:
        reply = QMessageBox.critical(
            self, "Delete Database",
            "This will permanently delete the entire database. This cannot be undone. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            logger.info("User requested database deletion")

    def _apply_styling(self) -> None:
        self.setStyleSheet("""
            QWidget {
                background-color: #1e1e22;
                color: #ddd;
            }
            QTabWidget::pane {
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 6px;
                background: #222228;
            }
            QTabBar::tab {
                background: #2a2a30;
                color: #999;
                padding: 8px 16px;
                border: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #222228;
                color: #7c6aef;
                font-weight: bold;
            }
            QGroupBox {
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 16px;
                font-weight: bold;
                color: #ccc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                padding: 0 8px;
            }
            QLabel { color: #ccc; }
            QCheckBox { color: #ccc; spacing: 8px; }
            QCheckBox::indicator {
                width: 16px; height: 16px;
                border-radius: 4px;
                border: 1px solid #555;
                background: #333;
            }
            QCheckBox::indicator:checked {
                background: #7c6aef;
                border-color: #7c6aef;
            }
            QLineEdit, QSpinBox, QComboBox {
                background: #2a2a30;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                color: #ddd;
                padding: 6px 10px;
                min-height: 24px;
            }
            QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
                border-color: rgba(124, 106, 239, 0.5);
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #333;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 16px; height: 16px;
                background: #7c6aef;
                border-radius: 8px;
                margin: -6px 0;
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                color: #ccc;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
                color: #fff;
            }
            #settingsSaveBtn {
                background: #7c6aef;
                color: white;
                border: none;
                font-weight: bold;
            }
            #settingsSaveBtn:hover {
                background: #6b5ae0;
            }
            #dangerBtn {
                border-color: #e74c3c;
                color: #e74c3c;
            }
            #dangerBtn:hover {
                background: rgba(231, 76, 60, 0.15);
            }
            QFormLayout QLabel {
                min-width: 140px;
            }
        """)
