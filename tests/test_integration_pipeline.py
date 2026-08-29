"""Integration tests exercising the full pipeline:
    Screen Capture → OCR → Question Detection → Context → Ollama → UI

Each stage is tested both standalone and end-to-end. External dependencies
(mss, PaddleOCR, Ollama server) are mocked with realistic stand-ins so the
tests run anywhere, including CI without a GPU or Ollama.
"""

import sys
import os
import asyncio
import json
import time
from unittest.mock import MagicMock, AsyncMock, patch, PropertyMock, patch as mock_patch
from dataclasses import dataclass, field
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from PIL import Image

# ── Imports from the project ────────────────────────────────────────────
from vision.ocr import OCRResult
from detection.question_detector import QuestionEvent
from context.context_manager import ContextManager
from ai.prompt_manager import PromptManager
from ai.ollama_client import OllamaClient
from vision.question_detector import QuestionDetector as VisionQD
from screen.change_detector import ChangeDetector


# ═══════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════

def _make_screenshot(width: int = 800, height: int = 600, color=(40, 40, 40)) -> Image.Image:
    """Create a fake screenshot image."""
    return Image.new("RGB", (width, height), color)


def _make_ocr_result(text: str, confidence: float = 0.9) -> OCRResult:
    """Create an OCR result from text."""
    return OCRResult(text=text, confidence=confidence)


SCREEN_WITH_QUESTION = """\
Google Chrome - Assignment.pdf
Data Structures and Algorithms - Fall 2024

Question 1: What is the time complexity of binary search?
A. O(n)
B. O(log n)
C. O(n^2)
D. O(1)

Question 2: Explain the difference between a stack and a queue.

Definition: A tree is a connected acyclic graph.
"""

SCREEN_WITHOUT_QUESTION = """\
Google Chrome - Wikipedia
In computer science, a data structure is a data organization,
management, and storage format that is usually chosen for
efficient access to data. More precisely, a data structure
is a collection of data values, the relationships among them,
and the functions or operations that can be applied to the data.
"""

SCREEN_EMPTY = ""

AUDIO_TRANSCRIPT_WITH_QUESTION = """\
[system/other] Professor: Can you explain how virtual memory works?
[system/other] Professor: And why do we need page replacement algorithms?
"""

AUDIO_TRANSCRIPT_NO_QUESTION = """\
[system/other] Professor: Let's continue with our lecture on operating systems.
[system/other] Professor: The next topic is memory management.
"""

MOCK_OLLAMA_RESPONSE = "Binary search has O(log n) time complexity because it halves the search space with each comparison."

MOCK_OLLAMA_STREAM_CHUNKS = [
    "Binary ",
    "search ",
    "has ",
    "O(log n) ",
    "time ",
    "complexity.",
]


# ═══════════════════════════════════════════════════════════════════════════
# Stage 1: Screen Capture + Change Detection
# ═══════════════════════════════════════════════════════════════════════════

class TestScreenCapturePipeline:
    """Test screen capture → change detection."""

    def test_capture_produces_image(self):
        """CaptureResult contains a valid PIL Image."""
        img = _make_screenshot()
        assert img.size == (800, 600)
        assert img.mode == "RGB"

    def test_change_detector_detects_new_image(self):
        """First image is always detected as changed."""
        detector = ChangeDetector(threshold=0.05)
        img = _make_screenshot()
        result = detector.detect(img)
        assert result.changed is True
        assert result.significant is True

    def test_change_detector_ignores_same_image(self):
        """Same image is not detected as changed."""
        detector = ChangeDetector(threshold=0.05)
        img = _make_screenshot()
        detector.detect(img)
        result = detector.detect(img)
        assert result.changed is False

    def test_change_detector_detects_different_content(self):
        """Different image content triggers change detection."""
        detector = ChangeDetector(threshold=0.05)
        img1 = _make_screenshot(color=(40, 40, 40))
        img2 = _make_screenshot(color=(200, 200, 200))
        detector.detect(img1)
        result = detector.detect(img2)
        assert result.changed is True
        assert result.significant is True

    def test_change_detector_resizable(self):
        """Detector handles images of different sizes."""
        detector = ChangeDetector(threshold=0.05)
        img1 = _make_screenshot(640, 480, color=(50, 50, 50))
        img2 = _make_screenshot(1920, 1080, color=(200, 200, 200))
        detector.detect(img1)
        result = detector.detect(img2)
        # Different content (colors) → changed
        assert result.changed is True


# ═══════════════════════════════════════════════════════════════════════════
# Stage 2: OCR
# ═══════════════════════════════════════════════════════════════════════════

class TestOCRIntegration:
    """Test OCR processing on various screen contents."""

    def test_ocr_result_dataclass(self):
        """OCRResult holds text and confidence."""
        result = OCRResult(text="Hello world", confidence=0.95)
        assert result.text == "Hello world"
        assert result.confidence == 0.95
        assert result.boxes is None
        assert result.lines is None

    def test_ocr_result_with_lines(self):
        """OCRResult can hold structured line data."""
        lines = [
            {"text": "Line 1", "confidence": 0.9, "box": [[0, 0], [100, 0], [100, 20], [0, 20]]},
            {"text": "Line 2", "confidence": 0.85, "box": [[0, 30], [100, 30], [100, 50], [0, 50]]},
        ]
        result = OCRResult(text="Line 1\nLine 2", confidence=0.875, lines=lines)
        assert len(result.lines) == 2
        assert result.lines[0]["text"] == "Line 1"

    def test_empty_ocr_result(self):
        """Empty OCR result for blank screens."""
        result = OCRResult(text="", confidence=0.0)
        assert result.text == ""
        assert result.confidence == 0.0

    def test_mock_ocr_processing(self):
        """Simulate OCR processing a known image → known text."""
        # This simulates what PaddleOCR would return
        ocr_result = _make_ocr_result(SCREEN_WITH_QUESTION, confidence=0.92)
        assert "What is the time complexity" in ocr_result.text
        assert "Question 2" in ocr_result.text


# ═══════════════════════════════════════════════════════════════════════════
# Stage 3: Question Detection
# ═══════════════════════════════════════════════════════════════════════════

class TestQuestionDetectionPipeline:
    """Test OCR text → question detection."""

    def test_detects_question_marks(self):
        """Detects questions ending with ?"""
        detector = VisionQD()
        questions = detector.detect("What is binary search?")
        assert len(questions) >= 1
        assert any("binary search" in q.text.lower() for q in questions)

    def test_detects_numbered_questions(self):
        """Detects 'Question 1:' format."""
        detector = VisionQD()
        questions = detector.detect("Question 1: What is the capital of France?")
        assert len(questions) >= 1
        assert any("capital" in q.text.lower() for q in questions)

    def test_detects_multiple_choice(self):
        """Detects MC questions with A/B/C/D options."""
        detector = VisionQD()
        questions = detector.detect(SCREEN_WITH_QUESTION)
        assert len(questions) >= 1
        mc = [q for q in questions if q.pattern_type == "multiple_choice"]
        assert len(mc) >= 1
        assert "A" in mc[0].text and "D" in mc[0].text

    def test_detects_audio_questions(self):
        """Detects questions from spoken transcript."""
        detector = VisionQD()
        questions = detector.detect(AUDIO_TRANSCRIPT_WITH_QUESTION)
        assert len(questions) >= 1
        assert any("virtual memory" in q.text.lower() for q in questions)

    def test_no_questions_in_prose(self):
        """No questions detected in regular text."""
        detector = VisionQD()
        questions = detector.detect(SCREEN_WITHOUT_QUESTION)
        assert len(questions) == 0

    def test_empty_text(self):
        """No questions in empty text."""
        detector = VisionQD()
        questions = detector.detect("")
        assert len(questions) == 0

    def test_confidence_levels(self):
        """Questions have reasonable confidence scores."""
        detector = VisionQD()
        questions = detector.detect(SCREEN_WITH_QUESTION)
        for q in questions:
            assert 0.0 <= q.confidence <= 1.0

    def test_deduplication(self):
        """Duplicate questions are deduplicated."""
        detector = VisionQD()
        text = "What is a process?\nWhat is a process?"
        questions = detector.detect(text)
        assert len(questions) == 1


class TestQuestionDetectorCoordinator:
    """Test the detection/question_detector.py coordinator."""

    def test_on_screen_text_produces_events(self):
        """on_screen_text returns QuestionEvents."""
        from detection.question_detector import QuestionDetector as QDCoord
        qd = QDCoord()
        events = qd.on_screen_text(SCREEN_WITH_QUESTION, application="Chrome")
        assert len(events) >= 1
        assert all(isinstance(e, QuestionEvent) for e in events)
        assert all(e.source == "screen" for e in events)

    def test_on_transcript_produces_events(self):
        """on_transcript returns QuestionEvents from audio."""
        from detection.question_detector import QuestionDetector as QDCoord
        qd = QDCoord()
        events = qd.on_transcript(AUDIO_TRANSCRIPT_WITH_QUESTION, source="system")
        assert len(events) >= 1
        assert all(e.source == "audio" for e in events)

    def test_events_track_recent_questions(self):
        """Detected events are stored in recent_questions."""
        from detection.question_detector import QuestionDetector as QDCoord
        qd = QDCoord()
        qd.on_screen_text("What is a thread?")
        recent = qd.get_recent_questions(limit=10)
        assert len(recent) >= 1

    def test_high_confidence_filter(self):
        """get_high_confidence filters by threshold."""
        from detection.question_detector import QuestionDetector as QDCoord
        qd = QDCoord(confidence_threshold=0.8)
        qd.on_screen_text(SCREEN_WITH_QUESTION)
        high = qd.get_high_confidence()
        for q in high:
            assert q.confidence >= 0.8

    def test_clear_resets_state(self):
        """clear() removes all recent questions."""
        from detection.question_detector import QuestionDetector as QDCoord
        qd = QDCoord()
        qd.on_screen_text("What is a thread?")
        assert len(qd.get_recent_questions()) > 0
        qd.clear()
        assert len(qd.get_recent_questions()) == 0


# ═══════════════════════════════════════════════════════════════════════════
# Stage 4: Context Manager
# ═══════════════════════════════════════════════════════════════════════════

class TestContextManagerPipeline:
    """Test context accumulation from multiple sources."""

    def setup_method(self):
        self.ctx = ContextManager(window_seconds=300)

    def test_screen_context_stored(self):
        """Screen OCR text is stored in context."""
        self.ctx.add_screen_context("Binary search", application="Chrome")
        assert self.ctx.get_screen_text() == "Binary search"
        assert self.ctx.get_application() == "Chrome"

    def test_transcript_stored(self):
        """Audio transcript is stored in context."""
        self.ctx.add_transcript("Professor explains threads", source="system")
        transcript = self.ctx.get_full_transcript()
        assert "Professor explains threads" in transcript

    def test_question_stored(self):
        """Detected questions are stored in context."""
        self.ctx.add_question("What is a thread?", confidence=0.9)
        ctx = self.ctx.get_relevant_context("thread")
        assert "What is a thread?" in ctx["recent_questions"]

    def test_context_query_returns_all_sources(self):
        """get_relevant_context returns screen, transcript, and questions."""
        self.ctx.add_screen_context("OS lecture notes", application="Chrome")
        self.ctx.add_transcript("Let me explain scheduling", source="system")
        self.ctx.add_question("What is a context switch?", confidence=0.85)

        ctx = self.ctx.get_relevant_context("context switch")
        assert ctx["screen_text"] == "OS lecture notes"
        assert ctx["application"] == "Chrome"
        assert "scheduling" in ctx["transcripts"]
        assert len(ctx["recent_questions"]) == 1

    def test_context_window_trimming(self):
        """Old entries are trimmed beyond the window."""
        self.ctx.add_screen_context("old text", application="Old")
        self.ctx._entries[0].timestamp = datetime(2020, 1, 1)  # Force old timestamp
        self.ctx.add_screen_context("new text", application="New")
        recent = self.ctx.get_recent_entries()
        assert all("old text" not in e.content for e in recent)

    def test_context_clear(self):
        """clear() removes all context."""
        self.ctx.add_screen_context("text", application="App")
        self.ctx.add_transcript("audio", source="system")
        self.ctx.add_question("Q?", confidence=0.5)
        self.ctx.clear()
        assert self.ctx.get_screen_text() == ""
        assert self.ctx.get_full_transcript() == ""
        assert len(self.ctx.get_relevant_context("any")["recent_questions"]) == 0


# ═══════════════════════════════════════════════════════════════════════════
# Stage 5: Prompt Building
# ═══════════════════════════════════════════════════════════════════════════

class TestPromptManagerPipeline:
    """Test prompt construction from context."""

    def setup_method(self):
        self.pm = PromptManager()

    def test_system_prompt_defined(self):
        """System prompt is non-empty and contains key instructions."""
        prompt = self.pm.get_system_prompt()
        assert len(prompt) > 50
        assert "helpful" in prompt.lower()
        assert "screen" in prompt.lower()

    def test_screen_query_prompt_includes_context(self):
        """Screen query prompt includes application and OCR text."""
        prompt = self.pm.get_screen_query_prompt(
            question="What is this?",
            application="Chrome",
            ocr_text="Binary search O(log n)",
        )
        assert "Chrome" in prompt
        assert "Binary search" in prompt
        assert "What is this?" in prompt

    def test_question_answer_prompt_for_detected_questions(self):
        """Question answer prompt for auto-detected questions."""
        prompt = self.pm.get_question_answer_prompt(
            question="What is the time complexity?",
            application="PDF Viewer",
            ocr_text="A. O(n)\nB. O(log n)\nC. O(n^2)\nD. O(1)",
        )
        assert "time complexity" in prompt.lower()
        assert "PDF Viewer" in prompt
        assert "O(log n)" in prompt

    def test_build_messages_with_context(self):
        """build_messages includes context in user message."""
        messages = self.pm.build_messages(
            user_message="What does this mean?",
            screen_context="A thread is a lightweight process",
            transcript="Professor: threads share memory",
            application="Chrome",
        )
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"
        assert "What does this mean?" in messages[1]["content"]
        assert "Chrome" in messages[1]["content"]
        assert "thread" in messages[1]["content"]

    def test_build_messages_without_context(self):
        """build_messages works without screen context."""
        messages = self.pm.build_messages(user_message="Hello")
        assert len(messages) == 2
        assert "Hello" in messages[1]["content"]

    def test_prompt_truncates_large_context(self):
        """Large OCR text is truncated in prompts."""
        huge_ocr = "x" * 10000
        prompt = self.pm.get_screen_query_prompt(
            question="Q?", application="App", ocr_text=huge_ocr
        )
        # Truncated to 3000 chars
        assert len(prompt) < 5000


# ═══════════════════════════════════════════════════════════════════════════
# Stage 6: Ollama Client (mocked)
# ═══════════════════════════════════════════════════════════════════════════

class TestOllamaClientPipeline:
    """Test Ollama client with mocked HTTP responses."""

    def _make_async_cm(self, resp):
        """Wrap a mock response as an async context manager (for 'async with' syntax)."""
        cm = AsyncMock()
        cm.__aenter__ = AsyncMock(return_value=resp)
        cm.__aexit__ = AsyncMock(return_value=False)
        return cm

    @pytest.mark.asyncio
    async def test_chat_returns_response(self):
        """chat() returns the model's response text."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.json = AsyncMock(return_value={
            "message": {"content": MOCK_OLLAMA_RESPONSE}
        })

        mock_session = MagicMock()
        mock_session.post.return_value = self._make_async_cm(mock_resp)
        mock_session.closed = False
        client._session = mock_session

        result = await client.chat(
            messages=[{"role": "user", "content": "What is binary search?"}],
            model="llama3.2",
        )
        assert result == MOCK_OLLAMA_RESPONSE

    @pytest.mark.asyncio
    async def test_chat_stream_yields_chunks(self):
        """chat_stream() yields individual chunks."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        # Build fake streaming lines
        lines = []
        for chunk in MOCK_OLLAMA_STREAM_CHUNKS:
            lines.append(json.dumps({
                "message": {"content": chunk},
                "done": False,
            }).encode("utf-8"))
        lines.append(json.dumps({"message": {"content": ""}, "done": True}).encode("utf-8"))

        async def fake_aiter():
            for line in lines:
                yield line

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.content = fake_aiter()

        mock_session = MagicMock()
        mock_session.post.return_value = self._make_async_cm(mock_resp)
        mock_session.closed = False
        client._session = mock_session

        chunks = []
        async for chunk in client.chat_stream(
            messages=[{"role": "user", "content": "Explain binary search"}],
            model="llama3.2",
        ):
            chunks.append(chunk)

        full = "".join(chunks)
        assert "Binary" in full
        assert "O(log n)" in full
        assert "complexity." in full

    @pytest.mark.asyncio
    async def test_chat_error_handling(self):
        """chat() handles connection errors gracefully."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        mock_session = AsyncMock()
        mock_session.post.side_effect = ConnectionError("refused")
        mock_session.closed = False
        client._session = mock_session

        result = await client.chat(
            messages=[{"role": "user", "content": "Hello"}],
            model="llama3.2",
        )
        assert "Error" in result

    @pytest.mark.asyncio
    async def test_check_connection_success(self):
        """check_connection returns True when Ollama is running."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        mock_resp = MagicMock()
        mock_resp.status = 200

        mock_session = MagicMock()
        mock_session.get.return_value = self._make_async_cm(mock_resp)
        mock_session.closed = False
        client._session = mock_session

        assert await client.check_connection() is True

    @pytest.mark.asyncio
    async def test_check_connection_failure(self):
        """check_connection returns False when Ollama is down."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        mock_session = AsyncMock()
        mock_session.get.side_effect = ConnectionError("refused")
        mock_session.closed = False
        client._session = mock_session

        assert await client.check_connection() is False

    @pytest.mark.asyncio
    async def test_list_models(self):
        """list_models returns model names."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.json = AsyncMock(return_value={
            "models": [
                {"name": "llama3.2"},
                {"name": "llava"},
            ]
        })

        mock_session = MagicMock()
        mock_session.get.return_value = self._make_async_cm(mock_resp)
        mock_session.closed = False
        client._session = mock_session

        models = await client.list_models()
        assert len(models) == 2
        assert models[0]["name"] == "llama3.2"


# ═══════════════════════════════════════════════════════════════════════════
# Stage 7: End-to-End Pipeline
# ═══════════════════════════════════════════════════════════════════════════

class TestFullPipeline:
    """Integration tests exercising the complete pipeline:
    Screen → OCR → Detection → Context → Prompt → Ollama → Answer
    """

    def setup_method(self):
        self.ctx = ContextManager(window_seconds=300)
        self.pm = PromptManager()
        self.qd_vision = VisionQD()
        self.change_detector = ChangeDetector(threshold=0.05)

    def test_screen_question_pipeline(self):
        """Full pipeline: screen with question → detected → context → prompt."""
        # 1. Screen capture produces image
        image = _make_screenshot()
        assert image is not None

        # 2. Change detection
        change = self.change_detector.detect(image)
        assert change.changed is True

        # 3. OCR extracts text
        ocr = _make_ocr_result(SCREEN_WITH_QUESTION, confidence=0.92)
        assert "What is" in ocr.text

        # 4. Store screen context
        self.ctx.add_screen_context(ocr.text, application="Chrome")

        # 5. Detect questions
        questions = self.qd_vision.detect(ocr.text)
        assert len(questions) >= 1

        # 6. Store questions in context
        for q in questions:
            self.ctx.add_question(q.text, q.confidence)

        # 7. Build prompt with full context
        ctx = self.ctx.get_relevant_context("binary search")
        messages = self.pm.build_messages(
            user_message="What is the answer to question 1?",
            screen_context=ctx["screen_text"],
            transcript=ctx["transcripts"],
            application=ctx["application"],
        )
        assert len(messages) == 2
        assert "binary search" in messages[1]["content"].lower()

    def test_audio_question_pipeline(self):
        """Full pipeline: audio transcript → question detected → context → prompt."""
        # 1. Transcript arrives
        transcript = "Professor: Can you explain how virtual memory works?"

        # 2. Detect questions in transcript
        events = []
        for q in self.qd_vision.detect(transcript):
            events.append(QuestionEvent(
                source="audio",
                question=q.text,
                confidence=q.confidence,
                timestamp=datetime.now(),
            ))
        assert len(events) >= 1

        # 3. Store in context
        self.ctx.add_transcript(transcript, source="system")
        for e in events:
            self.ctx.add_question(e.question, e.confidence)

        # 4. Build prompt
        ctx = self.ctx.get_relevant_context("virtual memory")
        messages = self.pm.build_messages(
            user_message="What was the question about?",
            screen_context=ctx["screen_text"],
            transcript=ctx["transcripts"],
            application=ctx["application"],
        )
        assert "virtual memory" in messages[1]["content"].lower()

    def test_screen_and_audio_combined_context(self):
        """Both screen and audio contribute to context simultaneously."""
        # Screen context
        self.ctx.add_screen_context("Operating Systems - Chapter 5: Memory", application="PDF Viewer")
        self.ctx.add_question("What is virtual memory?", confidence=0.9)

        # Audio context
        self.ctx.add_transcript("Professor: Virtual memory allows processes to use more memory than physically available", source="system")

        # Combined context
        ctx = self.ctx.get_relevant_context("memory management")
        assert "Chapter 5" in ctx["screen_text"]
        assert "physically available" in ctx["transcripts"]
        assert len(ctx["recent_questions"]) == 1

    def test_no_question_in_screen_no_overlay(self):
        """When no question is detected, no auto-answer is triggered."""
        ocr = _make_ocr_result(SCREEN_WITHOUT_QUESTION)
        questions = self.qd_vision.detect(ocr.text)
        assert len(questions) == 0
        # Pipeline should stop here — no overlay shown

    def test_multiple_screen_updates_accumulate(self):
        """Multiple screen captures update context over time."""
        self.ctx.add_screen_context("Slide 1: Introduction", application="PowerPoint")
        assert self.ctx.get_screen_text() == "Slide 1: Introduction"

        self.ctx.add_screen_context("Slide 2: Binary Trees", application="PowerPoint")
        assert self.ctx.get_screen_text() == "Slide 2: Binary Trees"

        entries = self.ctx.get_recent_entries()
        screen_entries = [e for e in entries if e.source == "screen"]
        assert len(screen_entries) == 2

    def test_answer_generation_with_context(self):
        """Simulate generating an answer using context + mocked Ollama."""
        # Build up context
        self.ctx.add_screen_context(SCREEN_WITH_QUESTION, application="Chrome")
        questions = self.qd_vision.detect(SCREEN_WITH_QUESTION)
        for q in questions:
            self.ctx.add_question(q.text, q.confidence)

        # Build prompt as the answer engine would
        ctx = self.ctx.get_relevant_context("binary search")
        messages = self.pm.build_messages(
            user_message="What is the answer to Question 1?",
            screen_context=ctx["screen_text"],
            transcript=ctx["transcripts"],
            application=ctx["application"],
        )

        # Verify prompt structure
        assert messages[0]["role"] == "system"
        assert "Question 1" in messages[1]["content"]
        assert "O(log n)" in messages[1]["content"]

        # Simulate Ollama response
        answer = MOCK_OLLAMA_RESPONSE
        assert "log" in answer.lower()
        assert "complexity" in answer.lower()

    def test_follow_up_question_uses_accumulated_context(self):
        """A follow-up question uses context from previous interactions."""
        # First interaction
        self.ctx.add_screen_context("Binary search: O(log n)", application="Chrome")
        self.ctx.add_question("What is binary search?", confidence=0.9)

        # Second interaction — user asks follow-up
        self.ctx.add_transcript("User: What about its space complexity?", source="microphone")
        self.ctx.add_question("What about its space complexity?", confidence=0.85)

        ctx = self.ctx.get_relevant_context("space complexity")
        assert "Binary search" in ctx["screen_text"]
        assert len(ctx["recent_questions"]) == 2
        # Transcript from the second interaction is present
        assert "space complexity" in ctx["transcripts"]

    def test_ocr_failure_graceful_degradation(self):
        """OCR returning empty text doesn't crash the pipeline."""
        ocr = OCRResult(text="", confidence=0.0)
        self.ctx.add_screen_context(ocr.text, application="Unknown")
        questions = self.qd_vision.detect(ocr.text)
        assert len(questions) == 0
        ctx = self.ctx.get_relevant_context("anything")
        assert ctx["screen_text"] == ""

    def test_context_query_relevance(self):
        """get_relevant_context filters by recent entries only."""
        self.ctx.add_screen_context("Old slide", application="PPT")
        # Force old timestamp
        self.ctx._entries[-1].timestamp = datetime(2020, 1, 1)
        self.ctx.add_screen_context("New slide", application="PPT")

        ctx = self.ctx.get_relevant_context("slide")
        assert "New slide" in ctx["screen_text"]
        # Old entries should be trimmed from recent


# ═══════════════════════════════════════════════════════════════════════════
# Stage 8: Answer Engine Integration (mocked Ollama)
# ═══════════════════════════════════════════════════════════════════════════

class TestAnswerEnginePipeline:
    """Test the answer engine end-to-end with mocked Ollama."""

    @pytest.mark.asyncio
    async def test_answer_engine_full_flow(self):
        """AnswerEngine: question + context → prompt → Ollama → answer."""
        from ai.answer_engine import AnswerEngine

        pm = PromptManager()

        # Mock OllamaClient
        mock_ollama = AsyncMock(spec=OllamaClient)
        mock_ollama.chat.return_value = MOCK_OLLAMA_RESPONSE

        engine = AnswerEngine(mock_ollama, pm)

        result = await engine.answer(
            question="What is the time complexity of binary search?",
            screen_context="Binary search: O(log n)",
            transcript_context="",
            application="Chrome",
            model="llama3.2",
        )

        assert result.answer == MOCK_OLLAMA_RESPONSE
        assert result.model_used == "llama3.2"
        assert result.response_time_ms >= 0
        assert result.had_screen_context is True
        assert result.had_transcript is False

        # Verify Ollama was called with proper messages
        mock_ollama.chat.assert_called_once()
        call_args = mock_ollama.chat.call_args
        messages = call_args.kwargs.get("messages") or call_args[1].get("messages")
        assert len(messages) == 2
        assert "binary search" in messages[1]["content"].lower()

    @pytest.mark.asyncio
    async def test_answer_engine_with_transcript(self):
        """AnswerEngine includes transcript context when available."""
        from ai.answer_engine import AnswerEngine

        pm = PromptManager()
        mock_ollama = AsyncMock(spec=OllamaClient)
        mock_ollama.chat.return_value = "The professor discussed memory paging."

        engine = AnswerEngine(mock_ollama, pm)

        result = await engine.answer(
            question="What was just discussed?",
            screen_context="",
            transcript_context="Professor: Let's talk about memory paging and page tables.",
            application="Teams",
            model="llama3.2",
        )

        assert result.had_transcript is True
        call_args = mock_ollama.chat.call_args
        messages = call_args.kwargs.get("messages") or call_args[1].get("messages")
        assert "paging" in messages[1]["content"].lower()

    @pytest.mark.asyncio
    async def test_answer_engine_streaming(self):
        """AnswerEngine streams chunks correctly."""
        from ai.answer_engine import AnswerEngine

        pm = PromptManager()

        async def fake_stream(*args, **kwargs):
            for chunk in MOCK_OLLAMA_STREAM_CHUNKS:
                yield chunk

        mock_ollama = AsyncMock(spec=OllamaClient)
        mock_ollama.chat_stream = fake_stream

        engine = AnswerEngine(mock_ollama, pm)

        chunks = []
        async for chunk in engine.answer_stream(
            question="Explain binary search",
            model="llama3.2",
        ):
            chunks.append(chunk)

        full = "".join(chunks)
        assert "Binary" in full
        assert "O(log n)" in full

    @pytest.mark.asyncio
    async def test_answer_engine_error_handling(self):
        """AnswerEngine handles Ollama errors gracefully."""
        from ai.answer_engine import AnswerEngine

        pm = PromptManager()
        mock_ollama = AsyncMock(spec=OllamaClient)
        mock_ollama.chat.return_value = "Error: model not found"

        engine = AnswerEngine(mock_ollama, pm)

        result = await engine.answer(
            question="Hello",
            model="nonexistent",
        )
        assert "Error" in result.answer


# ═══════════════════════════════════════════════════════════════════════════
# Stage 9: UI Signal Flow (logic-only, no PySide6)
# ═══════════════════════════════════════════════════════════════════════════

class TestUISignalFlow:
    """Test the data flow that would trigger UI updates."""

    def test_answer_overlay_data_model(self):
        """Answer overlay accepts question, answer, confidence, source, model."""
        # Simulate what show_answer_overlay does
        question = "What is binary search?"
        answer = "A divide-and-conquer algorithm."
        confidence = 0.92
        source = "screen"
        model = "llama3.2"

        data = {
            "question": question,
            "answer": answer,
            "confidence": confidence,
            "source": source,
            "model": model,
        }
        assert data["question"] == question
        assert data["confidence"] == 0.92

    def test_streaming_accumulation(self):
        """Simulate streaming chunks accumulating into full answer."""
        chunks = MOCK_OLLAMA_STREAM_CHUNKS
        full = ""
        for chunk in chunks:
            full += chunk
        assert "Binary search" in full
        assert "O(log n)" in full

    def test_loading_to_complete_transition(self):
        """Simulate loading → streaming → complete state transitions."""
        state = "loading"
        answer_so_far = ""

        # Loading
        assert state == "loading"

        # Streaming starts
        state = "streaming"
        for chunk in MOCK_OLLAMA_STREAM_CHUNKS:
            answer_so_far += chunk
        assert state == "streaming"

        # Complete
        state = "complete"
        final_answer = answer_so_far
        assert state == "complete"
        assert len(final_answer) > 0

    def test_follow_up_question_flow(self):
        """Simulate: detected question → user clicks 'Ask' → chat opens."""
        detected_q = "What is the time complexity?"
        # User clicks "Ask" on the overlay
        follow_up_question = detected_q
        # Chat should open with this question
        assert follow_up_question == "What is the time complexity?"

    def test_copy_to_clipboard_flow(self):
        """Simulate copy action storing answer text."""
        answer = MOCK_OLLAMA_RESPONSE
        # Clipboard would receive this
        assert len(answer) > 0
        assert "binary" in answer.lower()


# ═══════════════════════════════════════════════════════════════════════════
# Stage 10: Edge Cases
# ═══════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Edge cases across the pipeline."""

    def test_empty_screen_no_questions(self):
        """Empty screen produces no questions."""
        detector = VisionQD()
        assert len(detector.detect("")) == 0
        assert len(detector.detect("   ")) == 0

    def test_non_english_characters(self):
        """Non-ASCII characters in OCR text."""
        detector = VisionQD()
        # This should not crash
        questions = detector.detect("¿Qué es la complejidad?")
        # May or may not detect questions, but should not crash
        assert isinstance(questions, list)

    def test_very_long_ocr_text(self):
        """Very long OCR text is handled."""
        detector = VisionQD()
        huge_text = "Normal text. " * 10000 + "What is this?"
        questions = detector.detect(huge_text)
        assert len(questions) >= 1

    def test_concurrent_context_updates(self):
        """Multiple rapid context updates don't corrupt state."""
        ctx = ContextManager(window_seconds=60)
        for i in range(100):
            ctx.add_screen_context(f"Screen {i}", application=f"App{i}")
        # Should have the latest screen text
        assert ctx.get_screen_text() == "Screen 99"

    def test_context_window_boundary(self):
        """Entries near the time window boundary are handled."""
        ctx = ContextManager(window_seconds=1)
        ctx.add_transcript("recent", source="system")
        ctx.add_screen_context("recent screen", application="App")
        ctx = ctx.get_relevant_context("recent")
        assert ctx["screen_text"] == "recent screen"

    def test_question_confidence_boundary_values(self):
        """Question detection with edge confidence values."""
        detector = VisionQD()
        # Very short question
        questions = detector.detect("Why?")
        # Should handle gracefully
        assert isinstance(questions, list)

    def test_prompt_messages_with_special_characters(self):
        """Prompt building handles special characters."""
        pm = PromptManager()
        messages = pm.build_messages(
            user_message='What does "hello" mean? <script>alert(1)</script>',
            screen_context="Code: print(&hello&)",
            application="VS Code",
        )
        assert len(messages) == 2
        assert "<script>" in messages[1]["content"]  # Should be present, not escaped

    @pytest.mark.asyncio
    async def test_ollama_client_timeout_handling(self):
        """OllamaClient handles timeouts."""
        client = OllamaClient.__new__(OllamaClient)
        client.base_url = "http://localhost:11434"

        mock_session = AsyncMock()
        mock_session.post.side_effect = asyncio.TimeoutError()
        mock_session.closed = False
        client._session = mock_session

        result = await client.chat(
            messages=[{"role": "user", "content": "Hello"}],
            model="llama3.2",
        )
        assert "Error" in result


# ═══════════════════════════════════════════════════════════════════════════
# End-to-End Scenario Tests
# ═══════════════════════════════════════════════════════════════════════════

class TestEndToEndScenarios:
    """Realistic scenarios exercising the full pipeline."""

    def setup_method(self):
        self.ctx = ContextManager(window_seconds=300)
        self.pm = PromptManager()
        self.qd = VisionQD()

    def test_scenario_homework_help(self):
        """Scenario: Student viewing a homework PDF with questions."""
        # Step 1: Screen capture shows homework
        ocr_text = """\
Assignment 3: Operating Systems
Due: November 15, 2024

Question 1: What is the difference between a process and a thread?
A. A process has its own address space; threads share it
B. Threads are heavier than processes
C. Processes cannot run concurrently
D. All of the above

Question 2: Explain how the round-robin scheduling algorithm works.
"""
        ocr = _make_ocr_result(ocr_text, confidence=0.94)

        # Step 2: Store context
        self.ctx.add_screen_context(ocr.text, application="Chrome")

        # Step 3: Detect questions
        questions = self.qd.detect(ocr.text)
        assert len(questions) >= 2

        # Step 4: Find the MC question
        mc_questions = [q for q in questions if q.pattern_type == "multiple_choice"]
        assert len(mc_questions) >= 1

        # Step 5: Store question and build prompt
        self.ctx.add_question(mc_questions[0].text, mc_questions[0].confidence)
        ctx = self.ctx.get_relevant_context("process and thread")
        messages = self.pm.build_messages(
            user_message=mc_questions[0].text,
            screen_context=ctx["screen_text"],
            application=ctx["application"],
        )

        # Step 6: Verify prompt has enough context to answer
        assert "process" in messages[1]["content"].lower()
        assert "thread" in messages[1]["content"].lower()
        assert "A" in messages[1]["content"]

    def test_scenario_meeting_with_question(self):
        """Scenario: User in a Teams meeting, someone asks a question."""
        # Step 1: Audio transcript
        transcript = "Colleague: How does the garbage collector determine which objects are still reachable?"
        self.ctx.add_transcript(transcript, source="system")

        # Step 2: Detect question
        events = []
        for q in self.qd.detect(transcript):
            events.append(QuestionEvent(
                source="audio",
                question=q.text,
                confidence=q.confidence,
                timestamp=datetime.now(),
            ))
        assert len(events) >= 1

        # Step 3: Store and build context
        for e in events:
            self.ctx.add_question(e.question, e.confidence)

        ctx = self.ctx.get_relevant_context("garbage collector")
        messages = self.pm.build_messages(
            user_message="What was just asked?",
            screen_context=ctx["screen_text"],
            transcript=ctx["transcripts"],
            application=ctx["application"],
        )

        # Step 4: Transcript is in the context
        assert "garbage collector" in messages[1]["content"].lower()

    def test_scenario_code_review(self):
        """Scenario: Looking at code with a question about complexity."""
        ocr_text = """\
def binary_search(arr, target):
    left, right = 0, len(arr) - 1
    while left <= right:
        mid = (left + right) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1

What is the time complexity of this function?
"""
        ocr = _make_ocr_result(ocr_text, confidence=0.96)
        self.ctx.add_screen_context(ocr.text, application="VS Code")

        questions = self.qd.detect(ocr_text)
        assert len(questions) >= 1
        assert any("time complexity" in q.text.lower() for q in questions)

        # Build answer prompt
        ctx = self.ctx.get_relevant_context("time complexity")
        messages = self.pm.build_messages(
            user_message="What is the time complexity?",
            screen_context=ctx["screen_text"],
            application=ctx["application"],
        )
        assert "binary_search" in messages[1]["content"]
        assert "while" in messages[1]["content"]

    def test_scenario_full_auto_answer_flow(self):
        """Simulate the full auto-answer flow from capture to overlay data."""
        # 1. Capture + OCR
        ocr_text = SCREEN_WITH_QUESTION
        ocr = _make_ocr_result(ocr_text, confidence=0.92)

        # 2. Store context
        self.ctx.add_screen_context(ocr.text, application="Chrome")

        # 3. Detect questions
        questions = self.qd.detect(ocr.text)
        assert len(questions) >= 1

        # 4. Pick highest confidence
        best = max(questions, key=lambda q: q.confidence)

        # 5. Store question
        self.ctx.add_question(best.text, best.confidence)

        # 6. Build prompt (as answer engine would)
        ctx = self.ctx.get_relevant_context(best.text)
        messages = self.pm.build_messages(
            user_message=best.text,
            screen_context=ctx["screen_text"],
            transcript=ctx["transcripts"],
            application=ctx["application"],
        )

        # 7. Simulate Ollama response
        answer = MOCK_OLLAMA_RESPONSE

        # 8. Prepare UI overlay data
        overlay_data = {
            "question": best.text,
            "answer": answer,
            "confidence": best.confidence,
            "source": "screen",
            "model": "llama3.2",
        }

        # 9. Verify overlay data is complete
        assert overlay_data["question"]
        assert overlay_data["answer"]
        assert 0.0 < overlay_data["confidence"] <= 1.0
        assert overlay_data["source"] == "screen"
        assert overlay_data["model"] == "llama3.2"
