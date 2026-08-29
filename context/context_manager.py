"""Rolling context manager combining screen and audio information."""

import logging
from datetime import datetime, timedelta
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ContextEntry:
    """A single entry in the context window."""
    source: str  # "screen", "transcript", "question"
    content: str
    timestamp: datetime
    metadata: dict = field(default_factory=dict)


class ContextManager:
    """Maintains a rolling context window for AI processing."""

    def __init__(self, window_seconds: int = 120, max_length: int = 4096):
        self.window_seconds = window_seconds
        self.max_length = max_length
        self._entries: list[ContextEntry] = []
        self._screen_text: str = ""
        self._application: str = "unknown"

    def add_transcript(self, text: str, source: str = "system", speaker: str = "other") -> None:
        """Add a transcript entry."""
        self._entries.append(ContextEntry(
            source="transcript",
            content=f"[{source}/{speaker}] {text}",
            timestamp=datetime.now(),
            metadata={"audio_source": source, "speaker": speaker},
        ))
        self._trim()

    def add_screen_context(self, ocr_text: str, application: str = "unknown") -> None:
        """Add screen context."""
        self._screen_text = ocr_text
        self._application = application
        self._entries.append(ContextEntry(
            source="screen",
            content=ocr_text[:500],
            timestamp=datetime.now(),
            metadata={"application": application},
        ))
        self._trim()

    def add_question(self, question: str, confidence: float = 0.5) -> None:
        """Add a detected question."""
        self._entries.append(ContextEntry(
            source="question",
            content=question,
            timestamp=datetime.now(),
            metadata={"confidence": confidence},
        ))

    def get_relevant_context(self, query: str) -> dict:
        """Get context relevant to the given query."""
        recent = self._get_recent_entries()

        transcripts = [e for e in recent if e.source == "transcript"]
        screens = [e for e in recent if e.source == "screen"]
        questions = [e for e in recent if e.source == "question"]

        return {
            "screen_text": self._screen_text,
            "application": self._application,
            "transcripts": "\n".join(e.content for e in transcripts[-10:]),
            "recent_questions": [e.content for e in questions[-5:]],
            "context_entries": len(recent),
        }

    def get_full_transcript(self, seconds: int | None = None) -> str:
        """Get full transcript text for a time window."""
        seconds = seconds or self.window_seconds
        cutoff = datetime.now() - timedelta(seconds=seconds)
        transcripts = [
            e for e in self._entries
            if e.source == "transcript" and e.timestamp >= cutoff
        ]
        return "\n".join(e.content for e in transcripts)

    def get_screen_text(self) -> str:
        """Get current screen text."""
        return self._screen_text

    def get_application(self) -> str:
        """Get current application name."""
        return self._application

    def get_recent_entries(self) -> list[ContextEntry]:
        """Get entries within the time window."""
        return self._get_recent_entries()

    def clear(self) -> None:
        """Clear all context."""
        self._entries.clear()
        self._screen_text = ""
        self._application = "unknown"
        logger.info("Context cleared")

    def _get_recent_entries(self) -> list[ContextEntry]:
        """Get entries within the time window."""
        cutoff = datetime.now() - timedelta(seconds=self.window_seconds)
        return [e for e in self._entries if e.timestamp >= cutoff]

    def _trim(self) -> None:
        """Remove old entries beyond the window."""
        cutoff = datetime.now() - timedelta(seconds=self.window_seconds * 3)
        self._entries = [e for e in self._entries if e.timestamp >= cutoff]
