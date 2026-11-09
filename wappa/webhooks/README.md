# Webhooks

Webhooks translate Platform callbacks into universal models. Read [CONTEXT.md](CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md), including the chain for a message family or event lane. The [shared glossary](../../CONTEXT.md) defines runtime identity.

Trace a change through the shared [base messages](core/base_message/), the Platform's models and processor under [WhatsApp](whatsapp/) or [Instagram](instagram/), and the [event dispatcher](../core/events/event_dispatcher.py) when adding a lane. Check [schema ownership](../../tests/test_webhook_schema_ownership.py), [unified lanes](../../tests/test_unified_event_lanes.py), and the relevant Platform contract tests.
