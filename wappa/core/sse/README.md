# SSE and PubSub

This context streams events and fans them out to subscribers. Read [CONTEXT.md](CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md). The related PubSub implementation has its own [entry point](../pubsub/README.md).

Follow [event_hub.py](event_hub.py) and [handlers.py](handlers.py) to the [SSE plugin](../plugins/sse_events_plugin.py); check [event hub](../../../tests/test_sse_event_hub.py) and [context flow](../../../tests/test_sse_context_flow.py) tests for changes.
