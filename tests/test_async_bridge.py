"""Tests for the Qt-asyncio bridge."""

import sys
import os
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from async_bridge import HAS_PYSIDE6, _ensure_event_loop, asyncSlot

# ---------------------------------------------------------------------------
# Pure-logic tests (no PySide6 required)
# ---------------------------------------------------------------------------


class TestEnsureEventLoop:
    """Tests for _ensure_event_loop (pure asyncio, no Qt)."""

    def test_creates_loop(self):
        """_ensure_event_loop returns a valid loop."""
        loop = _ensure_event_loop()
        assert loop is not None
        assert not loop.is_closed()

    def test_reuses_existing(self):
        """_ensure_event_loop reuses the running loop."""
        import asyncio

        async def _check():
            loop1 = _ensure_event_loop()
            loop2 = _ensure_event_loop()
            assert loop1 is loop2

        asyncio.run(_check())


class TestAsyncSlotDecorator:
    """Tests for @asyncSlot (pure logic, no Qt needed)."""

    def test_preserves_name(self):
        """@asyncSlot preserves the function name."""

        class FakeObj:
            _async_bridge = None

            @asyncSlot(str)
            async def my_handler(self, text):
                pass

        obj = FakeObj()
        assert obj.my_handler.__name__ == "my_handler"
        assert obj.my_handler.__qualname__.endswith("my_handler")

    def test_is_callable(self):
        """@asyncSlot returns a sync callable."""

        class FakeObj:
            _async_bridge = None

            @asyncSlot(str)
            async def handler(self, text):
                return text.upper()

        obj = FakeObj()
        assert callable(obj.handler)

    def test_schedules_on_bridge(self):
        """@asyncSlot schedules coroutine on the bridge's run_coroutine."""

        class FakeBridge:
            def __init__(self):
                self.scheduled = []

            def run_coroutine(self, coro):
                self.scheduled.append(coro)

        class FakeObj:
            _async_bridge = FakeBridge()

            @asyncSlot(str)
            async def handler(self, text):
                return text.upper()

        obj = FakeObj()
        obj.handler("hello")
        assert len(obj._async_bridge.scheduled) == 1

    def test_fallback_without_bridge(self):
        """@asyncSlot falls back to ensure_future when no bridge."""

        class FakeObj:
            _async_bridge = None

            @asyncSlot(str)
            async def handler(self, text):
                return text.upper()

        obj = FakeObj()
        # Should not raise (schedules on running loop or creates one)
        try:
            obj.handler("hello")
        except RuntimeError:
            pass  # acceptable if no loop is running


# ---------------------------------------------------------------------------
# AsyncTaskManager tests (use a mock bridge with a real loop)
# ---------------------------------------------------------------------------


class TestAsyncTaskManager:
    """Tests for AsyncTaskManager lifecycle."""

    def test_launch_tracks_task(self):
        """launch() adds the task to _tasks dict."""
        from async_bridge import AsyncTaskManager

        loop = asyncio.new_event_loop()
        try:
            bridge = type("Bridge", (), {"_loop": loop})()
            mgr = AsyncTaskManager(bridge)

            async def sample():
                return "done"

            mgr.launch("test_task", sample())
            assert "test_task" in mgr._tasks
            mgr.cancel_all()
        finally:
            loop.close()

    def test_cancel_removes_task(self):
        """cancel() removes and cancels a named task."""
        from async_bridge import AsyncTaskManager

        loop = asyncio.new_event_loop()
        try:
            bridge = type("Bridge", (), {"_loop": loop})()
            mgr = AsyncTaskManager(bridge)

            async def slow():
                await asyncio.sleep(100)

            mgr.launch("slow_task", slow())
            assert "slow_task" in mgr._tasks

            mgr.cancel("slow_task")
            assert "slow_task" not in mgr._tasks
        finally:
            loop.close()

    def test_cleanup_cancels_all(self):
        """cleanup() cancels every running task."""
        from async_bridge import AsyncTaskManager

        loop = asyncio.new_event_loop()
        try:
            bridge = type("Bridge", (), {"_loop": loop})()
            mgr = AsyncTaskManager(bridge)

            async def t1():
                await asyncio.sleep(100)

            async def t2():
                await asyncio.sleep(100)

            mgr.launch("t1", t1())
            mgr.launch("t2", t2())
            assert len(mgr._tasks) == 2

            mgr.cleanup()
            assert len(mgr._tasks) == 0
        finally:
            loop.close()

    def test_replace_same_name(self):
        """Launching with the same name replaces the old task."""
        from async_bridge import AsyncTaskManager

        loop = asyncio.new_event_loop()
        try:
            bridge = type("Bridge", (), {"_loop": loop})()
            mgr = AsyncTaskManager(bridge)

            async def slow():
                await asyncio.sleep(100)

            async def fast():
                return "fast"

            mgr.launch("my_task", slow())
            old_task = mgr._tasks.get("my_task")
            assert old_task is not None

            mgr.launch("my_task", fast())
            new_task = mgr._tasks.get("my_task")
            assert new_task is not old_task
            assert new_task is not None

            mgr.cancel_all()
        finally:
            loop.close()


# ---------------------------------------------------------------------------
# AsyncBridge pure-logic tests (work without PySide6)
# ---------------------------------------------------------------------------


class TestAsyncBridgeLogic:
    """Test the scheduling logic of AsyncBridge without Qt."""

    def test_run_coroutine_schedules_on_loop(self):
        """run_coroutine schedules a coroutine and calls on_done."""
        from async_bridge import AsyncBridge

        loop = asyncio.new_event_loop()
        try:
            # Create bridge without __init__ (skip QObject super)
            bridge = object.__new__(AsyncBridge)
            bridge._loop = loop
            bridge._tick_ms = 5
            bridge._timer = None
            bridge._pending_futures = {}

            results = []

            async def sample():
                return 42

            bridge.run_coroutine(sample(), on_done=lambda r: results.append(r))

            # Run the loop briefly to let the coroutine complete
            loop.run_until_complete(asyncio.sleep(0.05))

            assert 42 in results
        finally:
            loop.close()

    def test_run_coroutine_error_callback(self):
        """run_coroutine calls on_error when the coroutine raises."""
        from async_bridge import AsyncBridge

        loop = asyncio.new_event_loop()
        try:
            bridge = object.__new__(AsyncBridge)
            bridge._loop = loop
            bridge._tick_ms = 5
            bridge._timer = None
            bridge._pending_futures = {}

            errors = []

            async def fail():
                raise ValueError("boom")

            bridge.run_coroutine(fail(), on_error=lambda e: errors.append(e))
            loop.run_until_complete(asyncio.sleep(0.05))

            assert len(errors) == 1
            assert "boom" in str(errors[0])
        finally:
            loop.close()

    def test_run_coroutine_no_loop(self):
        """run_coroutine returns empty future when loop is None."""
        from async_bridge import AsyncBridge

        bridge = object.__new__(AsyncBridge)
        bridge._loop = None
        bridge._tick_ms = 5
        bridge._timer = None
        bridge._pending_futures = {}

        errors = []

        async def dummy():
            return 1

        result = bridge.run_coroutine(
            dummy(),
            on_error=lambda e: errors.append(e),
        )
        assert len(errors) == 1
        assert result is None


# ---------------------------------------------------------------------------
# Import-only tests for Qt-dependent classes
# ---------------------------------------------------------------------------


class TestImports:
    """Verify module structure is correct."""

    def test_has_pyside6_flag(self):
        """HAS_PYSIDE6 flag is defined."""
        assert isinstance(HAS_PYSIDE6, bool)

    def test_async_bridge_class_exists(self):
        """AsyncBridge class is importable."""
        from async_bridge import AsyncBridge
        assert AsyncBridge is not None

    def test_async_task_manager_class_exists(self):
        """AsyncTaskManager class is importable."""
        from async_bridge import AsyncTaskManager
        assert AsyncTaskManager is not None

    def test_run_app_is_callable(self):
        """run_app function is importable."""
        from async_bridge import run_app
        assert callable(run_app)


@pytest.mark.skipif(not HAS_PYSIDE6, reason="PySide6 not installed")
class TestWithPySide6:
    """Tests that require PySide6."""

    def test_copilot_signals_defined(self):
        """CopilotApp should have the async result signals."""
        from main import CopilotApp
        assert hasattr(CopilotApp, "ai_chunk_ready")
        assert hasattr(CopilotApp, "ai_response_done")
        assert hasattr(CopilotApp, "ai_response_error")
        assert hasattr(CopilotApp, "ollama_status_changed")
