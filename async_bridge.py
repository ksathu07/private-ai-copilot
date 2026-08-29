"""Qt-asyncio bridge for integrating PySide6 event loop with asyncio.

This module provides:
1. AsyncBridge — runs asyncio loop in a background thread, schedules coroutines thread-safely
2. asyncSlot — a decorator that lets you connect async functions as Qt signal slots
3. AsyncTaskManager — manages named async tasks with lifecycle control
4. run_app() — the main entry point that starts both loops together

Architecture:
  Qt main thread:  QApplication.exec() → processes Qt events
  asyncio thread:  event loop processes coroutines (Ollama, etc.)
                   ↕ thread-safe scheduling via run_coroutine_threadsafe
"""

import sys
import asyncio
import logging
import functools
import threading
from typing import Any, Callable, Coroutine, TypeVar, overload
from concurrent.futures import Future as ConcurrentFuture

try:
    from PySide6.QtCore import (
        QObject, QTimer, QThread, Signal, Slot, QMetaObject,
        Q_ARG, Qt, QCoreApplication,
    )
    from PySide6.QtWidgets import QApplication
    HAS_PYSIDE6 = True
except ImportError:
    # Allow importing the module without PySide6 (e.g. for testing pure logic)
    QObject = None  # type: ignore
    QTimer = None   # type: ignore
    QThread = None  # type: ignore
    Signal = None   # type: ignore
    Slot = lambda *a, **kw: (lambda f: f)  # type: ignore
    QMetaObject = None  # type: ignore
    Q_ARG = None    # type: ignore
    Qt = None       # type: ignore
    QCoreApplication = None  # type: ignore
    QApplication = None  # type: ignore
    HAS_PYSIDE6 = False

logger = logging.getLogger(__name__)

T = TypeVar("T")

# ---------------------------------------------------------------------------
# 1.  AsyncBridge — runs asyncio in a background thread
# ---------------------------------------------------------------------------

# Provide a QObject base (or plain object if PySide6 is unavailable)
_QObjectBase = QObject if HAS_PYSIDE6 else object


class AsyncBridge(_QObjectBase):  # type: ignore[misc]
    """Runs asyncio event loop in a background thread.

    Provides thread-safe ``run_coroutine()`` to schedule coroutines from Qt code.
    Results are marshaled back to Qt thread via signals.
    """

    # Emitted when a coroutine completes (coro_id, result_or_exception)
    _coroutine_finished = Signal(int, object) if HAS_PYSIDE6 else None

    def __init__(self, parent=None):
        if HAS_PYSIDE6:
            super().__init__(parent)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._next_coro_id = 0
        self._pending: dict[int, tuple[ConcurrentFuture, Callable | None, Callable | None]] = {}

    # -- lifecycle -----------------------------------------------------------

    def start(self, loop: asyncio.AbstractEventLoop | None = None) -> None:
        """Start the asyncio loop in a background thread."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, args=(loop,), daemon=True)
        self._thread.start()
        # Wait for loop to be ready
        while self._loop is None:
            import time
            time.sleep(0.01)
        logger.info("AsyncBridge started (asyncio loop in background thread)")

    def _run_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        """Run the asyncio event loop."""
        self._loop = loop or asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def stop(self) -> None:
        """Stop the asyncio loop."""
        if self._loop and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        logger.info("AsyncBridge stopped")

    def _schedule_callbacks(self, coro_id: int, result: Any = None, exc: Exception | None = None) -> None:
        """Run callbacks on Qt thread via signal."""
        if coro_id in self._pending:
            future, on_done, on_error = self._pending.pop(coro_id)
            if exc:
                future.set_exception(exc)
                if on_error:
                    on_error(exc)
                else:
                    logger.error("Coroutine error: %s", exc, exc_info=True)
            else:
                future.set_result(result)
                if on_done:
                    on_done(result)

    # -- scheduling coroutines -----------------------------------------------

    def run_coroutine(
        self,
        coro: Coroutine,
        on_done: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> ConcurrentFuture:
        """Schedule a coroutine on the asyncio loop from Qt code (thread-safe).

        Args:
            coro: The coroutine to run.
            on_done: Called with the result on the Qt thread (via signal).
            on_error: Called with the exception on the Qt thread.

        Returns:
            A ``concurrent.futures.Future`` you can cancel.
        """
        if self._loop is None or self._loop.is_closed():
            logger.error("Cannot run coroutine — event loop not running")
            if on_error:
                on_error(RuntimeError("Event loop not running"))
            return None

        import concurrent.futures

        future = concurrent.futures.Future()
        coro_id = self._next_coro_id
        self._next_coro_id += 1
        self._pending[coro_id] = (future, on_done, on_error)

        async def _wrapper():
            try:
                result = await coro
                # Schedule callback on Qt thread
                if HAS_PYSIDE6:
                    QMetaObject.invokeMethod(
                        self, "_schedule_callbacks",
                        Qt.ConnectionType.QueuedConnection,
                        Q_ARG(int, coro_id),
                        Q_ARG(object, result),
                        Q_ARG(object, None)
                    )
                else:
                    self._schedule_callbacks(coro_id, result, None)
            except Exception as exc:
                if HAS_PYSIDE6:
                    QMetaObject.invokeMethod(
                        self, "_schedule_callbacks",
                        Qt.ConnectionType.QueuedConnection,
                        Q_ARG(int, coro_id),
                        Q_ARG(object, None),
                        Q_ARG(object, exc)
                    )
                else:
                    self._schedule_callbacks(coro_id, None, exc)

        # Schedule on asyncio thread
        asyncio.run_coroutine_threadsafe(_wrapper(), self._loop)
        return future


# ---------------------------------------------------------------------------
# 2.  @asyncSlot decorator
# ---------------------------------------------------------------------------

def asyncSlot(*arg_types):
    """Decorator that wraps an async method so Qt can call it as a slot.

    Usage::

        class MyObj(QObject):
            finished = Signal(str)

            @asyncSlot(str)
            async def on_query(self, text: str):
                result = await some_async_thing(text)
                self.finished.emit(result)

    When Qt emits the signal, the coroutine is *scheduled* on the asyncio
    loop rather than awaited synchronously (which would block the UI).
    """

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def sync_wrapper(self, *args, **kwargs):
            # Get the async bridge to schedule the coroutine
            coro = fn(self, *args, **kwargs)
            bridge = getattr(self, "_async_bridge", None)
            if bridge is not None:
                bridge.run_coroutine(coro)
            else:
                # Fallback: schedule on the running loop directly
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.ensure_future(coro, loop=loop)
                else:
                    loop.run_until_complete(coro)

        # Preserve Qt slot metadata so connect() works
        sync_wrapper.__name__ = fn.__name__
        sync_wrapper.__qualname__ = fn.__qualname__
        return sync_wrapper

    return decorator


# ---------------------------------------------------------------------------
# 3.  run_app() — the main entry point
# ---------------------------------------------------------------------------

def run_app(
    setup_fn: Callable[["AsyncBridge", QApplication], Coroutine],
    shutdown_fn: Callable[[], Coroutine] | None = None,
) -> int:
    """Start Qt + asyncio together.

    Args:
        setup_fn: An async function ``(bridge, app) -> None`` that initializes
                  the application (Ollama check, UI show, etc.).
        shutdown_fn: An async function called on clean shutdown.

    Returns:
        Exit code from ``QApplication.exec()``.
    """
    # Create Qt app
    qapp = QApplication.instance() or QApplication(sys.argv)
    qapp.setApplicationName("Private AI Copilot")
    qapp.setApplicationVersion("1.0.0")

    # Create the bridge (starts asyncio loop in background thread)
    bridge = AsyncBridge()
    bridge.start()

    # Schedule the async initialization on the asyncio thread
    import concurrent.futures

    setup_future = concurrent.futures.Future()

    async def _run_setup():
        try:
            await setup_fn(bridge, qapp)
            setup_future.set_result(None)
        except Exception as e:
            logger.error("Setup error: %s", e, exc_info=True)
            setup_future.set_exception(e)

    asyncio.run_coroutine_threadsafe(_run_setup(), bridge._loop)

    # Run Qt event loop (this blocks until quit)
    exit_code = qapp.exec()

    # Clean up asyncio
    try:
        # Wait for setup to complete
        setup_future.result(timeout=5)

        if shutdown_fn:
            shutdown_future = concurrent.futures.Future()
            async def _run_shutdown():
                try:
                    await shutdown_fn()
                    shutdown_future.set_result(None)
                except Exception as e:
                    shutdown_future.set_exception(e)
            asyncio.run_coroutine_threadsafe(_run_shutdown(), bridge._loop)
            shutdown_future.result(timeout=5)

    except Exception as e:
        logger.error("Shutdown error: %s", e)
    finally:
        bridge.stop()

    return exit_code


# ---------------------------------------------------------------------------
# 4.  Convenience: safe async task launcher
# ---------------------------------------------------------------------------

class AsyncTaskManager(_QObjectBase):  # type: ignore[misc]
    """Manages a set of named async tasks with lifecycle control.

    Provides ``launch(name, coro)`` to start a task and ``cancel(name)``
    to stop it. Tasks are automatically cleaned up on ``cleanup()``.
    """

    task_started = Signal(str) if HAS_PYSIDE6 else None
    task_finished = Signal(str, object) if HAS_PYSIDE6 else None  # name, result
    task_error = Signal(str, object) if HAS_PYSIDE6 else None     # name, exception

    def __init__(self, bridge: AsyncBridge, parent=None):
        if HAS_PYSIDE6:
            super().__init__(parent)
        self._bridge = bridge
        self._tasks: dict[str, asyncio.Task] = {}

    def launch(self, name: str, coro: Coroutine) -> None:
        """Launch a named async task."""
        # Cancel existing task with same name
        if name in self._tasks:
            self._tasks[name].cancel()

        async def _wrapped():
            self.task_started.emit(name)
            try:
                result = await coro
                self.task_finished.emit(name, result)
                return result
            except asyncio.CancelledError:
                logger.debug("Task '%s' cancelled", name)
                raise
            except Exception as e:
                self.task_error.emit(name, e)
                logger.error("Task '%s' failed: %s", name, e)

        # Schedule on asyncio thread
        future = asyncio.run_coroutine_threadsafe(_wrapped(), self._bridge._loop)
        self._tasks[name] = future

    def cancel(self, name: str) -> None:
        """Cancel a named task."""
        future = self._tasks.pop(name, None)
        if future and not future.done():
            future.cancel()
            logger.debug("Cancelled task '%s'", name)

    def cancel_all(self) -> None:
        """Cancel all tasks."""
        for name in list(self._tasks):
            self.cancel(name)

    def cleanup(self) -> None:
        """Cancel all tasks and wait briefly."""
        self.cancel_all()
