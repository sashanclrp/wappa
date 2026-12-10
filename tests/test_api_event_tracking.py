"""Regression tests: API event dispatch submits through BackgroundWorkTracker.

The ``APIEventDispatcher`` reads the tracker from the app it was built for,
so no route passes its ``Request`` to dispatch an API event.
"""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from wappa.core.events.api_event_dispatcher import APIEventDispatcher
from wappa.core.lifecycle import BackgroundWorkTracker
from wappa.core.logging.context import clear_request_context, set_request_context
from wappa.domain.results import MessageResult
from wappa.schemas.core.types import PlatformType


@pytest.fixture(autouse=True)
def _inbox_context():
    set_request_context(inbox_id="inbox-test")
    yield
    clear_request_context()


def _dispatcher(tracker: BackgroundWorkTracker | None) -> APIEventDispatcher:
    state = SimpleNamespace()
    if tracker is not None:
        state.background_work_tracker = tracker
    app: Any = SimpleNamespace(state=state)
    dispatcher = APIEventDispatcher(MagicMock(), app)
    dispatcher.dispatch = AsyncMock(return_value={"success": True})  # type: ignore[method-assign]
    return dispatcher


def _dummy_result() -> MessageResult:
    return MessageResult(
        platform=PlatformType.WHATSAPP,
        success=True,
        message_id="wamid.test123",
        error=None,
    )


class TestDispatchApiMessageEvent:
    @pytest.mark.asyncio
    async def test_uses_tracker(self):
        from wappa.api.dependencies.event_dependencies import (
            dispatch_api_message_event,
        )

        tracker = BackgroundWorkTracker()
        dispatcher = _dispatcher(tracker)

        await dispatch_api_message_event(
            dispatcher=dispatcher,
            message_type="text",
            result=_dummy_result(),
            request_payload={"body": "hi"},
            recipient="5511999999999",
        )

        await tracker.drain(timeout=2.0)
        dispatcher.dispatch.assert_called_once()  # type: ignore[attr-defined]

    @pytest.mark.asyncio
    async def test_raises_without_tracker(self):
        from wappa.api.dependencies.event_dependencies import (
            dispatch_api_message_event,
        )

        with pytest.raises(RuntimeError, match="BackgroundWorkTracker not available"):
            await dispatch_api_message_event(
                dispatcher=_dispatcher(None),
                message_type="text",
                result=_dummy_result(),
                request_payload={},
                recipient="5511999999999",
            )

    @pytest.mark.asyncio
    async def test_skips_during_drain(self):
        from wappa.api.dependencies.event_dependencies import (
            dispatch_api_message_event,
        )

        tracker = BackgroundWorkTracker()
        tracker.begin_drain()

        await dispatch_api_message_event(
            dispatcher=_dispatcher(tracker),
            message_type="text",
            result=_dummy_result(),
            request_payload={},
            recipient="5511999999999",
        )
        assert tracker.active_count == 0


class TestFireApiEvent:
    @pytest.mark.asyncio
    async def test_uses_tracker(self):
        from wappa.api.utils.event_decorators import fire_api_event

        tracker = BackgroundWorkTracker()
        dispatcher = _dispatcher(tracker)

        fire_api_event(
            dispatcher=dispatcher,
            message_type="text",
            result=_dummy_result(),
            request_payload={"body": "hi"},
            recipient="5511999999999",
        )

        assert tracker.active_count == 1
        await tracker.drain(timeout=2.0)
        dispatcher.dispatch.assert_called_once()  # type: ignore[attr-defined]

    def test_raises_without_tracker(self):
        from wappa.api.utils.event_decorators import fire_api_event

        with pytest.raises(RuntimeError, match="BackgroundWorkTracker not available"):
            fire_api_event(
                dispatcher=_dispatcher(None),
                message_type="text",
                result=_dummy_result(),
                request_payload={},
                recipient="5511999999999",
            )

    def test_skips_during_drain(self):
        from wappa.api.utils.event_decorators import fire_api_event

        tracker = BackgroundWorkTracker()
        tracker.begin_drain()

        fire_api_event(
            dispatcher=_dispatcher(tracker),
            message_type="text",
            result=_dummy_result(),
            request_payload={},
            recipient="5511999999999",
        )
        assert tracker.active_count == 0


class TestDispatchMessageEventDecorator:
    @pytest.mark.asyncio
    async def test_decorator_uses_tracker(self):
        from wappa.api.utils.event_decorators import dispatch_message_event

        tracker = BackgroundWorkTracker()
        dispatcher = _dispatcher(tracker)

        pydantic_model = MagicMock()
        pydantic_model.model_dump.return_value = {"body": "hi"}
        pydantic_model.recipient = "5511999999999"
        pydantic_model.user_id = None

        @dispatch_message_event("text")
        async def handler(request=None, api_dispatcher=None) -> MessageResult:
            return _dummy_result()

        await handler(request=pydantic_model, api_dispatcher=dispatcher)
        await tracker.drain(timeout=2.0)
        dispatcher.dispatch.assert_called_once()  # type: ignore[attr-defined]

    @pytest.mark.asyncio
    async def test_decorator_raises_without_tracker(self):
        from wappa.api.utils.event_decorators import dispatch_message_event

        pydantic_model = MagicMock()
        pydantic_model.model_dump.return_value = {}
        pydantic_model.recipient = "5511999999999"
        pydantic_model.user_id = None

        @dispatch_message_event("text")
        async def handler(request=None, api_dispatcher=None) -> MessageResult:
            return _dummy_result()

        with pytest.raises(RuntimeError, match="BackgroundWorkTracker not available"):
            await handler(request=pydantic_model, api_dispatcher=_dispatcher(None))
