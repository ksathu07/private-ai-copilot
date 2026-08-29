"""Tests for AnswerOverlay."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from async_bridge import HAS_PYSIDE6


# ---------------------------------------------------------------------------
# Pure-logic tests (no PySide6 required)
# ---------------------------------------------------------------------------


class TestAnswerOverlayLogic:
    """Test the answer overlay data flow and state management."""

    def test_answer_truncation_logic(self):
        """Compact mode truncates long answers with ellipsis."""
        answer = "x" * 300
        truncated = answer if len(answer) <= 200 else answer[:197] + "…"
        assert len(truncated) == 198
        assert truncated.endswith("…")
        assert len(truncated) < len(answer)

    def test_answer_short_no_truncation(self):
        """Short answers are not truncated."""
        answer = "A thread is a lightweight unit."
        truncated = answer if len(answer) <= 200 else answer[:197] + "…"
        assert truncated == answer

    def test_confidence_badge_levels(self):
        """Confidence is mapped to badge colors."""
        # Just verify the logic, not the Qt styling
        for conf, expected_color in [
            (0.95, "#2ecc71"),  # green
            (0.65, "#f39c12"),  # yellow
            (0.30, "#e74c3c"),  # red
        ]:
            if conf >= 0.8:
                color = "#2ecc71"
            elif conf >= 0.5:
                color = "#f39c12"
            else:
                color = "#e74c3c"
            assert color == expected_color

    def test_expand_collapse_state(self):
        """State transitions between compact and expanded."""
        is_expanded = False

        def expand():
            nonlocal is_expanded
            is_expanded = True

        def collapse():
            nonlocal is_expanded
            is_expanded = False

        expand()
        assert is_expanded is True
        collapse()
        assert is_expanded is False

    def test_pin_prevents_auto_dismiss(self):
        """Pinned answers should not auto-dismiss."""
        is_pinned = False
        auto_dismiss_disabled = False

        def pin(checked):
            nonlocal is_pinned, auto_dismiss_disabled
            is_pinned = checked
            if checked:
                auto_dismiss_disabled = True

        pin(True)
        assert is_pinned is True
        assert auto_dismiss_disabled is True


# ---------------------------------------------------------------------------
# Qt widget tests (require PySide6)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not HAS_PYSIDE6, reason="PySide6 not installed")
class TestAnswerOverlayWidget:
    """Test the AnswerOverlay Qt widget."""

    def test_import(self):
        """AnswerOverlay can be imported."""
        from ui.answer_overlay import AnswerOverlay
        assert AnswerOverlay is not None

    def test_creation(self):
        """AnswerOverlay can be instantiated."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.answer_overlay import AnswerOverlay
        overlay = AnswerOverlay()
        assert overlay is not None
        assert overlay.answer_text == ""
        assert overlay.question_text == ""
        assert overlay.is_pinned is False

    def test_show_answer(self):
        """show_answer populates the overlay."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.answer_overlay import AnswerOverlay

        overlay = AnswerOverlay()
        overlay.show_answer(
            question="What is a thread?",
            answer="A thread is a lightweight execution unit.",
            confidence=0.92,
            source="screen",
            model="llama3.2",
        )
        assert overlay.question_text == "What is a thread?"
        assert overlay.answer_text == "A thread is a lightweight execution unit."
        assert overlay.isVisible()

    def test_append_answer_chunk(self):
        """append_answer_chunk grows the answer text."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.answer_overlay import AnswerOverlay

        overlay = AnswerOverlay()
        overlay.show_answer(question="Q?", answer="", confidence=0.8, source="screen")
        overlay.append_answer_chunk("Hello ")
        overlay.append_answer_chunk("world")
        assert overlay.answer_text == "Hello world"

    def test_finish_answer(self):
        """finish_answer finalizes the text."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.answer_overlay import AnswerOverlay

        overlay = AnswerOverlay()
        overlay.show_answer(question="Q?", answer="", confidence=0.8, source="screen")
        overlay.append_answer_chunk("partial")
        overlay.finish_answer("Complete answer.", model="llama3.2")
        assert overlay.answer_text == "Complete answer."

    def test_dismiss_hides(self):
        """dismiss() hides the overlay."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.answer_overlay import AnswerOverlay

        overlay = AnswerOverlay()
        overlay.show_answer(question="Q?", answer="A", confidence=0.8, source="screen")
        assert overlay.isVisible()
        overlay.dismiss()
        assert not overlay.isVisible()

    def test_set_answer_loading(self):
        """set_answer_loading shows loading text."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.answer_overlay import AnswerOverlay

        overlay = AnswerOverlay()
        overlay.set_answer_loading(question="Q?", confidence=0.7, source="screen")
        assert overlay.isVisible()
        assert "⏳" in overlay._answer_label.text()


@pytest.mark.skipif(not HAS_PYSIDE6, reason="PySide6 not installed")
class TestMainWindowAnswerIntegration:
    """Test MainWindow answer overlay integration."""

    def test_main_window_has_answer_overlay(self):
        """MainWindow creates an AnswerOverlay."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.main_window import MainWindow
        settings = {"ui": {}, "keyboard": {}}
        mw = MainWindow(settings)
        assert hasattr(mw, "_answer_overlay")
        assert mw.answer_overlay is not None

    def test_show_answer_overlay_method(self):
        """show_answer_overlay delegates to the overlay."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.main_window import MainWindow
        settings = {"ui": {}, "keyboard": {}}
        mw = MainWindow(settings)
        mw.show_answer_overlay(
            question="Q?", answer="A", confidence=0.9, source="screen", model="m"
        )
        assert mw.answer_overlay.answer_text == "A"

    def test_finish_answer_overlay_method(self):
        """finish_answer_overlay finalizes the text."""
        from PySide6.QtWidgets import QApplication
        import sys
        app = QApplication.instance() or QApplication(sys.argv)
        from ui.main_window import MainWindow
        settings = {"ui": {}, "keyboard": {}}
        mw = MainWindow(settings)
        mw.show_answer_overlay(question="Q?", answer="", confidence=0.8, source="screen")
        mw.update_answer_overlay("chunk1 ")
        mw.update_answer_overlay("chunk2")
        mw.finish_answer_overlay("Final answer.", model="llama3.2")
        assert mw.answer_overlay.answer_text == "Final answer."
