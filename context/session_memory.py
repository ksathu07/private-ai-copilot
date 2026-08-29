"""Session memory for managing conversation state."""

import logging
from datetime import datetime
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SessionInfo:
    """Session information."""
    session_id: int
    name: str
    started_at: datetime
    message_count: int = 0


class SessionMemory:
    """Manages the current session's memory."""

    def __init__(self):
        self._current_session_id: int | None = None
        self._session_name: str = "New Session"
        self._started_at: datetime = datetime.now()
        self._message_count: int = 0

    def start_session(self, name: str | None = None, session_id: int | None = None) -> int:
        """Start a new session."""
        self._started_at = datetime.now()
        self._message_count = 0
        self._session_name = name or f"Session {self._started_at.strftime('%Y-%m-%d %H:%M')}"
        if session_id:
            self._current_session_id = session_id
        logger.info("Session started: %s", self._session_name)
        return self._current_session_id or 0

    def record_message(self) -> None:
        """Record that a message was sent."""
        self._message_count += 1

    @property
    def session_id(self) -> int | None:
        return self._current_session_id

    @property
    def name(self) -> str:
        return self._session_name

    @property
    def message_count(self) -> int:
        return self._message_count

    def get_info(self) -> SessionInfo:
        """Get current session info."""
        return SessionInfo(
            session_id=self._current_session_id or 0,
            name=self._session_name,
            started_at=self._started_at,
            message_count=self._message_count,
        )
