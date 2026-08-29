"""Privacy manager ensuring local-first data handling."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class PrivacyPolicy:
    """Current privacy policy settings."""
    screen_monitoring: bool = True
    system_audio: bool = False
    microphone: bool = False
    automatic_answers: bool = False
    save_transcripts: bool = False
    save_screenshots: bool = False
    cloud_ai: bool = False
    capture_exclusion: bool = True


class PrivacyManager:
    """Manages privacy controls and data handling."""

    def __init__(self):
        self._policy = PrivacyPolicy()

    @property
    def policy(self) -> PrivacyPolicy:
        return self._policy

    def update(self, **kwargs) -> None:
        """Update privacy settings."""
        for key, value in kwargs.items():
            if hasattr(self._policy, key):
                setattr(self._policy, key, value)
                logger.info("Privacy setting updated: %s = %s", key, value)

    def can_capture_screen(self) -> bool:
        """Check if screen capture is permitted."""
        return self._policy.screen_monitoring

    def can_capture_audio(self) -> bool:
        """Check if system audio capture is permitted."""
        return self._policy.system_audio

    def can_capture_mic(self) -> bool:
        """Check if microphone capture is permitted."""
        return self._policy.microphone

    def should_save(self, data_type: str) -> bool:
        """Check if data of the given type should be saved."""
        if data_type == "transcript":
            return self._policy.save_transcripts
        elif data_type == "screenshot":
            return self._policy.save_screenshots
        return False

    def get_status_display(self) -> dict[str, str]:
        """Get display status for each privacy control."""
        return {
            "Screen Monitoring": "ON" if self._policy.screen_monitoring else "OFF",
            "System Audio": "ON" if self._policy.system_audio else "OFF",
            "Microphone": "ON" if self._policy.microphone else "OFF",
            "Auto Answers": "ON" if self._policy.automatic_answers else "OFF",
            "Save Transcripts": "ON" if self._policy.save_transcripts else "OFF",
            "Save Screenshots": "ON" if self._policy.save_screenshots else "OFF",
            "Cloud AI": "ON" if self._policy.cloud_ai else "OFF",
            "Capture Exclusion": "ON" if self._policy.capture_exclusion else "OFF",
        }
