"""Run a built app's startup and shutdown hooks as FastAPI lifespan dependencies.

Wappa's runtime is the root lifespan dependency, ``wappa_runtime``. It starts
every startup hook before any Host lifespan dependency resolves, so a Host
dependency can declare that it needs a Wappa resource (``SchedulingDep``,
``PostgresSessionManagerDep``...) and FastAPI orders the two.

Shutdown has two stages around the Host's lifespan dependencies (ADR-0027):

1. **Drain** (shutdown hooks with priority >= ``DRAIN_STAGE_MIN_PRIORITY``)
   runs in the app's ``lifespan=`` context, which FastAPI nests inside the
   lifespan dependencies. It stops new work and drains in-flight handlers
   while every Host resource is still open.
2. **Release** (the remaining hooks) runs when ``wappa_runtime`` closes,
   after every Host lifespan dependency has closed.

A lifespan dependency cannot receive the app, so ``bind_runtime_lifespan``
wraps the app's lifespan context and hands the app to ``wappa_runtime``
through a context variable that is set only while the lifespan starts.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI

from ..logging.logger import get_app_logger
from .lifespan import run_shutdown_hooks, run_startup_hooks

#: Shutdown hooks at or above this priority drain before Host lifespan
#: dependencies close: 90 marks draining, 85 stops cron, 80 stops the expiry
#: listener, 70 drains tracked background work.
DRAIN_STAGE_MIN_PRIORITY = 70

type Hooks = list[tuple[Callable, int]]


class RuntimeHooks:
    """One app's startup and two-stage shutdown, each stage run at most once."""

    def __init__(self, startup_hooks: Hooks, shutdown_hooks: Hooks) -> None:
        self._startup_hooks = startup_hooks
        self._shutdown_hooks = shutdown_hooks
        self._drained = False

    async def start(self, app: FastAPI) -> None:
        self._drained = False
        await run_startup_hooks(self._startup_hooks, app)

    async def drain(self, app: FastAPI) -> None:
        """Run the drain stage once; a later call is a no-op."""
        if self._drained:
            return
        self._drained = True
        await run_shutdown_hooks(
            [h for h in self._shutdown_hooks if h[1] >= DRAIN_STAGE_MIN_PRIORITY],
            app,
        )

    async def release(self, app: FastAPI) -> None:
        """Run the drain stage if startup failed before it, then release."""
        await self.drain(app)
        await run_shutdown_hooks(
            [h for h in self._shutdown_hooks if h[1] < DRAIN_STAGE_MIN_PRIORITY],
            app,
        )


_starting: ContextVar[tuple[FastAPI, RuntimeHooks] | None] = ContextVar(
    "wappa_runtime_starting", default=None
)


async def wappa_runtime() -> AsyncIterator[FastAPI]:
    """Start the Wappa runtime and yield the started app (root lifespan dependency).

    Name it through ``WappaAppDep``, its annotated form, as a parameter or in a
    ``dependencies=[...]`` list. Every Host lifespan dependency that needs a Wappa
    resource depends on it directly or through a resource dependency.
    """
    binding = _starting.get()
    if binding is None:
        raise RuntimeError(
            "wappa_runtime runs only in an app built by Wappa or WappaBuilder"
        )
    app, hooks = binding
    logger = get_app_logger()
    try:
        logger.debug("🚀 Starting Wappa runtime (startup hooks)...")
        await hooks.start(app)
        logger.info("✅ All startup hooks completed successfully")
        yield app
    finally:
        logger.debug("🛑 Releasing Wappa runtime (release-stage shutdown hooks)...")
        await hooks.release(app)
        logger.info("✅ All shutdown hooks completed")


def drain_lifespan(hooks: RuntimeHooks) -> Callable[[FastAPI], Any]:
    """Return the ``lifespan=`` context that runs the drain stage on exit."""

    @asynccontextmanager
    async def drain_on_exit(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            get_app_logger().debug("🛑 Draining Wappa runtime...")
            await hooks.drain(app)

    return drain_on_exit


def bind_runtime_lifespan(app: FastAPI, hooks: RuntimeHooks) -> None:
    """Hand ``app`` to ``wappa_runtime`` while the app's lifespan starts."""
    inner = app.router.lifespan_context

    @asynccontextmanager
    async def bound(asgi_app: Any) -> AsyncIterator[Any]:
        async with AsyncExitStack() as stack:
            token = _starting.set((app, hooks))
            try:
                state = await stack.enter_async_context(inner(asgi_app))
            finally:
                _starting.reset(token)
            yield state

    app.router.lifespan_context = bound
