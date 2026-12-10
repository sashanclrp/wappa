"""Wappa lifespan dependencies: public re-exports.

Canonical import surface for host applications:
    from wappa.lifespan import SchedulingDep, WappaAppDep, wappa_runtime

``wappa_runtime`` is the root lifespan dependency of every app Wappa builds:
it runs the startup hooks before any Host lifespan dependency and releases
the runtime after them. The ``*Dep`` aliases are typed lifespan dependencies
for the resources a started runtime holds.
"""

from wappa.core.factory.resources import (
    APIEventDispatcherDep,
    InboxRuntimeDep,
    MetaApplicationConfigDep,
    OutboundRuntimeDep,
    PostgresSessionManagerDep,
    RedisManagerDep,
    SchedulingDep,
    SSEEventHubDep,
    WappaAppDep,
)
from wappa.core.factory.runtime_lifespan import (
    DRAIN_STAGE_MIN_PRIORITY,
    wappa_runtime,
)

__all__ = [
    "APIEventDispatcherDep",
    "DRAIN_STAGE_MIN_PRIORITY",
    "InboxRuntimeDep",
    "MetaApplicationConfigDep",
    "OutboundRuntimeDep",
    "PostgresSessionManagerDep",
    "RedisManagerDep",
    "SSEEventHubDep",
    "SchedulingDep",
    "WappaAppDep",
    "wappa_runtime",
]
