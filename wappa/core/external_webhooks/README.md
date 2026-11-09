# External webhooks

External webhook sources accept Inbox-independent callbacks and route their events. Read the External Webhook Source in the inherited [shared glossary](../../../CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md).

Follow [registry.py](registry.py), [signature.py](signature.py) and [runtime.py](runtime.py) into the [external event dispatcher](../events/external_event_dispatcher.py). Check [registry](../../../tests/test_external_event_registry.py), [runtime](../../../tests/test_external_webhook_runtime.py) and [signature](../../../tests/test_webhook_signature.py) tests as applicable.
