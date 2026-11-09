# Host frontends

[Usage guide index](README.md) · [Event streams](event-streams.md)

The Host owns its browser UI, durable conversation history and user authorization. Wappa supplies messaging operations, optional HTTP routes and live event feeds. An embedded Host may expose its own authenticated routes; select the Wappa [HTTP route profile](../public-contract.md#http-route-composition) deliberately rather than mounting a second write API accidentally.

## Browser integration

Use the [SSE guide](event-streams.md) for live updates and fetch durable Host state on initial load and reconnection. Scope requests and subscriptions to an authorized Inbox Reference. A stream filter alone grants no permission. Reconcile duplicate or uncertain events against Host state instead of treating a live notification feed as the history database.

A separately deployed UI can call the Host API directly. Configure [CORS and authentication](plugins.md#http-middleware) for the actual origins. For multiple Wappa replicas, supply a broker-backed SSE hub when subscribers need events from every process.

## Historical Reflex exploration

The 2026-03-07 WappaFlex exploration considered three Host integration shapes: mount Wappa into a Reflex app, keep a separate browser UI connected to Wappa, or build a Redis bridge into the UI framework's state. No implementation or live compatibility result was recorded. These are design options, not supported Wappa adapters.

The proposed bridge would consume inbound/status/API events, persist Host conversation state, publish notifications and update connected browsers. The unresolved checks were lifecycle delegation, route collisions, subscriber cleanup, concurrency and isolation, duplicate handling, ordering, reconnect recovery and large-history rendering. A bridge adds another event-delivery step and must preserve identity and authorization across it.

Before adopting such an integration, verify the selected UI framework's current public APIs and test those conditions in the Host repository. Old unmeasured latency and line-count estimates, private framework API examples and obsolete Wappa registration calls are omitted. Any future implementation plan belongs to the Host's backlog; Wappa gains no UI or RBAC domain from this exploration. The original analysis remains available in git history with `git log -- .claude/.docs/WappaFlex.md`.
