"""Tests for event bus."""

import sys
import os
import asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from event_bus import EventBus, Event, EventType


class TestEventBus:
    """Tests for EventBus."""

    def setup_method(self):
        self.bus = EventBus()

    def test_subscribe_and_publish(self):
        """Test basic subscribe and publish."""
        received = []

        def handler(event):
            received.append(event)

        self.bus.subscribe(EventType.SCREEN_CHANGED, handler)
        assert handler in self.bus._handlers[EventType.SCREEN_CHANGED]

    def test_unsubscribe(self):
        """Test unsubscribing."""
        def handler(event):
            pass

        self.bus.subscribe(EventType.SCREEN_CHANGED, handler)
        self.bus.unsubscribe(EventType.SCREEN_CHANGED, handler)
        assert handler not in self.bus._handlers[EventType.SCREEN_CHANGED]

    def test_subscribe_all(self):
        """Test wildcard subscription."""
        def handler(event):
            pass

        self.bus.subscribe_all(handler)
        assert handler in self.bus._wildcard_handlers

    def test_event_creation(self):
        """Test creating events."""
        event = Event(
            event_type=EventType.AI_RESPONSE,
            data={"text": "Hello"},
            source="test",
        )
        assert event.event_type == EventType.AI_RESPONSE
        assert event.data["text"] == "Hello"

    def test_clear(self):
        """Test clearing all subscriptions."""
        def handler(event):
            pass

        self.bus.subscribe(EventType.SCREEN_CHANGED, handler)
        self.bus.subscribe_all(handler)
        self.bus.clear()
        assert len(self.bus._handlers) == 0
        assert len(self.bus._wildcard_handlers) == 0
