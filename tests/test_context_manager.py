"""Tests for context manager."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from context.context_manager import ContextManager


class TestContextManager:
    """Tests for ContextManager."""

    def setup_method(self):
        self.cm = ContextManager(window_seconds=60)

    def test_add_transcript(self):
        """Test adding transcript entries."""
        self.cm.add_transcript("Hello world", source="system", speaker="other")
        entries = self.cm.get_recent_entries()
        assert len(entries) == 1
        assert entries[0].source == "transcript"

    def test_add_screen_context(self):
        """Test adding screen context."""
        self.cm.add_screen_context("OCR text here", application="Chrome")
        assert self.cm.get_screen_text() == "OCR text here"
        assert self.cm.get_application() == "Chrome"

    def test_add_question(self):
        """Test adding questions."""
        self.cm.add_question("What is a process?", confidence=0.9)
        ctx = self.cm.get_relevant_context("process")
        assert len(ctx["recent_questions"]) == 1

    def test_get_relevant_context(self):
        """Test getting relevant context."""
        self.cm.add_screen_context("Python code on screen", application="VSCode")
        self.cm.add_transcript("Let me explain this code", source="system")
        self.cm.add_question("What does this function do?")

        ctx = self.cm.get_relevant_context("function")
        assert ctx["application"] == "VSCode"
        assert "Python code" in ctx["screen_text"]

    def test_clear(self):
        """Test clearing context."""
        self.cm.add_transcript("test")
        self.cm.add_screen_context("test")
        self.cm.clear()
        assert self.cm.get_screen_text() == ""
        assert self.cm.get_application() == "unknown"

    def test_full_transcript(self):
        """Test getting full transcript text."""
        self.cm.add_transcript("First sentence", source="system")
        self.cm.add_transcript("Second sentence", source="microphone")
        text = self.cm.get_full_transcript()
        assert "First sentence" in text
        assert "Second sentence" in text
