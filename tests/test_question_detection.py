"""Tests for question detection."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vision.question_detector import QuestionDetector, DetectedQuestion


class TestQuestionDetector:
    """Tests for QuestionDetector."""

    def setup_method(self):
        self.detector = QuestionDetector()

    def test_question_mark_detection(self):
        """Detect sentences ending with question marks."""
        text = "What is the capital of France?"
        results = self.detector.detect(text)
        assert len(results) > 0
        assert any("France" in r.text for r in results)

    def test_question_starter_detection(self):
        """Detect sentences starting with question words."""
        text = "How does virtual memory work"
        results = self.detector.detect(text)
        assert len(results) > 0
        assert results[0].confidence > 0.4

    def test_numbered_question_detection(self):
        """Detect numbered questions."""
        text = "Question 1: What is process scheduling?"
        results = self.detector.detect(text)
        assert len(results) > 0

    def test_q_prefix_detection(self):
        """Detect Q1. prefix format."""
        text = "Q1. Define a thread"
        results = self.detector.detect(text)
        assert len(results) > 0

    def test_multiple_choice_detection(self):
        """Detect multiple choice format."""
        text = """What is the primary purpose of a mutex?
A. Thread synchronization
B. Memory allocation
C. File I/O
D. Network communication"""
        results = self.detector.detect(text)
        assert len(results) > 0
        assert results[0].pattern_type == "multiple_choice"

    def test_empty_text(self):
        """Handle empty text."""
        results = self.detector.detect("")
        assert len(results) == 0

    def test_no_questions(self):
        """Text with no questions."""
        text = "The operating system manages hardware resources."
        results = self.detector.detect(text)
        assert len(results) == 0

    def test_high_confidence_check(self):
        """Check high confidence detection."""
        text = "What is the time complexity of binary search?"
        assert self.detector.has_high_confidence_question(text) is True

    def test_deduplication(self):
        """Questions are deduplicated."""
        text = "What is a process?\nWhat is a process?"
        results = self.detector.detect(text)
        assert len(results) == 1

    def test_multiple_questions(self):
        """Detect multiple questions in text."""
        text = """What is a process?
A process is a running program.
Why is scheduling important?
Thread vs process - which is better?"""
        results = self.detector.detect(text)
        assert len(results) >= 2
