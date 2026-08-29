"""Tests for screen change detection."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image
from screen.change_detector import ChangeDetector


class TestChangeDetector:
    """Tests for ChangeDetector."""

    def setup_method(self):
        self.detector = ChangeDetector(threshold=0.05)

    def _make_image(self, color=(100, 100, 100), size=(64, 64)):
        """Helper to create a solid color image."""
        return Image.new("RGB", size, color)

    def test_first_image_always_changed(self):
        """First image is always considered changed."""
        img = self._make_image()
        result = self.detector.detect(img)
        assert result.changed is True
        assert result.significant is True

    def test_same_image_no_change(self):
        """Same image should not be detected as changed."""
        img = self._make_image()
        self.detector.detect(img)
        result = self.detector.detect(img)
        assert result.changed is False

    def test_different_image_detected(self):
        """Different image should be detected."""
        img1 = self._make_image((100, 100, 100))
        img2 = self._make_image((200, 200, 200))
        self.detector.detect(img1)
        result = self.detector.detect(img2)
        assert result.changed is True

    def test_reset(self):
        """Reset should clear state."""
        img = self._make_image()
        self.detector.detect(img)
        self.detector.reset()
        # After reset, next detection should show as "changed"
        result = self.detector.detect(img)
        assert result.changed is True
