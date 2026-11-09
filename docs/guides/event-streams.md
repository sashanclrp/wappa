# Event streams

[Usage guide index](README.md) · [Current SSE contract](../public-contract.md#server-sent-events)

Use SSE for a browser event feed and Redis PubSub for process notifications. Neither is a durable message ledger. The Host owns conversation history, reconciliation and authorization of subscribers.

## Server-sent events

Add `SSEEventsPlugin()` before building the app. It publishes `incoming_message`, `outgoing_api_message`, `outgoing_bot_message`, `status_change` and `webhook_error`. The [constructor](../../wappa/core/plugins/sse_events_plugin.py) exposes per-event publish flags, `queue_size` and optional hub injection. It registers inbound handlers, the API post-process hook and outbound lifecycle middleware against the same hub.

`GET /api/sse/events` streams events; `GET /api/sse/status` reports process-local status. Filters are `platform`, `inbox_id`, `user_id` and comma-separated `event_types`. An Inbox filter requires its Platform. Filters select data; Host authentication must decide which selections the caller may use.

```javascript
const url = new URL("/api/sse/events", window.location.origin);
url.searchParams.set("platform", "whatsapp");
url.searchParams.set("inbox_id", "YOUR_INBOX_ID");
url.searchParams.set("event_types", "incoming_message,status_change");
const source = new EventSource(url.toString());
source.addEventListener("incoming_message", (event) => {
  const envelope = JSON.parse(event.data);
  renderMessage(envelope.payload); // Host-defined rendering
});
// Call source.close() when the view is disposed.
```

For browser authentication, [AuthPlugin](plugins.md#http-middleware) supports SSE query-token promotion when no Authorization header is present. Apply the Host's credential-handling policy to URLs and access logs.

## Envelopes and metadata

Envelopes include `event_id`, `event_type`, `timestamp`, Inbox/User identity evidence, `platform`, `source`, `payload` and `metadata`. Metadata remains present as null when no values are configured. Wappa treats populated metadata as Host-owned opaque context. Identity evidence is Platform-aware; an Instagram ID is not a phone number.

Incoming, status and error payloads serialize their normalized Wappa webhook model, rather than raw Meta JSON. Outgoing API payloads serialize `APIMessageEvent`. Bot-send payloads contain `message_type`, serialized `request` and `result`; read current typed part evidence instead of assuming one provider call per send.

Inside an active event scope, merge Host metadata with:

```python
from wappa.core.sse.context import update_metadata

update_metadata(conversation_id="HOST_CONVERSATION_ID", run_id=None)
```

The [scope implementation](../../wappa/core/sse/context.py) owns when pending inbound publication flushes. Treat publication timing as part of the current implementation, not as a promise that arbitrary metadata added after sending will enrich an earlier event.

## Brokers, slow clients and health

The default hub is process-local. Supply either `event_hub=` or `event_hub_factory=` to share events across replicas through a Host-owned `SSEHub` adapter. The factory runs once per app runtime. Implement the full [public hub contract](../public-contract.md#server-sent-events), including `close_reason`. A remote broker consumer calls `deliver_envelope(envelope)` to retain the event ID and deliver locally; calling `publish()` again would create a new event and may rebroadcast it.

When a subscriber's queue fills, the default hub closes that subscription with `backpressure_gap`. The frontend reconnects and reloads durable Host state. Shutdown also closes streams. Wappa supplies no replay guarantee. `snapshot_metrics()` and `/api/sse/status` report local counts for subscriptions, deliveries, drops and closures; broker-wide metrics belong to the adapter.

For older private-hub integrations, follow the [0.29 migration](../migration/pluggable-sse-hub.md) plus subsequent changes in the [migration index](../migration/README.md).

## Redis PubSub

`Wappa(cache="redis")` supplies Redis pools; add `RedisPubSubPlugin()` for notification publishing. Startup requires initialized Redis. Its constructor flags are `publish_incoming`, `publish_outgoing`, `publish_bot_replies` and `publish_status`. Notifications cover `incoming_message`, `outgoing_message`, `bot_reply` and `status_change`; these names differ from the SSE feed.

Channels use `wappa:notify:{inbox_namespace}:{user_id}:{event_type}`. The Inbox namespace is qualified, such as `whatsapp__15551234567890`, on every Platform. A native ID alone is insufficient.

```bash
redis-cli PSUBSCRIBE 'wappa:notify:whatsapp__YOUR_INBOX_ID:*:incoming_message'
```

`plugin.get_channel_pattern(inbox_namespace, user_id="*", event_type="*")` builds subscription patterns. Use the qualified namespace, not a Host owner identifier. Notification payloads carry bounded message/status facts; inspect the [PubSub implementation](../../wappa/core/pubsub/) when consuming its exact schema. Publish failure is logged without turning the notification feed into a transactional delivery guarantee. Inspect `await plugin.get_health_status(app)` for setup diagnostics.
