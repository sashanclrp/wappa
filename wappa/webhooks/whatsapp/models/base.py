"""
Base models for WhatsApp Business Platform webhooks.

This module contains common Pydantic models used across different WhatsApp
message types, including metadata, contact information, and context models.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WhatsAppMetadata(BaseModel):
    """
    Business phone number metadata from WhatsApp webhooks.

    Present in all webhook payloads to identify the business phone number
    that received or sent the message.
    """

    model_config = ConfigDict(
        extra="allow", str_strip_whitespace=True, validate_assignment=True
    )

    display_phone_number: str = Field(
        ..., description="Business display phone number (formatted for display)"
    )
    phone_number_id: str = Field(
        ..., description="Business phone number ID (WhatsApp internal identifier)"
    )

    @field_validator("display_phone_number")
    @classmethod
    def validate_display_phone_number(cls, v: str) -> str:
        """Validate display phone number format."""
        if not v or len(v) < 10:
            raise ValueError("Display phone number must be at least 10 characters")
        return v

    @field_validator("phone_number_id")
    @classmethod
    def validate_phone_number_id(cls, v: str) -> str:
        """Validate phone number ID format."""
        if not v or not v.isdigit():
            raise ValueError("Phone number ID must be numeric")
        return v


class ContactProfile(BaseModel):
    """
    User profile information from WhatsApp contact.

    Updated for BSUID support (v24.0+):
    - username: Optional WhatsApp username (e.g., @username) if user has enabled usernames
    - country_code: User's country code (subject to change)
    """

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    name: str | None = Field(
        None,
        description="WhatsApp user's display name; omitted in some call webhooks",
    )
    username: str | None = Field(
        None,
        description="WhatsApp username (e.g., @username) if user has enabled username feature",
    )
    country_code: str | None = Field(
        None, description="User's country code (subject to change)"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        """Normalize a blank/whitespace name to None instead of rejecting it.

        Meta sends ``""`` for users whose display name it cannot resolve;
        rejecting it at the boundary fails the whole delivery, while ``None``
        is already supported everywhere downstream.
        """
        if v is None:
            return None
        v = v.strip()
        return v if v else None

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str | None) -> str | None:
        """Validate username format if present."""
        if v is not None:
            v = v.strip()
            if v and not v.startswith("@"):
                # Auto-prefix with @ if not present
                v = f"@{v}"
        return v if v else None


class WhatsAppContact(BaseModel):
    """
    Contact information for WhatsApp users.

    Present in incoming message webhooks to identify the sender.

    Updated for BSUID support (v24.0+):
    - user_id: Business Scoped User ID (BSUID) - stable identifier for the user
    - wa_id: Now optional, may be empty if user has enabled usernames and conditions are met

    The effective_user_id property provides the best available identifier:
    - Returns BSUID (user_id) if available and non-empty
    - Falls back to wa_id (phone number) otherwise
    """

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    wa_id: str = Field(
        default="",
        description="WhatsApp user ID/phone number (may be empty for username-only users)",
    )
    bsuid: str | None = Field(
        None,
        alias="user_id",
        description="Business Scoped User ID (BSUID) - stable identifier from webhook",
    )
    parent_bsuid: str | None = Field(
        None,
        alias="parent_user_id",
        description="Parent BSUID for businesses enrolled in a parent BSUID account",
    )
    profile: ContactProfile | None = Field(
        None,
        description="User profile information. Meta may omit this in some webhooks.",
    )
    identity_key_hash: str | None = Field(
        None, description="Identity key hash (only if identity change check enabled)"
    )

    @property
    def user_id(self) -> str:
        """
        Get the recommended user identifier for caching, storage, and messaging.

        Returns:
            BSUID if available and non-empty, otherwise wa_id (phone number).
            This is the identifier you should use for:
            - Redis/cache keys
            - Database user records
            - Sending messages back to the user
        """
        if self.bsuid and self.bsuid.strip():
            return self.bsuid.strip()
        return self.wa_id

    @property
    def has_bsuid(self) -> bool:
        """Check if this contact has a BSUID set."""
        return bool(self.bsuid and self.bsuid.strip())

    @property
    def has_phone_number(self) -> bool:
        """Check if this contact has a phone number (wa_id) set."""
        return bool(self.wa_id and self.wa_id.strip())

    @property
    def is_username_only(self) -> bool:
        """
        Check if this user is username-only (has BSUID but no phone number visible).

        This happens when:
        - User has enabled usernames AND
        - Business hasn't messaged user's phone in 30 days AND
        - User hasn't added business to contacts
        """
        return self.has_bsuid and not self.has_phone_number


class ReferredProduct(BaseModel):
    """Product catalog reference for message business button context."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    catalog_id: str = Field(..., description="Product catalog ID")
    product_retailer_id: str = Field(..., description="Product retailer ID")

    @field_validator("catalog_id", "product_retailer_id")
    @classmethod
    def validate_ids(cls, v: str) -> str:
        """Validate IDs are not empty."""
        if not v.strip():
            raise ValueError("Product IDs cannot be empty")
        return v.strip()


class MessageContext(BaseModel):
    """
    Context information for WhatsApp messages.

    Used for replies, forwards, and message business button interactions.
    """

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    # For replies and message business buttons
    from_: str | None = Field(
        None, alias="from", description="Original message sender (for replies)"
    )
    from_bsuid: str | None = Field(
        None,
        alias="from_user_id",
        description="Business Scoped User ID (BSUID) of the original sender",
    )
    from_parent_bsuid: str | None = Field(
        None,
        alias="from_parent_user_id",
        description="Parent BSUID of the original sender when enabled",
    )
    id: str | None = Field(
        None, description="ID of the original message being replied to or referenced"
    )

    # For forwarded messages
    forwarded: bool | None = Field(
        None, description="True if forwarded 5 times or less"
    )
    frequently_forwarded: bool | None = Field(
        None, description="True if forwarded more than 5 times"
    )

    # For message business button context
    referred_product: ReferredProduct | None = Field(
        None, description="Product information for message business button"
    )

    @field_validator("id")
    @classmethod
    def validate_message_id(cls, v: str | None) -> str | None:
        """Validate message ID format if present."""
        if v is not None and not v.strip():
            raise ValueError("Message ID cannot be empty string")
        return v


class WhatsAppMessageIdentity(BaseModel):
    """Identity companions Meta adds to every incoming message object."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    from_parent_bsuid: str | None = Field(
        None,
        alias="from_parent_user_id",
        description="Parent BSUID of the sender when enabled",
    )
    group_id: str | None = Field(
        None,
        description="WhatsApp group ID for a message received in a group",
    )


class WelcomeMessage(BaseModel):
    """Welcome message for Click-to-WhatsApp ads."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    text: str = Field(..., description="Ad greeting text")


class WhatsAppReferral(BaseModel):
    """
    Click-to-WhatsApp referral information.

    Present when a user starts a chat from a Click-to-WhatsApp ad
    (``source_type="ad"``) or an organic post (``source_type="post"``). Only
    the source ID and type are always sent; Meta omits the creative fields and
    the greeting when the ad or post has none.
    """

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    source_url: str | None = Field(None, description="Ad or post URL")
    source_id: str = Field(..., description="Ad or post ID")
    source_type: str = Field(
        ...,
        description="Entry point: 'ad' or 'post'; other values pass through",
    )
    body: str | None = Field(None, description="Ad or post primary text")
    headline: str | None = Field(None, description="Ad or post headline")
    media_type: str | None = Field(
        None, description="Creative media type ('image' or 'video')"
    )

    # Media URLs (conditionally present based on media_type)
    image_url: str | None = Field(None, description="Ad image URL (only for image ads)")
    video_url: str | None = Field(None, description="Ad video URL (only for video ads)")
    thumbnail_url: str | None = Field(
        None, description="Ad video thumbnail URL (only for video ads)"
    )

    ctwa_clid: str | None = Field(
        None,
        description=(
            "Click-to-WhatsApp ad click ID; omitted for WhatsApp Status ad placements"
        ),
    )
    welcome_message: WelcomeMessage | None = Field(
        None, description="Ad greeting message, when the ad has one"
    )

    @property
    def is_ad(self) -> bool:
        """Whether the referral came from a paid ad rather than a post."""
        return self.source_type == "ad"

    @field_validator("source_url", "image_url", "video_url", "thumbnail_url")
    @classmethod
    def validate_urls(cls, v: str | None) -> str | None:
        """Validate URL format if present."""
        if v is not None:
            if not v.strip():
                return None
            if not (v.startswith("http://") or v.startswith("https://")):
                raise ValueError("URLs must start with http:// or https://")
        return v

    @field_validator("source_id")
    @classmethod
    def validate_source_id(cls, v: str) -> str:
        """Validate the required ad or post ID is not empty."""
        if not v.strip():
            raise ValueError("Referral source ID cannot be empty")
        return v.strip()

    @field_validator("ctwa_clid")
    @classmethod
    def validate_click_id(cls, v: str | None) -> str | None:
        """Validate the click ID when Meta includes one."""
        if v is None:
            return None
        if not v.strip():
            raise ValueError("Ad click ID cannot be empty")
        return v.strip()


class ConversationOrigin(BaseModel):
    """Conversation origin information for pricing."""

    model_config = ConfigDict(extra="allow")

    type: Literal[
        "authentication",
        "authentication_international",
        "marketing",
        "marketing_lite",
        "referral_conversion",
        "service",
        "utility",
    ] = Field(..., description="Conversation category")


class Conversation(BaseModel):
    """Conversation information for message status."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    id: str = Field(..., description="Conversation ID")
    expiration_timestamp: str | None = Field(
        None, description="Unix timestamp when conversation expires"
    )
    origin: ConversationOrigin = Field(..., description="Conversation origin")

    @field_validator("expiration_timestamp")
    @classmethod
    def validate_timestamp(cls, v: str | None) -> str | None:
        """Validate timestamp format if present."""
        if v is not None and not v.isdigit():
            raise ValueError("Timestamp must be numeric")
        return v


class Pricing(BaseModel):
    """Pricing information for message status."""

    model_config = ConfigDict(extra="allow")

    billable: bool = Field(..., description="Whether message is billable")
    pricing_model: Literal["CBP", "PMP"] = Field(
        ..., description="Pricing model (CBP=conversation-based, PMP=per-message)"
    )
    type: Literal["regular", "free_customer_service", "free_entry_point"] | None = (
        Field(None, description="Pricing type (available from July 1, 2025)")
    )
    subtype: str | None = Field(
        None,
        description=(
            "Pricing subtype. Open string: Meta documents paid_exempt and also "
            "sends the undocumented free_tier (observed live 2026-11-05)."
        ),
    )
    category: Literal[
        "authentication",
        "authentication-international",
        "marketing",
        "marketing_lite",
        "referral_conversion",
        "service",
        "utility",
    ] = Field(..., description="Pricing category")


class ErrorData(BaseModel):
    """Error details for failed messages."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    details: str = Field(..., description="Detailed error description")


class MessageError(BaseModel):
    """Error information for failed messages."""

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    code: int = Field(..., description="Error code")
    error_subcode: int | None = None
    title: str = Field(..., description="Error title")
    message: str = Field(..., description="Error message")
    error_data: ErrorData = Field(..., description="Additional error details")
    href: str | None = Field(None, description="Link to error documentation (optional)")

    @field_validator("href")
    @classmethod
    def validate_href(cls, v: str | None) -> str | None:
        """Validate error documentation URL."""
        if v is not None and not v.startswith("https://"):
            raise ValueError("Error documentation URL must use HTTPS")
        return v
