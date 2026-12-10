"""Lifespan dependencies for the runtime parts Wappa's own routes use.

Routes never read ``request.app`` or ``app.state``: they take the started
runtime from these dependencies, which FastAPI resolves once at startup after
every startup hook has run (ADR-0027). A route therefore needs a started
lifespan, as every ASGI server and ``with TestClient(app)`` provide.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends

from wappa.core.dispatch.context_builder import RuntimeCapabilities
from wappa.core.factory.resources import WappaAppDep


def runtime_capabilities(app: WappaAppDep) -> RuntimeCapabilities:
    """The application-level resources every Dispatch Context draws on."""
    return RuntimeCapabilities.from_app(app)


def background_work_tracker(app: WappaAppDep) -> Any:
    """The ``BackgroundWorkTracker`` that ``WappaCorePlugin`` started."""
    tracker = getattr(app.state, "background_work_tracker", None)
    if tracker is None:
        raise RuntimeError(
            "This app has no background_work_tracker: install WappaCorePlugin "
            "(Wappa installs it) to accept webhooks"
        )
    return tracker


RuntimeCapabilitiesDep = Annotated[
    RuntimeCapabilities, Depends(runtime_capabilities, scope="lifespan")
]
BackgroundWorkTrackerDep = Annotated[
    Any, Depends(background_work_tracker, scope="lifespan")
]

__all__ = [
    "BackgroundWorkTrackerDep",
    "RuntimeCapabilitiesDep",
    "background_work_tracker",
    "runtime_capabilities",
]
