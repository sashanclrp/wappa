"""Wappa's runtime is the root FastAPI lifespan dependency (ADR-0027).

Host lifespan dependencies that need a Wappa resource start after every
startup hook, stay open through the drain stage, and close before the
release stage.

No ``from __future__ import annotations``: FastAPI must resolve the
annotations of dependencies defined inside a test.
"""

import re
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Annotated, Any

import anyio
import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.exceptions import DependencyScopeError
from fastapi.testclient import TestClient
from started_app import stub_runtime

import wappa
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


_payments_opened: list[str] = []


async def _payments(app: WappaAppDep) -> AsyncIterator[str]:
    _payments_opened.append("payments")
    yield "client"


PaymentsDep = Annotated[str, Depends(_payments, scope="lifespan")]


def _needs_wappa(app: WappaAppDep) -> Iterator[None]:
    yield None


NeedsWappa = Annotated[None, Depends(_needs_wappa, scope="lifespan")]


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


def test_a_lifespan_alias_in_a_router_dependencies_list_opens_once() -> None:
    """FastAPI 0.167: the alias carries its scope into ``dependencies=[...]``."""
    _payments_opened.clear()
    application = _wappa([])
    router = APIRouter(prefix="/payments", dependencies=[PaymentsDep])

    @router.get("/guarded")
    def guarded() -> dict[str, bool]:
        return {"ok": True}

    @router.get("/client")
    def client_value(client: PaymentsDep) -> dict[str, str]:
        return {"client": client}

    application.add_router(router)
    with TestClient(application.asgi) as client:
        assert client.get("/payments/guarded").json() == {"ok": True}
        assert client.get("/payments/client").json() == {"client": "client"}
        assert client.get("/payments/client").json() == {"client": "client"}

    assert _payments_opened == ["payments"]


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

    # The test fills app.state itself; stub_runtime opens the HTTP session.
    stub_runtime(app)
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
    app = FastAPI(dependencies=[NeedsWappa])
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


# ── Wappa's own routes take the runtime from lifespan dependencies (0.35.1) ──


def test_wappa_routes_need_a_started_lifespan() -> None:
    """No fallback: a route served without the lifespan is refused."""
    app = _wappa([]).asgi
    client = TestClient(app)  # deliberately not entered

    refused = client.get("/health")
    assert refused.status_code == 500
    assert refused.json()["error_class"] == DependencyScopeError.__name__

    with TestClient(app) as started_client:
        assert started_client.get("/health").status_code == 200


def test_the_request_path_never_reads_app_state() -> None:
    """Routes, controllers and route dependencies use lifespan dependencies.

    ``wappa/api/dependencies/runtime.py`` is the one place that turns the
    started app into lifespan dependencies, so it alone may read ``app.state``.
    """
    root = Path(wappa.__file__).parent
    allowed = {root / "api" / "dependencies" / "runtime.py"}
    offenders = [
        f"{path.relative_to(root)}:{number}"
        for path in sorted((root / "api").rglob("*.py"))
        if path not in allowed
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if re.search(r"request\.app\b|\bapp\.state\b", line.split("#")[0])
        and not line.strip().startswith(('"', "'"))
        and "``" not in line
    ]

    assert offenders == []
