"""Typed lifespan dependencies for the resources a started Wappa runtime holds.

Each resource dependency depends on ``wappa_runtime``, so it resolves after
every startup hook has run, and fails startup with a ``RuntimeError`` naming
the missing plugin when the app does not install the resource. Use them in a
route, or as a sub-dependency of a Host lifespan dependency:

    def payments(db: PostgresSessionManagerDep) -> Iterator[Payments]:
        with Payments.open(db) as client:
            yield client
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, FastAPI

from ...database.session_manager.manager import PostgresSessionManager
from ...messaging.outbound_runtime import OutboundRuntime
from ...persistence.redis.redis_manager import RedisManager
from ..config.meta_application import MetaApplicationConfig
from ..events.api_event_dispatcher import APIEventDispatcher
from ..scheduling import Scheduling
from ..sse.event_hub import SSEHub
from .inbox_assembly import InboxRuntimeConfiguration
from .runtime_lifespan import wappa_runtime

WappaAppDep = Annotated[FastAPI, Depends(wappa_runtime, scope="lifespan")]
"""The started app: every startup hook has run."""


def _require(app: FastAPI, attribute: str, installer: str) -> Any:
    value = getattr(app.state, attribute, None)
    if value is None:
        raise RuntimeError(
            f"This app has no {attribute}: install {installer} to use it as a "
            "lifespan dependency"
        )
    return value


def scheduling(app: WappaAppDep) -> Scheduling:
    """The app's ``Scheduling`` dispatcher (needs an event handler)."""
    return Scheduling.from_app(app)


def outbound_runtime(app: WappaAppDep) -> OutboundRuntime:
    """The app's ``OutboundRuntime`` for sends outside a dispatch."""
    return OutboundRuntime.from_app(app)


def postgres_session_manager(app: WappaAppDep) -> PostgresSessionManager:
    """The ``PostgresSessionManager`` that ``PostgresDatabasePlugin`` opened."""
    manager: PostgresSessionManager = _require(
        app, "postgres_session_manager", "PostgresDatabasePlugin"
    )
    return manager


def redis_manager(app: WappaAppDep) -> type[RedisManager]:
    """The ``RedisManager`` whose pools ``RedisPlugin`` opened."""
    manager: type[RedisManager] = _require(app, "redis_manager", "RedisPlugin")
    return manager


def sse_event_hub(app: WappaAppDep) -> SSEHub:
    """The ``SSEHub`` that ``SSEEventsPlugin`` publishes to."""
    hub: SSEHub = _require(app, "sse_event_hub", "SSEEventsPlugin")
    return hub


def meta_application_config(app: WappaAppDep) -> MetaApplicationConfig:
    """The app's resolved Meta Application Configuration."""
    config: MetaApplicationConfig = _require(
        app, "meta_application_config", "a Meta Application Configuration"
    )
    return config


def inbox_runtime(app: WappaAppDep) -> InboxRuntimeConfiguration:
    """The Inbox runtime: routing mode, directory, credential service."""
    runtime: InboxRuntimeConfiguration = _require(
        app, "inbox_runtime", "Wappa or WappaBuilder (it assembles the Inbox runtime)"
    )
    return runtime


def api_event_dispatcher(app: WappaAppDep) -> APIEventDispatcher | None:
    """The app's ``APIEventDispatcher``, or ``None`` with no event handler."""
    dispatcher = getattr(app.state, "api_event_dispatcher", None)
    return dispatcher if isinstance(dispatcher, APIEventDispatcher) else None


SchedulingDep = Annotated[Scheduling, Depends(scheduling, scope="lifespan")]
OutboundRuntimeDep = Annotated[
    OutboundRuntime, Depends(outbound_runtime, scope="lifespan")
]
PostgresSessionManagerDep = Annotated[
    PostgresSessionManager, Depends(postgres_session_manager, scope="lifespan")
]
RedisManagerDep = Annotated[
    type[RedisManager], Depends(redis_manager, scope="lifespan")
]
SSEEventHubDep = Annotated[SSEHub, Depends(sse_event_hub, scope="lifespan")]
MetaApplicationConfigDep = Annotated[
    MetaApplicationConfig, Depends(meta_application_config, scope="lifespan")
]
InboxRuntimeDep = Annotated[
    InboxRuntimeConfiguration, Depends(inbox_runtime, scope="lifespan")
]
APIEventDispatcherDep = Annotated[
    APIEventDispatcher | None, Depends(api_event_dispatcher, scope="lifespan")
]
