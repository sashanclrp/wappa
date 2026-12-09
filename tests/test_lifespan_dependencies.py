"""Wappa's runtime is the root FastAPI lifespan dependency (ADR-0027).

Host lifespan dependencies that need a Wappa resource start after every
startup hook, stay open through the drain stage, and close before the
release stage.

No ``from __future__ import annotations``: FastAPI must resolve the
annotations of dependencies defined inside a test.
"""

from collections.abc import AsyncIterator, Iterator
from typing import Annotated, Any

import anyio
import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient

from wappa import Scheduling, Wappa, WappaBuilder
from wappa.core.events.event_handler import WappaEventHandler
from wappa.lifespan import (
    DRAIN_STAGE_MIN_PRIORITY,
    MetaApplicationConfigDep,
    OutboundRuntimeDep,
    PostgresSessionManagerDep,
    SchedulingDep,
    WappaAppDep,
    wappa_runtime,
)
from wappa.webhooks import InboundMessageWebhook


class _Handler(WappaEventHandler):
    async def process_message(self, webhook: InboundMessageWebhook) -> None:
        return None


def _wappa(events: list[str]) -> Wappa:
    application = Wappa()
    application.set_event_handler(_Handler())

    async def host_startup(_app: FastAPI) -> None:
        events.append("startup hook")

    async def host_drain(_app: FastAPI) -> None:
        events.append("drain hook")

    async def host_release(_app: FastAPI) -> None:
        events.append("release hook")

    application.add_startup_hook(host_startup, priority=50)
    application.add_shutdown_hook(host_drain, priority=DRAIN_STAGE_MIN_PRIORITY)
    application.add_shutdown_hook(host_release, priority=30)
    return application


def test_host_resource_starts_after_hooks_and_closes_between_drain_and_release() -> (
    None
):
    events: list[str] = []

    async def host_scheduler(scheduling: SchedulingDep) -> AsyncIterator[str]:
        events.append("host resource open")
        assert isinstance(scheduling, Scheduling)
        yield "scheduler"
        events.append("host resource close")

    application = _wappa(events)
    router = APIRouter()

    @router.get("/probe")
    def probe(
        scheduler: Annotated[str, Depends(host_scheduler, scope="lifespan")],
    ) -> dict[str, str]:
        return {"scheduler": scheduler}

    application.add_router(router)
    with TestClient(application.asgi) as client:
        assert client.get("/probe").json() == {"scheduler": "scheduler"}

    assert events == [
        "startup hook",
        "host resource open",
        "drain hook",
        "host resource close",
        "release hook",
    ]


def test_resource_dependencies_hand_routes_the_started_runtime_objects() -> None:
    application = _wappa([])
    router = APIRouter()
    seen: dict[str, Any] = {}

    @router.get("/resources")
    def resources(
        app: WappaAppDep,
        scheduling: SchedulingDep,
        outbound: OutboundRuntimeDep,
        meta: MetaApplicationConfigDep,
    ) -> None:
        seen.update(app=app, scheduling=scheduling, outbound=outbound, meta=meta)

    application.add_router(router)
    app = application.asgi
    with TestClient(app) as client:
        client.get("/resources")

    assert seen["app"] is app
    assert seen["scheduling"] is Scheduling.from_app(app)
    assert seen["outbound"] is app.state.outbound_runtime
    assert seen["meta"] is app.state.meta_application_config


def test_missing_plugin_fails_startup_and_names_the_plugin() -> None:
    application = _wappa([])
    router = APIRouter()

    @router.get("/db")
    def db(manager: PostgresSessionManagerDep) -> None:
        return None

    application.add_router(router)
    with (
        pytest.raises(RuntimeError, match="PostgresDatabasePlugin"),
        TestClient(application.asgi),
    ):
        pass


def test_startup_failure_still_runs_both_shutdown_stages() -> None:
    events: list[str] = []
    application = _wappa(events)

    async def broken(_app: FastAPI) -> None:
        raise ConnectionError("database down")

    application.add_startup_hook(broken, priority=60)
    with pytest.raises(ConnectionError), TestClient(application.asgi):
        pass

    assert events == ["startup hook", "drain hook", "release hook"]


def test_requests_without_a_lifespan_still_reach_routes_without_lifespan_dependencies() -> (
    None
):
    application = _wappa([])
    router = APIRouter()

    @router.get("/plain")
    def plain() -> dict[str, bool]:
        return {"ok": True}

    application.add_router(router)
    client = TestClient(application.asgi)
    assert client.get("/plain").json() == {"ok": True}


def test_overriding_the_runtime_replaces_wappa_startup_in_tests() -> None:
    events: list[str] = []
    application = _wappa(events)
    app = application.asgi

    async def fake_runtime() -> AsyncIterator[FastAPI]:
        yield app

    app.dependency_overrides[wappa_runtime] = fake_runtime
    try:
        with TestClient(app):
            pass
    finally:
        del app.dependency_overrides[wappa_runtime]

    assert events == ["drain hook"]


def test_builder_refuses_a_lifespan_override() -> None:
    builder = WappaBuilder().configure(lifespan=lambda _app: None)
    with pytest.raises(ValueError, match="lifespan dependencies"):
        builder.build()


def test_wappa_runtime_outside_a_wappa_app_fails_with_a_clear_error() -> None:
    def needs_wappa(app: WappaAppDep) -> Iterator[None]:
        yield None

    app = FastAPI(dependencies=[Depends(needs_wappa, scope="lifespan")])
    with pytest.raises(RuntimeError, match="built by Wappa"), TestClient(app):
        pass


def test_entering_the_lifespan_context_directly_runs_the_whole_runtime() -> None:
    """A worker process drives the lifespan without an ASGI server."""
    events: list[str] = []
    app = _wappa(events).asgi

    async def run_worker() -> None:
        async with app.router.lifespan_context(app):
            events.append("worker running")

    anyio.run(run_worker)
    assert events == ["startup hook", "worker running", "drain hook", "release hook"]
