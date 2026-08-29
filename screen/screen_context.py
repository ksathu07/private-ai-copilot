"""Screen context manager that combines capture, OCR, and change detection."""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class ScreenContext:
    """Combined screen context information."""
    ocr_text: str = ""
    application_name: str = ""
    window_title: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    has_questions: bool = False
    detected_questions: list[str] = field(default_factory=list)
    image_base64: str = ""
    change_significant: bool = False


class ScreenContextManager:
    """Manages and maintains screen context state."""

    def __init__(self, window_seconds: int = 120):
        self.window_seconds = window_seconds
        self._current_context: ScreenContext | None = None
        self._context_history: list[ScreenContext] = []

    def update(self, context: ScreenContext) -> None:
        """Update with new screen context."""
        self._current_context = context
        self._context_history.append(context)
        self._trim_history()

    def get_current(self) -> ScreenContext | None:
        """Get current screen context."""
        return self._current_context

    def get_recent(self, seconds: int | None = None) -> list[ScreenContext]:
        """Get recent screen contexts within the time window."""
        seconds = seconds or self.window_seconds
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(seconds=seconds)
        return [c for c in self._context_history if c.timestamp >= cutoff]

    def get_context_for_query(self, query: str) -> ScreenContext | None:
        """Get the most relevant screen context for a query."""
        if not self._context_history:
            return None

        # For now, return the most recent context
        # In later milestones, this can use relevance ranking
        return self._context_history[-1]

    def clear(self) -> None:
        """Clear all context."""
        self._current_context = None
        self._context_history.clear()

    def _trim_history(self) -> None:
        """Remove old contexts beyond the window."""
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(seconds=self.window_seconds * 2)
        self._context_history = [
            c for c in self._context_history if c.timestamp >= cutoff
        ]
