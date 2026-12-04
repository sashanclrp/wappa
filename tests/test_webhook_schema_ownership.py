from __future__ import annotations

import importlib
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import BaseModel

from wappa.core.events.field_registry import FieldHandlerRegistry
from wappa.core.inbound.errors import ProcessorError
from wappa.platforms import BUILTIN_FIELDS
from wappa.schemas.core.types import MessageType, PlatformType
from wappa.webhooks.core.base_message import BaseMessage, BaseMessageContext
from wappa.webhooks.core.webhook_interfaces import (
    CustomWebhook,
    EntryPointKind,
    ErrorWebhook,
    InboundMessageWebhook,
    InboxBase,
    StatusWebhook,
    SystemWebhook,
    UserBase,
)
from wappa.webhooks.whatsapp.message_types.text import WhatsAppTextMessage
from wappa.webhooks.whatsapp.models import base as whatsapp_base_models
from wappa.webhooks.whatsapp.models.base import WhatsAppReferral
from wappa.webhooks.whatsapp.processor import WhatsAppWebhookProcessor

# The routed Inbox the runtime passes to translate().
INBOX_ID = "routed-inbox"


def _metadata() -> dict[str, str]:
    return {
        "display_phone_number": "573232821994",
        "phone_number_id": "508386009032748",
    }


def _payload(field: str, value: dict[str, Any]) -> dict[str, Any]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "535497026314662",
                "changes": [{"field": field, "value": value}],
            }
        ],
    }


def test_schemas_package_exposes_only_shared_primitives() -> None:
    assert importlib.import_module("wappa.schemas.core.types")
    assert importlib.import_module("wappa.schemas.core.recipient")

    removed_modules = [
        "wappa.schemas.factory",
        "wappa.schemas.core.base_message",
        "wappa.schemas.core.base_status",
        "wappa.schemas.core.base_webhook",
        "wappa.schemas.whatsapp.base_models",
        "wappa.schemas.whatsapp.webhook_container",
        "wappa.schemas.whatsapp.status_models",
        "wappa.schemas.whatsapp.message_types.text",
        "wappa.schemas.whatsapp.message_types.interactive",
    ]

    for module_name in removed_modules:
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module(module_name)


@pytest.mark.asyncio
async def test_whatsapp_message_payload_parses_to_pydantic_universal_model() -> None:
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "messages",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "contacts": [
                    {
                        "profile": {
                            "name": "Sasha Nicolai Canal",
                            "username": "sashanicolai",
                        },
                        "user_id": "CO.2186878922080769",
                        "parent_user_id": "CO.ENT.2186878922080769",
                    }
                ],
                "messages": [
                    {
                        "from": "573168227670",
                        "from_user_id": "CO.2186878922080769",
                        "from_parent_user_id": "CO.ENT.2186878922080769",
                        "group_id": "120363001234567890@g.us",
                        "context": {
                            "from": "573168227670",
                            "from_user_id": "CO.1057044516887193",
                            "from_parent_user_id": "CO.ENT.1057044516887193",
                            "id": "wamid.original-message-001",
                        },
                        "id": "wamid.test-message-001",
                        "timestamp": "1776696189",
                        "text": {"body": "Hola"},
                        "type": "text",
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )

    assert isinstance(webhook, InboundMessageWebhook)
    assert isinstance(webhook, BaseModel)
    assert webhook.user.user_id == "CO.2186878922080769"
    assert webhook.user.phone_number == ""
    assert webhook.user.parent_bsuid == "CO.ENT.2186878922080769"
    assert webhook.user.username == "@sashanicolai"
    assert webhook.message.message_type == MessageType.TEXT
    assert webhook.message.from_parent_bsuid == "CO.ENT.2186878922080769"
    assert webhook.message.group_id == "120363001234567890@g.us"
    assert webhook.message.conversation_id == "120363001234567890@g.us"
    assert webhook.message.conversation_type.value == "group"
    assert webhook.message.context is not None
    assert webhook.message.context.from_bsuid == "CO.1057044516887193"
    assert webhook.message.context.from_parent_bsuid == "CO.ENT.1057044516887193"


@pytest.mark.asyncio
async def test_whatsapp_status_ad_referral_accepts_missing_click_id() -> None:
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "messages",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "contacts": [
                    {
                        "profile": {"name": "Sasha Nicolai Canal"},
                        "wa_id": "573168227670",
                    }
                ],
                "messages": [
                    {
                        "from": "573168227670",
                        "id": "wamid.status-ad-message-001",
                        "timestamp": "1776696189",
                        "text": {"body": "Hola"},
                        "type": "text",
                        "referral": {
                            "source_url": "https://facebook.com/status-ad",
                            "source_id": "status-ad-123",
                            "source_type": "ad",
                            "body": "Reserva una clase",
                            "headline": "LifePro",
                            "media_type": "image",
                            "image_url": "https://example.com/status-ad.jpg",
                            "welcome_message": {"text": "Hola"},
                        },
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )

    assert isinstance(webhook, InboundMessageWebhook)
    assert isinstance(webhook.message, WhatsAppTextMessage)
    assert webhook.message.referral is not None
    assert webhook.message.referral.ctwa_clid is None
    assert webhook.message.get_ad_context() == ("status-ad-123", None)
    assert webhook.entry_referral is not None
    assert webhook.entry_referral.click_id is None


_POST_REFERRAL = {
    "source_url": "https://www.facebook.com/organic-post",
    "source_id": "post-123",
    "source_type": "post",
    "body": "Nueva colección",
    "headline": "Clorox",
    "media_type": "image",
    "image_url": "https://example.com/post.jpg",
}

_REFERRAL_MESSAGE_BODIES: dict[str, dict[str, Any]] = {
    "text": {"text": {"body": "Hola"}},
    "image": {
        "image": {"id": "1234567890123", "mime_type": "image/jpeg", "sha256": "abc"}
    },
    "location": {"location": {"latitude": 4.6, "longitude": -74.1}},
    "sticker": {
        "sticker": {
            "id": "9876543210987",
            "mime_type": "image/webp",
            "sha256": "abc",
            "animated": False,
        }
    },
}


async def _translate_referral_message(
    message_type: str, referral: dict[str, Any]
) -> InboundMessageWebhook:
    webhook = await WhatsAppWebhookProcessor().translate(
        _payload(
            "messages",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "contacts": [{"profile": {"name": "Ana"}, "wa_id": "573168227670"}],
                "messages": [
                    {
                        "from": "573168227670",
                        "id": f"wamid.referral-{message_type}-001",
                        "timestamp": "1776696189",
                        "type": message_type,
                        **_REFERRAL_MESSAGE_BODIES[message_type],
                        "referral": referral,
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )
    assert isinstance(webhook, InboundMessageWebhook)
    return webhook


@pytest.mark.asyncio
@pytest.mark.parametrize("message_type", sorted(_REFERRAL_MESSAGE_BODIES))
async def test_whatsapp_post_referral_without_greeting_reaches_host_as_post(
    message_type: str,
) -> None:
    webhook = await _translate_referral_message(message_type, _POST_REFERRAL)

    referral = webhook.message.referral  # type: ignore[attr-defined]  # WhatsApp message types carry referral
    assert isinstance(referral, WhatsAppReferral)
    assert referral.source_type == "post"
    assert referral.welcome_message is None
    assert not referral.is_ad
    assert webhook.message.get_ad_context() == (None, None)  # type: ignore[attr-defined]  # WhatsApp message types carry ad context
    assert webhook.entry_referral is not None
    assert webhook.entry_referral.kind is EntryPointKind.POST
    assert webhook.entry_referral.post_id == "post-123"
    assert webhook.entry_referral.ad_id is None
    assert webhook.entry_referral.welcome_message_text is None


@pytest.mark.asyncio
async def test_whatsapp_ad_referral_without_greeting_keeps_ad_context() -> None:
    referral = {**_POST_REFERRAL, "source_type": "ad", "source_id": "ad-123"}
    referral["ctwa_clid"] = "click-1"

    webhook = await _translate_referral_message("text", referral)

    assert isinstance(webhook.message, WhatsAppTextMessage)
    assert webhook.message.is_ad_message
    assert webhook.message.get_ad_context() == ("ad-123", "click-1")
    assert webhook.entry_referral is not None
    assert webhook.entry_referral.kind is EntryPointKind.AD
    assert webhook.entry_referral.welcome_message_text is None


@pytest.mark.asyncio
async def test_whatsapp_referral_with_only_source_id_and_type_is_accepted() -> None:
    webhook = await _translate_referral_message(
        "text", {"source_id": "post-9", "source_type": "post"}
    )

    assert webhook.entry_referral is not None
    assert webhook.entry_referral.kind is EntryPointKind.POST
    assert webhook.entry_referral.post_id == "post-9"
    assert webhook.entry_referral.headline is None


def test_whatsapp_referral_schema_has_no_ad_only_name() -> None:
    assert not hasattr(whatsapp_base_models, "AdReferral")


@pytest.mark.asyncio
async def test_whatsapp_unknown_context_field_is_reported_as_meta_schema_drift(
    caplog: pytest.LogCaptureFixture,
) -> None:
    processor = WhatsAppWebhookProcessor()
    payload = _payload(
        "messages",
        {
            "messaging_product": "whatsapp",
            "metadata": _metadata(),
            "contacts": [
                {
                    "profile": {"name": "Sasha Nicolai Canal"},
                    "wa_id": "573168227670",
                    "user_id": "CO.2186878922080769",
                }
            ],
            "messages": [
                {
                    "from": "573168227670",
                    "from_user_id": "CO.2186878922080769",
                    "context": {
                        "from": "573168227670",
                        "future_meta_identifier": "future-value",
                        "id": "wamid.original-message-001",
                    },
                    "id": "wamid.test-message-001",
                    "timestamp": "1776696189",
                    "text": {"body": "Hola"},
                    "type": "text",
                }
            ],
        },
    )

    with caplog.at_level("WARNING"), pytest.raises(ProcessorError):
        await processor.translate(payload, inbox_id=INBOX_ID)

    # Strict mode (set in conftest) turns Meta drift into an error; the drift
    # line names the field path and never the value.
    assert "META_SCHEMA_DRIFT" in caplog.text
    assert "future_meta_identifier" in caplog.text
    assert "future-value" not in caplog.text


@pytest.mark.asyncio
async def test_whatsapp_status_payload_parses_to_pydantic_universal_model() -> None:
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "messages",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "contacts": [
                    {
                        "profile": {
                            "name": "Sasha Nicolai Canal",
                            "username": "sashanicolai",
                        },
                        "user_id": "CO.2186878922080769",
                        "parent_user_id": "CO.ENT.2186878922080769",
                    }
                ],
                "statuses": [
                    {
                        "id": "wamid.test-status-001",
                        "status": "delivered",
                        "timestamp": "1776696189",
                        "recipient_user_id": "CO.2186878922080769",
                        "recipient_parent_user_id": "CO.ENT.2186878922080769",
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )

    assert isinstance(webhook, StatusWebhook)
    assert isinstance(webhook, BaseModel)
    assert webhook.user_id == "CO.2186878922080769"
    assert webhook.recipient_phone_id == ""
    assert webhook.recipient_parent_bsuid == "CO.ENT.2186878922080769"
    assert webhook.user is not None
    assert webhook.user.username == "@sashanicolai"
    assert webhook.user.parent_bsuid == "CO.ENT.2186878922080769"


@pytest.mark.asyncio
async def test_whatsapp_group_status_exposes_participant_bsuid() -> None:
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "messages",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "statuses": [
                    {
                        "id": "wamid.test-group-status-001",
                        "status": "read",
                        "timestamp": "1776696189",
                        "recipient_id": "120363001234567890@g.us",
                        "recipient_type": "group",
                        "recipient_participant_user_id": "CO.2186878922080769",
                        "recipient_participant_parent_user_id": (
                            "CO.ENT.2186878922080769"
                        ),
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )

    assert isinstance(webhook, StatusWebhook)
    assert webhook.recipient_type == "group"
    assert webhook.user_id == "CO.2186878922080769"
    assert webhook.recipient_participant_bsuid == "CO.2186878922080769"
    assert webhook.recipient_participant_parent_bsuid == "CO.ENT.2186878922080769"


@pytest.mark.asyncio
async def test_whatsapp_error_payload_parses_to_pydantic_universal_model() -> None:
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "messages",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "errors": [
                    {
                        "code": 131000,
                        "title": "Temporary service issue",
                        "message": "The platform could not process the webhook.",
                        "error_data": {"details": "Retry later."},
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )

    assert isinstance(webhook, ErrorWebhook)
    assert isinstance(webhook, BaseModel)
    assert webhook.get_primary_error().error_code == 131000


@pytest.mark.asyncio
async def test_whatsapp_system_payload_parses_to_pydantic_universal_model() -> None:
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "user_preferences",
            {
                "messaging_product": "whatsapp",
                "metadata": _metadata(),
                "user_preferences": [
                    {
                        "wa_id": "573168227670",
                        "user_id": "CO.2186878922080769",
                        "detail": "User opted in to marketing messages.",
                        "category": "marketing_messages",
                        "value": "opt-in",
                        "timestamp": 1776696189,
                    }
                ],
            },
        ),
        inbox_id=INBOX_ID,
    )

    assert isinstance(webhook, SystemWebhook)
    assert isinstance(webhook, BaseModel)
    assert webhook.event_detail.user_id == "CO.2186878922080769"


@pytest.mark.asyncio
async def test_whatsapp_custom_field_payload_parses_to_pydantic_universal_model() -> (
    None
):
    class TemplateStatusUpdate(BaseModel):
        event: str
        message_template_id: str

    async def handler(webhook: CustomWebhook) -> None:
        assert webhook.field_name == "message_template_status_update"

    registry = FieldHandlerRegistry(BUILTIN_FIELDS)
    registry.register(
        "message_template_status_update",
        parser=TemplateStatusUpdate,
        handler=handler,
        platform=PlatformType.WHATSAPP,
    )

    processor = WhatsAppWebhookProcessor(registry)
    webhook = await processor.translate(
        _payload(
            "message_template_status_update",
            {
                "event": "APPROVED",
                "message_template_id": "template-123",
            },
        ),
        inbox_id="508386009032748",
    )

    assert isinstance(webhook, CustomWebhook)
    assert isinstance(webhook, BaseModel)
    assert isinstance(webhook.parsed, TemplateStatusUpdate)


class FakePlatformTextMessage(BaseMessage):
    id: str
    sender: str
    sent_at: int
    text: str
    conversation: str

    @property
    def platform(self) -> PlatformType:
        return PlatformType.TELEGRAM

    @property
    def message_type(self) -> MessageType:
        return MessageType.TEXT

    @property
    def message_id(self) -> str:
        return self.id

    @property
    def sender_id(self) -> str:
        return self.sender

    @property
    def timestamp(self) -> int:
        return self.sent_at

    @property
    def conversation_id(self) -> str:
        return self.conversation

    def has_context(self) -> bool:
        return False

    def get_context(self) -> BaseMessageContext | None:
        return None

    def to_universal_dict(self) -> dict[str, str | int | bool | None | dict | list]:
        return {
            "id": self.message_id,
            "type": self.message_type.value,
            "sender": self.sender_id,
            "text": self.text,
        }

    def get_platform_data(self) -> dict[str, Any]:
        return {"source": "fake-platform"}

    @classmethod
    def from_platform_data(
        cls, data: dict[str, Any], **kwargs: Any
    ) -> FakePlatformTextMessage:
        return cls(
            id=data["event_id"],
            sender=data["chat"]["user_id"],
            sent_at=data["timestamp"],
            text=data["body"]["text"],
            conversation=data["chat"]["id"],
        )


def test_future_platform_payload_can_map_to_same_universal_model_shape() -> None:
    payload: dict[str, Any] = {
        "event_id": "future-event-001",
        "bot_id": "telegram-bot-123",
        "account_id": "telegram-account-456",
        "chat": {"id": "chat-789", "user_id": "telegram-user-001"},
        "timestamp": 1776696189,
        "body": {"text": "Hola desde otro platform"},
    }
    chat = payload["chat"]
    body = payload["body"]
    assert isinstance(chat, dict)
    assert isinstance(body, dict)

    universal = InboundMessageWebhook(
        inbox=InboxBase(
            inbox_id=str(payload["bot_id"]),
            display_address="@wappa_bot",
            platform_account_id=str(payload["account_id"]),
        ),
        user=UserBase(phone_number="", username=str(chat["user_id"])),
        message=FakePlatformTextMessage.from_platform_data(payload),
        timestamp=datetime.fromtimestamp(int(payload["timestamp"]), tz=UTC),
        platform=PlatformType.TELEGRAM,
        webhook_id=str(payload["event_id"]),
    )

    assert isinstance(universal, BaseModel)
    assert universal.platform == PlatformType.TELEGRAM
    assert universal.message.message_type == MessageType.TEXT
    assert universal.get_message_text() == ""
    assert universal.inbox.inbox_id == "telegram-bot-123"


@pytest.mark.asyncio
async def test_whatsapp_account_offboarded_parses_to_inbox_connection_webhook() -> None:
    """Coexistence account_offboarded → SystemWebhook (WABA-scoped, no user)."""
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "account_offboarded",
            {
                "waba_id": "2068060904064070",
                "reason": "USER_INITIATED",
                "timestamp": 1655913600,
            },
        ),
        inbox_id=INBOX_ID,
    )

    from wappa.webhooks import InboxConnectionState, InboxConnectionWebhook

    assert isinstance(webhook, InboxConnectionWebhook)
    assert webhook.state is InboxConnectionState.DISCONNECTED
    assert webhook.account_id == "2068060904064070"
    assert webhook.reason == "USER_INITIATED"
    # Account event has no user context.


@pytest.mark.asyncio
async def test_whatsapp_account_reconnected_parses_to_inbox_connection_webhook() -> (
    None
):
    """Coexistence account_reconnected → SystemWebhook with phone_number_id."""
    processor = WhatsAppWebhookProcessor()
    webhook = await processor.translate(
        _payload(
            "account_reconnected",
            {
                "waba_id": "2068060904064070",
                "phone_number_id": "123456789012345",
                "timestamp": 1655914000,
            },
        ),
        inbox_id=INBOX_ID,
    )

    from wappa.webhooks import InboxConnectionState, InboxConnectionWebhook

    assert isinstance(webhook, InboxConnectionWebhook)
    assert webhook.state is InboxConnectionState.RECONNECTED
    assert webhook.account_id == "2068060904064070"


@pytest.mark.asyncio
async def test_account_event_value_is_strictly_validated() -> None:
    """A malformed account payload (missing required waba_id) is rejected.

    Account events route through the strict ``AccountWebhookValue`` model, so a
    missing required field surfaces as a validation error at parse time rather
    than slipping through a permissive container.
    """
    processor = WhatsAppWebhookProcessor()
    with pytest.raises(ProcessorError):
        await processor.translate(
            _payload(
                "account_offboarded",
                {"reason": "USER_INITIATED", "timestamp": 1655913600},
            ),
            inbox_id=INBOX_ID,
        )
