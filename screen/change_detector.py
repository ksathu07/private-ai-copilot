"""Screen change detection for efficient processing."""

import logging
import numpy as np
from PIL import Image
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ChangeResult:
    """Result of a change detection operation."""
    changed: bool
    change_ratio: float  # 0.0 to 1.0
    significant: bool   # Above threshold


class ChangeDetector:
    """Detects significant changes between screen captures."""

    def __init__(self, threshold: float = 0.05):
        self.threshold = threshold
        self._previous_hash: int | None = None
        self._previous_image: Image.Image | None = None

    def detect(self, image: Image.Image) -> ChangeResult:
        """Detect if the image has changed significantly from the previous one."""
        # Quick hash comparison first
        current_hash = self._compute_hash(image)
        if current_hash == self._previous_hash:
            return ChangeResult(changed=False, change_ratio=0.0, significant=False)

        # Detailed comparison
        change_ratio = self._compare_images(image)
        significant = change_ratio >= self.threshold

        self._previous_hash = current_hash
        self._previous_image = image.copy()

        return ChangeResult(
            changed=bool(change_ratio > 0.001),
            change_ratio=float(change_ratio),
            significant=bool(significant),
        )

    def _compute_hash(self, image: Image.Image) -> int:
        """Compute a quick perceptual hash of the image."""
        small = image.resize((32, 32), Image.Resampling.LANCZOS)
        arr = np.array(small)
        return hash(arr.tobytes())

    def _compare_images(self, image: Image.Image) -> float:
        """Compare current image with previous and return change ratio."""
        if self._previous_image is None:
            return 1.0

        # Resize both to same dimensions for comparison
        size = (64, 64)
        current = np.array(image.resize(size, Image.Resampling.LANCZOS)).astype(float)
        previous = np.array(self._previous_image.resize(size, Image.Resampling.LANCZOS)).astype(float)

        # Mean absolute difference normalized to [0, 1]
        diff = np.abs(current - previous)
        change_ratio = diff.mean() / 255.0

        return change_ratio

    def reset(self) -> None:
        """Reset the detector state."""
        self._previous_hash = None
        self._previous_image = None
