"""Question detection coordinator for screen and audio sources."""

import logging
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class QuestionEvent:
    """A detected question event."""
    source: str  # "screen" or "audio"
    question: str
    confidence: float
    timestamp: datetime
    context: dict | None = None


class QuestionDetector:
    """Coordinates question detection from screen and audio."""

    def __init__(self, confidence_threshold: float = 0.7):
        self.confidence_threshold = confidence_threshold
        self._recent_questions: list[QuestionEvent] = []

    def on_screen_text(self, text: str, application: str = "unknown") -> list[QuestionEvent]:
        """Process screen text for questions."""
        from vision.question_detector import QuestionDetector as VisionQD
        detector = VisionQD()
        detected = detector.detect(text)

        events = []
        for d in detected:
            event = QuestionEvent(
                source="screen",
                question=d.text,
                confidence=d.confidence,
                timestamp=datetime.now(),
                context={"application": application, "pattern_type": d.pattern_type},
            )
            events.append(event)
            self._recent_questions.append(event)

        if events:
            logger.info("Detected %d question(s) from screen", len(events))
        return events

    def on_transcript(self, text: str, source: str = "system") -> list[QuestionEvent]:
        """Process transcript text for questions."""
        from vision.question_detector import QuestionDetector as VisionQD
        detector = VisionQD()
        detected = detector.detect(text)

        events = []
        for d in detected:
            event = QuestionEvent(
                source="audio",
                question=d.text,
                confidence=d.confidence,
                timestamp=datetime.now(),
                context={"audio_source": source},
            )
            events.append(event)
            self._recent_questions.append(event)

        if events:
            logger.info("Detected %d question(s) from audio", len(events))
        return events

    def get_recent_questions(self, limit: int = 5) -> list[QuestionEvent]:
        """Get recent detected questions."""
        return self._recent_questions[-limit:]

    def get_high_confidence(self, limit: int = 3) -> list[QuestionEvent]:
        """Get high-confidence questions."""
        return [
            q for q in self._recent_questions
            if q.confidence >= self.confidence_threshold
        ][-limit:]

    def clear(self) -> None:
        """Clear recent questions."""
        self._recent_questions.clear()
