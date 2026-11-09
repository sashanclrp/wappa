# PubSub

PubSub fans out events to subscribers alongside SSE. This path inherits the [SSE and PubSub glossary](../sse/CONTEXT.md) and [architecture](../sse/ARCHITECTURE.md); start with those after this README.

Trace [handlers.py](handlers.py) through the [Redis subscriber](../../persistence/redis/pubsub_subscriber.py) and [PubSub plugin](../plugins/redis_pubsub_plugin.py). Check [SSE context flow](../../../tests/test_sse_context_flow.py) and the affected backend contract when changing event propagation.
