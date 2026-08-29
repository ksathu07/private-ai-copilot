"""Windows audio device detection and management."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class AudioDevice:
    """Represents an audio device."""
    id: str
    name: str
    is_default: bool = False
    is_input: bool = False  # True = microphone, False = output/speaker


class AudioDeviceManager:
    """Manages Windows audio devices."""

    def __init__(self):
        self._devices: list[AudioDevice] = []
        self._refresh()

    def _refresh(self) -> None:
        """Refresh the list of audio devices."""
        try:
            import sounddevice as sd
            devices = sd.query_devices()
            self._devices = []
            default_input = sd.default.device[0] if sd.default.device else None
            default_output = sd.default.device[1] if sd.default.device else None

            for i, dev in enumerate(devices):
                is_input = dev["max_input_channels"] > 0
                is_output = dev["max_output_channels"] > 0

                if is_input:
                    self._devices.append(AudioDevice(
                        id=str(i),
                        name=dev["name"],
                        is_default=(i == default_input),
                        is_input=True,
                    ))
                if is_output:
                    self._devices.append(AudioDevice(
                        id=str(i),
                        name=dev["name"],
                        is_default=(i == default_output),
                        is_input=False,
                    ))

            logger.info("Found %d audio devices", len(self._devices))
        except ImportError:
            logger.warning("sounddevice not available, audio device detection disabled")
        except Exception as e:
            logger.error("Error enumerating audio devices: %s", e)

    def get_input_devices(self) -> list[AudioDevice]:
        """Get all input (microphone) devices."""
        return [d for d in self._devices if d.is_input]

    def get_output_devices(self) -> list[AudioDevice]:
        """Get all output (speaker) devices."""
        return [d for d in self._devices if not d.is_input]

    def get_default_input(self) -> AudioDevice | None:
        """Get the default input device."""
        devices = [d for d in self._devices if d.is_input and d.is_default]
        return devices[0] if devices else None

    def get_default_output(self) -> AudioDevice | None:
        """Get the default output device."""
        devices = [d for d in self._devices if not d.is_input and d.is_default]
        return devices[0] if devices else None

    def list_all(self) -> list[AudioDevice]:
        """List all audio devices."""
        return list(self._devices)
