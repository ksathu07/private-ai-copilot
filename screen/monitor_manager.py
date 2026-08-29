"""Monitor detection and management."""

import logging

logger = logging.getLogger(__name__)


class MonitorManager:
    """Manages monitor detection and selection."""

    def __init__(self):
        self._monitors: list[dict] = []
        self._refresh()

    def _refresh(self) -> None:
        """Refresh monitor list."""
        try:
            import mss
            sct = mss.mss()
            self._monitors = [
                {
                    "id": i,
                    "name": f"Monitor {i}" if i > 0 else "All Monitors",
                    **m,
                }
                for i, m in enumerate(sct.monitors)
            ]
            sct.close()
        except Exception as e:
            logger.error("Error refreshing monitors: %s", e)

    def get_monitors(self) -> list[dict]:
        """Get all available monitors."""
        return list(self._monitors)

    def get_primary(self) -> dict | None:
        """Get the primary monitor."""
        for m in self._monitors:
            if m["id"] == 1:
                return m
        return self._monitors[0] if self._monitors else None

    def get_monitor_by_id(self, monitor_id: int) -> dict | None:
        """Get a monitor by its ID."""
        for m in self._monitors:
            if m["id"] == monitor_id:
                return m
        return None

    def get_total_count(self) -> int:
        """Get total number of monitors (including 'all')."""
        return len(self._monitors) - 1  # Subtract the "all monitors" entry
