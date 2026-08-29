"""Central event bus system for decoupled component communication."""

import asyncio
import logging
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Coroutine
from collections import defaultdict

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Application event types."""
    # Screen events
    SCREEN_CAPTURED = "screen.captured"
    SCREEN_CHANGED = "screen.changed"
    OCR_COMPLETED = "screen.ocr_completed"

    # Audio events
    AUDIO_SYSTEM_BUFFER = "audio.system_buffer"
    AUDIO_MICROPHONE_BUFFER = "audio.microphone_buffer"
    TRANSCRIPT_READY = "audio.transcript_ready"

    # AI events
    AI_REQUEST = "ai.request"
    AI_RESPONSE = "ai.response"
    AI_STREAM_CHUNK = "ai.stream_chunk"
    AI_STREAM_COMPLETE = "ai.stream_complete"
    AI_ERROR = "ai.error"

    # Detection events
    QUESTION_DETECTED = "detection.question_detected"
    RELEVANCE_DETECTED = "detection.relevance"

    # UI events
    UI_OVERLAY_TOGGLE = "ui.overlay_toggle"
    UI_OVERLAY_EXPAND = "ui.overlay_expand"
    UI_MODE_CHANGED = "ui.mode_changed"

    # System events
    APP_STARTUP = "system.startup"
    APP_SHUTDOWN = "system.shutdown"
    PERMISSION_CHANGED = "system.permission_changed"
    SETTINGS_CHANGED = "system.settings_changed"
    OLLAMA_STATUS = "system.ollama_status"


@dataclass
class Event:
    """Base event data."""
    event_type: EventType
    data: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = ""
    priority: int = 0  # Higher = more urgent


# Type alias for event handlers
EventHandler = Callable[["Event"], Coroutine[Any, Any, None] | None]


class EventBus:
    """Central event bus for publishing and subscribing to events."""

    def __init__(self, max_queue_size: int = 100):
        self._handlers: dict[EventType, list[EventHandler]] = defaultdict(list)
        self._wildcard_handlers: list[EventHandler] = []
        self._queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=max_queue_size)
        self._running = False
        self._task: asyncio.Task | None = None

    def subscribe(self, event_type: EventType, handler: EventHandler) -> None:
        """Subscribe to an event type."""
        self._handlers[event_type].append(handler)
        logger.debug("Subscribed to %s: %s", event_type.value, handler.__name__)

    def subscribe_all(self, handler: EventHandler) -> None:
        """Subscribe to all events."""
        self._wildcard_handlers.append(handler)

    def unsubscribe(self, event_type: EventType, handler: EventHandler) -> None:
        """Unsubscribe from an event type."""
        handlers = self._handlers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    async def publish(self, event: Event) -> None:
        """Publish an event to the queue."""
        try:
            self._queue.put_nowait(event)
        except asyncio.QueueFull:
            logger.warning("Event queue full, dropping event: %s", event.event_type.value)

    def publish_sync(self, event: Event) -> None:
        """Publish an event (sync wrapper, safe to call from non-async)."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.ensure_future(self.publish(event))
            else:
                loop.run_until_complete(self.publish(event))
        except RuntimeError:
            # No event loop running, create one
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(self.publish(event))
                loop.close()
            except Exception as e:
                logger.error("Failed to publish event: %s", e)

    async def _process_events(self) -> None:
        """Main event processing loop."""
        while self._running:
            try:
                event = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await self._dispatch(event)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("Error processing event: %s", e)

    async def _dispatch(self, event: Event) -> None:
        """Dispatch an event to all registered handlers."""
        # Type-specific handlers
        for handler in self._handlers.get(event.event_type, []):
            try:
                result = handler(event)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(
                    "Error in handler %s for %s: %s",
                    handler.__name__, event.event_type.value, e
                )

        # Wildcard handlers
        for handler in self._wildcard_handlers:
            try:
                result = handler(event)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(
                    "Error in wildcard handler %s: %s",
                    handler.__name__, e
                )

    async def start(self) -> None:
        """Start the event processing loop."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._process_events())
        logger.info("Event bus started")

    async def stop(self) -> None:
        """Stop the event processing loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Event bus stopped")

    def clear(self) -> None:
        """Clear all subscriptions."""
        self._handlers.clear()
        self._wildcard_handlers.clear()


# Global event bus instance
_event_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    """Get the global event bus singleton."""
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
