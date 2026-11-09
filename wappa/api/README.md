# HTTP API

The optional HTTP API selects an Inbox and exposes messaging routes. Read the inherited [shared glossary](../../CONTEXT.md), then [ARCHITECTURE.md](ARCHITECTURE.md) for route composition and the change chain.

Start with [messaging_router.py](routes/messaging_router.py), follow the relevant [route](routes/) and [Inbox dependency](dependencies/inbox_context.py), then check [route composition](../../tests/test_outbound_route_composition.py) and [messaging API](../../tests/test_platform_messaging_api.py). Read [messaging](../messaging/README.md) when the route changes a Messenger operation.
