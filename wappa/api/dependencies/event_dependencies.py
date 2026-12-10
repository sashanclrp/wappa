"""
API event dispatch for Host routes.

Routes receive the ``APIEventDispatcher`` through ``APIEventDispatcherDep``
(``None`` when the app has no event handler) and dispatch outgoing message
events with ``dispatch_api_message_event``. The dispatcher carries the started
runtime, so ``process_api_message()`` handlers get ``self.db`` without the
route passing its ``Request``.
"""

from typing import TYPE_CHECKING

from wappa.core.events.api_event_dispatcher import APIEventDispatcher
from wappa.core.logging.context import require_inbox_context
from wappa.domain.events.api_message_event import APIMessageEvent
from wappa.domain.inbox.identity import InboxRef
from wappa.schemas.core.types import PlatformType

if TYPE_CHECKING:
    from wappa.domain.results import MessageResult


async def dispatch_api_message_event(
    dispatcher: APIEventDispatcher | None,
    message_type: str,
    result: "MessageResult",
    request_payload: dict,
    recipient: str,
    user_id: str | None = None,
) -> None:
    """
    Fire-and-forget API event dispatch helper.

    Creates an APIMessageEvent from the message result and dispatches it as
    tracked background work without blocking the API response.

    Args:
        dispatcher: APIEventDispatcher or None (skips if None)
        message_type: Type of message (text, image, template, etc.)
        result: MessageResult from the messenger
        request_payload: Original API request payload
        recipient: Recipient phone number
        user_id: Canonical User id; resolved from ``recipient`` when omitted

    The event's Platform is ``result.platform``, the Platform that sent.
    """
    if dispatcher is None:
        return

    inbox_id = require_inbox_context()
    platform = PlatformType(result.platform)
    resolved_user_id = await dispatcher.resolve_user_id(
        recipient,
        user_id,
        inbox_ref=InboxRef(platform=platform, inbox_id=inbox_id),
    )

    event = APIMessageEvent(
        message_type=message_type,
        message_id=result.message_id,
        recipient=recipient,
        user_id=resolved_user_id,
        request_payload=request_payload,
        response_success=result.success,
        response_error=result.error,
        meta_response=getattr(result, "raw_response", None),
        inbox_id=inbox_id,
        platform=platform.value,
    )
    dispatcher.submit(event)
