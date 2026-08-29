"""Permission manager for first-run experience."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Permissions:
    """Application permissions."""
    screen: bool = False
    system_audio: bool = False
    microphone: bool = False
    local_ai: bool = False


class PermissionManager:
    """Manages application permissions (first-run consent)."""

    def __init__(self):
        self._permissions = Permissions()
        self._first_run = True

    @property
    def permissions(self) -> Permissions:
        return self._permissions

    @property
    def is_first_run(self) -> bool:
        return self._first_run

    def grant(self, permission: str) -> None:
        """Grant a permission."""
        if hasattr(self._permissions, permission):
            setattr(self._permissions, permission, True)
            logger.info("Permission granted: %s", permission)

    def revoke(self, permission: str) -> None:
        """Revoke a permission."""
        if hasattr(self._permissions, permission):
            setattr(self._permissions, permission, False)
            logger.info("Permission revoked: %s", permission)

    def is_granted(self, permission: str) -> bool:
        """Check if a permission is granted."""
        return getattr(self._permissions, permission, False)

    def complete_first_run(self) -> None:
        """Mark first run as complete."""
        self._first_run = False

    def get_welcome_data(self) -> dict:
        """Get data for first-run welcome screen."""
        return {
            "title": "Welcome to Private AI Copilot",
            "description": "This application can optionally use:",
            "options": [
                {"key": "screen", "label": "Screen understanding", "default": True},
                {"key": "system_audio", "label": "System audio", "default": False},
                {"key": "microphone", "label": "Microphone", "default": False},
                {"key": "local_ai", "label": "Local AI (Ollama)", "default": True},
            ],
            "privacy_note": "All processing is local by default.",
        }
