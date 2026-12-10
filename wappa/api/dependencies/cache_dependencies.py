"""
Cache dependency injection for Inbox-dependent API routes.

The State Handler service reads or mutates Inbox- and User-scoped Wappa
state, so it resolves the Inbox Execution Context first. The WhatsApp Template
state service is built in ``whatsapp_dependencies`` on the same helper. The
cache backend and identity resolver come from the started runtime.
"""

from fastapi import Depends

from wappa.api.dependencies.inbox_context import (
    InboxExecutionContext,
    get_inbox_execution_context,
)
from wappa.api.dependencies.runtime import RuntimeCapabilitiesDep
from wappa.api.services.handler_state_service import HandlerStateService
from wappa.core.dispatch.context_builder import RuntimeCapabilities
from wappa.domain.interfaces.cache_factory import ICacheFactory
from wappa.persistence.cache_factory import create_cache_factory


def build_cache_factory(
    capabilities: RuntimeCapabilities,
    context: InboxExecutionContext,
    recipient: str | None = None,
) -> ICacheFactory:
    """Create an Inbox-scoped cache factory for an API route.

    For API routes (unlike webhooks) the user is the message recipient; a
    placeholder is used until the service learns the recipient.
    """
    factory_class = create_cache_factory(capabilities.cache_type)
    return factory_class(
        inbox_id=context.inbox_ref.cache_namespace,
        user_id=recipient or "api-route",
    )


async def get_handler_state_service(
    capabilities: RuntimeCapabilitiesDep,
    context: InboxExecutionContext = Depends(get_inbox_execution_context),
) -> HandlerStateService:
    cache_factory = build_cache_factory(capabilities, context, recipient="handler-api")
    return HandlerStateService(
        cache_factory,
        inbox_ref=context.inbox_ref,
        identity_resolver=capabilities.identity_resolver,
    )
