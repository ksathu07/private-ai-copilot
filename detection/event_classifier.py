"""Event classifier for determining event handling priority."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ClassifiedEvent:
    """A classified event with priority and routing info."""
    priority: int  # Higher = more urgent
    should_answer: bool
    should_notify: bool
    reason: str


class EventClassifier:
    """Classifies events to determine how they should be handled."""

    def classify_question(self, confidence: float, source: str) -> ClassifiedEvent:
        """Classify a detected question event."""
        if confidence >= 0.9:
            return ClassifiedEvent(
                priority=10,
                should_answer=True,
                should_notify=True,
                reason="High confidence question detected",
            )
        elif confidence >= 0.7:
            return ClassifiedEvent(
                priority=7,
                should_answer=False,  # Suggest mode
                should_notify=True,
                reason="Medium confidence question detected",
            )
        elif confidence >= 0.5:
            return ClassifiedEvent(
                priority=4,
                should_answer=False,
                should_notify=True,
                reason="Low confidence question detected",
            )
        else:
            return ClassifiedEvent(
                priority=1,
                should_answer=False,
                should_notify=False,
                reason="Very low confidence, ignored",
            )

    def classify_screen_change(self, change_ratio: float) -> ClassifiedEvent:
        """Classify a screen change event."""
        if change_ratio > 0.3:
            return ClassifiedEvent(
                priority=8,
                should_answer=False,
                should_notify=True,
                reason="Significant screen change",
            )
        elif change_ratio > 0.1:
            return ClassifiedEvent(
                priority=4,
                should_answer=False,
                should_notify=False,
                reason="Moderate screen change",
            )
        else:
            return ClassifiedEvent(
                priority=1,
                should_answer=False,
                should_notify=False,
                reason="Minor screen change",
            )
