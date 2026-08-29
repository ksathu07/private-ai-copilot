"""Rolling transcript buffer for audio transcriptions."""

import logging
from datetime import datetime, timedelta
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class TranscriptEntry:
    """A single transcript entry."""
    timestamp: datetime
    source: str  # "system" or "microphone"
    speaker: str  # "user" or "other"
    text: str
    confidence: float = 1.0
    language: str = "en"


class TranscriptBuffer:
    """Rolling buffer of audio transcriptions."""

    def __init__(self, max_seconds: int = 120):
        self.max_seconds = max_seconds
        self._entries: list[TranscriptEntry] = []

    def add(self, entry: TranscriptEntry) -> None:
        """Add a transcript entry."""
        self._entries.append(entry)
        self._trim()

    def get_recent(self, seconds: int | None = None) -> list[TranscriptEntry]:
        """Get recent entries."""
        seconds = seconds or self.max_seconds
        cutoff = datetime.now() - timedelta(seconds=seconds)
        return [e for e in self._entries if e.timestamp >= cutoff]

    def get_text(self, seconds: int | None = None) -> str:
        """Get concatenated text of recent transcripts."""
        entries = self.get_recent(seconds)
        return "\n".join(
            f"[{e.source}/{e.speaker}] {e.text}" for e in entries
        )

    def get_by_source(self, source: str, seconds: int | None = None) -> list[TranscriptEntry]:
        """Get entries filtered by source."""
        entries = self.get_recent(seconds)
        return [e for e in entries if e.source == source]

    def clear(self) -> None:
        """Clear all entries."""
        self._entries.clear()

    def _trim(self) -> None:
        """Remove old entries."""
        cutoff = datetime.now() - timedelta(seconds=self.max_seconds * 2)
        self._entries = [e for e in self._entries if e.timestamp >= cutoff]

    @property
    def count(self) -> int:
        return len(self._entries)
