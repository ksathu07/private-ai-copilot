"""Tests for configuration system."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import Settings, _flatten, _deep_merge


class TestSettings:
    """Tests for Settings."""

    def test_get_set(self):
        """Test getting and setting values."""
        s = Settings({"ai": {"llm_model": "llama3.2"}})
        assert s.get("ai.llm_model") == "llama3.2"
        s.set("ai.llm_model", "phi3")
        assert s.get("ai.llm_model") == "phi3"

    def test_get_with_default(self):
        """Test getting with default."""
        s = Settings({})
        assert s.get("missing.key", "default") == "default"

    def test_section(self):
        """Test getting a section."""
        s = Settings({"ai": {"a": 1, "b": 2}})
        section = s.get_section("ai")
        assert section["a"] == 1
        assert section["b"] == 2

    def test_to_dict(self):
        """Test converting to dict."""
        s = Settings({"a": {"b": 1}})
        d = s.to_dict()
        assert d["a"]["b"] == 1

    def test_update(self):
        """Test updating from dict."""
        s = Settings({"a": 1, "b": 2})
        s.update({"b": 3, "c": 4})
        assert s.get("a") == 1
        assert s.get("b") == 3
        assert s.get("c") == 4

    def test_deep_merge(self):
        """Test deep merge."""
        base = {"a": {"b": 1, "c": 2}, "d": 3}
        override = {"a": {"c": 99, "e": 10}, "f": 6}
        result = _deep_merge(base, override)
        assert result["a"]["b"] == 1
        assert result["a"]["c"] == 99
        assert result["a"]["e"] == 10
        assert result["d"] == 3
        assert result["f"] == 6

    def test_flatten(self):
        """Test flattening nested dict."""
        nested = {"a": {"b": {"c": 1}}}
        flat = _flatten(nested)
        assert flat["a.b.c"] == 1

    def test_item_access(self):
        """Test dict-style access."""
        s = Settings({"ai": {"model": "test"}})
        assert s["ai.model"] == "test"

    def test_contains(self):
        """Test containment check."""
        s = Settings({"ai": {"model": "test"}})
        assert "ai.model" in s
        assert "missing" not in s
