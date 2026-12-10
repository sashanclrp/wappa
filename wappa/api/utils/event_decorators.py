"""
API event dispatch decorators for route handlers.

Provides decorator-based event dispatch for Wappa API routes, eliminating
repetitive ``dispatch_api_message_event`` calls across route files.

The decorator dispatches API events after successful route execution as
tracked background work, so responses never wait for the handler.

The ``APIEventDispatcher`` comes from ``APIEventDispatcherDep`` and carries
the started runtime (identity resolver, database sessions, work tracker):
no route passes its ``Request`` for event dispatch.
"""

import logging
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar, cast

from wappa.core.events.api_event_dispatcher import APIEventDispatcher
from wappa.core.logging.context import require_inbox_context
from wappa.domain.events.api_message_event import APIMessageEvent
from wappa.domain.inbox.identity import InboxRef
from wappa.domain.results import MessageResult
from wappa.messaging.classification import classify_outbound_payload
from wappa.schemas.core.types import PlatformType

logger = logging.getLogger(__name__)

P = ParamSpec("P")
T = TypeVar("T")


def dispatch_message_event(
    message_type: str | None = None,
    *,
    dispatcher_param: str = "api_dispatcher",
    request_param: str = "request",
    result_extractor: Callable[[Any], MessageResult] | None = None,
) -> Callable[[Callable[P, Awaitable[T]]], Callable[P, Awaitable[T]]]:
    """
    Decorator that dispatches API message events after route handler execution.

    Extracts the dispatcher, request payload, and recipient from the route
    handler's parameters and result, then fires an API event asynchronously.

    Args:
        message_type: Type of message for the event (e.g., "text", "image", "button").
            Omit it — the default — and the label is classified from the route's
            validated request payload, so a route cannot drift from what it
            actually sends. Pass one only for a payload Wappa does not classify.
        dispatcher_param: Name of the dispatcher parameter in the route function
        request_param: Name of the Pydantic request model containing recipient and payload
        result_extractor: Optional function to extract MessageResult from return value

    Returns:
        Decorated async function that dispatches events after execution

    Example:
        @router.post("/send-text")
        @dispatch_message_event()
        async def send_text_message(
            request: BasicTextMessage,
            api_dispatcher: APIEventDispatcherDep,
            messenger: IMessenger = Depends(get_inbox_messenger),
        ) -> MessageResult:
            return await messenger.send_text(...)
    """

    def decorator(func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            # Execute the original route handler
            result = await func(*args, **kwargs)

            dispatcher = cast(
                APIEventDispatcher | None,
                kwargs.get(dispatcher_param),
            )
            if dispatcher is None:
                return result

            # Extract Pydantic request model from kwargs (for payload/recipient)
            request_obj = kwargs.get(request_param)
            if request_obj is None:
                return result

            # Extract MessageResult (either directly or via extractor)
            message_result: MessageResult
            if result_extractor is not None:
                message_result = result_extractor(result)
            elif isinstance(result, MessageResult):
                message_result = result
            else:
                return result

            # Extract payload and recipient from Pydantic request model
            request_payload: dict = (
                request_obj.model_dump() if hasattr(request_obj, "model_dump") else {}
            )
            recipient: str = getattr(request_obj, "recipient", "")
            inbox_id = require_inbox_context()
            user_id = await dispatcher.resolve_user_id(
                recipient,
                getattr(request_obj, "user_id", None),
                inbox_ref=InboxRef(
                    platform=PlatformType(message_result.platform), inbox_id=inbox_id
                ),
            )

            event = APIMessageEvent(
                message_type=message_type
                or classify_outbound_payload(request_obj).message_type,
                message_id=message_result.message_id,
                recipient=recipient,
                user_id=user_id,
                request_payload=request_payload,
                response_success=message_result.success,
                identity_evidence=message_result.model_copy(
                    update={"inbox_id": inbox_id}
                )
                .identity()
                .model_copy(update={"user_id": user_id})
                if message_result.recipient
                else None,
                response_error=message_result.error,
                meta_response=getattr(message_result, "raw_response", None),
                inbox_id=inbox_id,
                # The Platform that actually sent (``/api/{platform}``);
                # ``use_enum_values`` stores it as the enum value.
                platform=PlatformType(message_result.platform).value,
            )
            dispatcher.submit(event)
            return result

        return wrapper

    return decorator


def fire_api_event(
    dispatcher: APIEventDispatcher | None,
    message_type: str,
    result: MessageResult,
    request_payload: dict,
    recipient: str,
    user_id: str | None = None,
) -> None:
    """
    Fire API event in background without awaiting.

    Alternative to the decorator for cases where more control is needed.
    This is a synchronous function that schedules tracked background work.

    Args:
        dispatcher: API event dispatcher (skips if None)
        message_type: Type of message for the event
        result: MessageResult from the messenger operation
        request_payload: Original API request payload
        recipient: Recipient phone number
        user_id: Canonical User id; resolved from ``recipient`` when omitted

    The event's Platform is ``result.platform``, the Platform that sent.
    """
    if dispatcher is None:
        return

    inbox_id = require_inbox_context()

    async def _build_and_dispatch() -> None:
        resolved_user_id = await dispatcher.resolve_user_id(
            recipient,
            user_id,
            inbox_ref=InboxRef(
                platform=PlatformType(result.platform), inbox_id=inbox_id
            ),
        )
        event = APIMessageEvent(
            message_type=message_type,
            message_id=result.message_id,
            recipient=recipient,
            user_id=resolved_user_id,
            request_payload=request_payload,
            response_success=result.success,
            identity_evidence=result.model_copy(update={"inbox_id": inbox_id})
            .identity()
            .model_copy(update={"user_id": resolved_user_id})
            if result.recipient
            else None,
            response_error=result.error,
            meta_response=getattr(result, "raw_response", None),
            inbox_id=inbox_id,
            platform=PlatformType(result.platform).value,
        )
        await dispatcher.dispatch(event)

    dispatcher.submit_work(_build_and_dispatch(), name="fire_api_event")
