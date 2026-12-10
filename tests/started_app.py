"""Serve test apps the way production does: with a started lifespan.

Wappa's routes take the runtime from lifespan dependencies, so a test client
must run the app's lifespan. ``started(app)`` enters it once per app and the
autouse fixture in ``conftest.py`` closes every started client after the test.

``stub_runtime(app)`` is for an app a test builds by hand and whose
``app.state`` the test fills itself: it overrides ``wappa_runtime`` so that
app counts as started without running any Wappa startup hook.
"""

from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from wappa.core.lifecycle import SessionLifecycle
from wappa.lifespan import wappa_runtime

_stack = ExitStack()
_clients: dict[int, TestClient] = {}


def stub_runtime(app: FastAPI) -> FastAPI:
    """Treat a hand-built app, with its test-filled ``app.state``, as started.

    Like ``WappaCorePlugin``, it opens an HTTP session when the test set none,
    and closes it when the lifespan ends.
    """

    async def started_runtime() -> AsyncIterator[FastAPI]:
        opened: httpx.AsyncClient | None = None
        if getattr(app.state, "session_lifecycle", None) is None:
            opened = httpx.AsyncClient()
            app.state.session_lifecycle = SessionLifecycle(opened)
        try:
            yield app
        finally:
            if opened is not None:
                del app.state.session_lifecycle
                await opened.aclose()

    app.dependency_overrides[wappa_runtime] = started_runtime
    return app


def started(app: Any, **kwargs: Any) -> TestClient:
    """The app's client with its lifespan running; one per app per test."""
    client = _clients.get(id(app))
    if client is None:
        client = _stack.enter_context(TestClient(app, **kwargs))
        _clients[id(app)] = client
    return client


def close_started() -> None:
    """Stop every lifespan ``started`` entered (the conftest fixture calls it)."""
    try:
        _stack.close()
    finally:
        _clients.clear()


@asynccontextmanager
async def started_async(
    app: FastAPI, *, base_url: str = "http://testserver"
) -> AsyncIterator[httpx.AsyncClient]:
    """An async client served inside the app's running lifespan.

    ``httpx.ASGITransport`` sends no lifespan events, so this runs the app's
    lifespan and hands its state to every request, as an ASGI server does.
    """
    async with app.router.lifespan_context(app) as maybe_state:
        state = dict(maybe_state or {})

        async def served(scope: Any, receive: Any, send: Any) -> None:
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "state": dict(state)}
            await app(scope, receive, send)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=served), base_url=base_url
        ) as client:
            yield client
