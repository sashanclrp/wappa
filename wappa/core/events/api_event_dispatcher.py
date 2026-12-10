"""
API event dispatcher for outgoing message events.

Follows Single Responsibility Principle:
- Only handles dispatching API events to handlers
- Does not handle webhook events (that's WappaEventDispatcher)
"""

from collections.abc import Coroutine
from typing import TYPE_CHECKING, Any

from wappa.core.logging.logger import get_logger
from wappa.core.sse.context import api_identity, sse_event_scope
from wappa.domain.events.api_message_event import APIMessageEvent
from wappa.domain.inbox.identity import InboxRef

if TYPE_CHECKING:
    from fastapi import FastAPI

    from wappa.core.events.event_handler import WappaEventHandler


class APIEventDispatcher:
    """
    Dispatches API message events to the registered event handler.

    One dispatcher belongs to one app: ``Wappa`` builds it with the app, and
    routes receive it through ``APIEventDispatcherDep``. It reads the runtime
    it needs (identity resolver, database sessions, background work tracker)
    from that app, so no caller passes a request.

    The dispatcher creates a context-bound handler clone for each dispatch,
    injecting database session factories when PostgresDatabasePlugin is configured.
    This ensures process_api_message() has access to self.db just like webhook handlers.

    Example:
        # After sending a message via API:
        event = APIMessageEvent(
            message_type="text",
            recipient="1234567890",
            request_payload={...},
            response_success=True,
            message_id="wamid.xxx",
            inbox_id="inbox-123",
            platform="whatsapp",
        )
        dispatcher.submit(event)  # tracked background work
    """

    def __init__(self, event_handler: "WappaEventHandler", app: "FastAPI"):
        """
        Initialize with the event handler and the app it serves.

        Args:
            event_handler: WappaEventHandler instance to dispatch events to
            app: The Wappa app whose started runtime the dispatch uses
        """
        self._event_handler = event_handler
        self._app = app
        self.logger = get_logger(__name__)

    def _state(self, name: str) -> Any:
        return getattr(self._app.state, name, None)

    async def resolve_user_id(
        self, recipient: str, explicit_user_id: str | None, *, inbox_ref: InboxRef
    ) -> str:
        """The canonical ``user_id`` for an ``APIMessageEvent``.

        Precedence: ``explicit_user_id`` > the registered ``IIdentityResolver``
        > the raw ``recipient``.
        """
        if explicit_user_id:
            return explicit_user_id
        resolver = self._state("identity_resolver")
        if resolver is not None:
            resolved: str = await resolver.resolve(recipient, inbox_ref=inbox_ref)
            return resolved
        return recipient

    def submit_work(self, work: Coroutine[Any, Any, Any], *, name: str) -> None:
        """Run ``work`` as tracked background work, or drop it while draining."""
        tracker = self._state("background_work_tracker")
        if tracker is None:
            work.close()
            raise RuntimeError(
                "BackgroundWorkTracker not available — cannot dispatch an API "
                "event outside the started runtime"
            )
        if tracker.is_draining:
            work.close()
            self.logger.warning("API event dispatch skipped: runtime is draining")
            return
        try:
            tracker.track(work, name=name)
        except RuntimeError:
            work.close()
            self.logger.warning("API event dispatch skipped: runtime is draining")

    def submit(
        self, event: APIMessageEvent, *, name: str = "api_event_dispatch"
    ) -> None:
        """Dispatch ``event`` as tracked background work (fire-and-forget)."""
        self.submit_work(self.dispatch(event), name=name)

    async def dispatch(self, event: APIMessageEvent) -> dict:
        """
        Dispatch API message event to handler with full dependency injection.

        Creates a context-bound handler clone with database session factories
        injected (when PostgresDatabasePlugin is configured), ensuring
        process_api_message() has access to self.db.

        Args:
            event: APIMessageEvent with full message context

        Returns:
            Dict with success status and optional error
        """
        try:
            if self._event_handler is None:
                self.logger.warning("No event handler registered for API events")
                return {"success": False, "error": "No handler registered"}

            # Create context-bound handler clone with dependencies injected
            request_handler = self._create_api_request_handler(event)

            # The selected adapter interprets addresses; Host-resolved IDs stay opaque.
            identity = api_identity(event)
            canonical_user_id = identity.user_id
            bsuid, phone = identity.bsuid, identity.phone_number

            async with sse_event_scope(
                inbox_id=event.inbox_id or "unknown",
                user_id=canonical_user_id,
                bsuid=bsuid,
                phone_number=phone,
                platform=event.platform,
                identity=identity,
                tracker=self._state("background_work_tracker"),
            ):
                await request_handler.handle_api_message(event)

            self.logger.debug(
                "API event dispatched: %s to %s (handler: %s, db_available: %s)",
                event.message_type,
                event.recipient,
                request_handler.__class__.__name__,
                request_handler.db is not None,
            )

            return {"success": True}

        except Exception as e:
            self.logger.error("Error dispatching API event: %s", e, exc_info=True)
            return {"success": False, "error": str(e)}

    def _create_api_request_handler(
        self,
        event: APIMessageEvent,
    ) -> "WappaEventHandler":
        """
        Create a context-bound handler clone for API event processing.

        Similar to WebhookController._create_request_handler(), this method
        creates a handler clone with database session factories injected.

        For API events, messenger and cache_factory are set to None since
        API routes have their own messenger dependency injection.

        Args:
            event: APIMessageEvent containing inbox_id and recipient

        Returns:
            Context-bound WappaEventHandler instance
        """
        # The same helper every dispatch path uses supplies ``db`` / ``db_read``.
        from wappa.core.dispatch.context_builder import resolve_database_factories
        from wappa.schemas.core.types import PlatformType

        db, db_read = resolve_database_factories(
            self._state("postgres_session_manager")
        )

        self.logger.debug(
            "API handler context: inbox=%s, db_available=%s",
            event.inbox_id,
            db is not None,
        )

        # Clone handler with context for this API event.
        # Prefer the caller-supplied canonical user_id over recipient so
        # self.user_id inside process_api_message() is the domain identifier
        # for state/cache lookups, not the Meta transport value. Defaults to
        # recipient when the caller did not provide a distinct user_id.
        return self._event_handler.with_context(
            inbox_id=event.inbox_id,
            inbox_ref=InboxRef(
                platform=PlatformType(event.platform), inbox_id=event.inbox_id
            ),
            user_id=event.user_id or event.recipient,
            messenger=None,  # API routes use their own messenger dependency
            cache_factory=None,  # API routes can inject cache if needed
            db=db,
            db_read=db_read,
        )
