# Plugins Architecture

## Responsibilities

- Define the `WappaPlugin` structural protocol used by all plugins.
- Provide the built-in plugin catalogue that Host Applications compose into a `WappaBuilder`.
- Own the configure → build → startup → shutdown lifecycle for each plugin concern.
- Register middleware, routers, startup hooks, and shutdown hooks with `WappaBuilder` — never directly mutating a live `FastAPI` app.

## Explicit Boundaries

This context does NOT own:
- The `WappaBuilder` build logic or the unified lifespan manager (owned by `wappa/core/factory/`).
- Business event handling logic (owned by `WappaEventHandler` implementations in the Host Application).
- The `AuthStrategy` algorithms themselves (owned by `wappa/core/auth/`).
- Redis pool management (owned by `wappa/persistence/redis/`).
- Database session management (owned by `wappa/database/`).
- SSE routing and client subscription (owned by `wappa/api/routes/sse.py` and `wappa/core/sse/`).

## Module Structure

```
wappa/core/plugins/
├── ARCHITECTURE.md              # this file
├── CONTEXT.md                   # glossary
├── __init__.py                  # re-exports all public plugins
│
│   ── Protocol ──
├── (in factory/) plugin.py      # WappaPlugin structural protocol (configure / startup / shutdown)
│
│   ── Core ──
├── wappa_core_plugin.py         # WappaCorePlugin: logging setup, HTTP client, core middleware
│                                #   (InboxMiddleware, ErrorHandlerMiddleware, RequestLoggingMiddleware),
│                                #   health and WhatsApp routers. Priority 10/90.
│
│   ── Infrastructure ──
├── redis_plugin.py              # RedisPlugin: initialises RedisManager pools, stores
│                                #   redis_manager on app.state. Priority 20.
├── postgres_database_plugin.py  # PostgresDatabasePlugin: async asyncpg engine via
│                                #   PostgresSessionManager, write/read replica support,
│                                #   optional auto table creation. Priority 20.
│
│   ── Infrastructure listeners ──
├── scheduling_plugin.py         # SchedulingPlugin: lifecycle of Wappa's own scheduled-work
│                                #   sources. Redis expiry/recovery (priority 95, requires
│                                #   RedisPlugin) and static crons on fastapi-crons (priority 30).
├── redis_pubsub_plugin.py       # RedisPubSubPlugin: wraps inbound handlers and outbound
│                                #   messenger calls to publish to Redis PubSub channels.
│                                #   Requires RedisPlugin. Priority 25.
├── sse_events_plugin.py         # SSEEventsPlugin: composes an injected SSEHub (default: in-memory), registers SSE router,
│                                #   wraps message/status/error handlers and adds
│                                #   SSELifecycleMiddleware to the messenger pipeline. Priority 24.
│
│   ── HTTP concerns ──
├── cors_plugin.py               # CORSPlugin: thin wrapper around FastAPI CORSMiddleware,
│                                #   configurable origins/methods/credentials. Configure-only.
├── auth_plugin.py               # AuthPlugin: registers AuthMiddleware with a pluggable
│                                #   AuthStrategy; supports exclude-mode and protect-mode.
│                                #   Configure-only (no startup/shutdown work).
├── rate_limit_plugin.py         # RateLimitPlugin: registers local named
│                                #   route-level limiter profiles on app.state.
│                                #   Routes list an alias of rate_limit(profile).
├── custom_middleware_plugin.py  # CustomMiddlewarePlugin: generic wrapper to register any
│                                #   user-provided middleware class. Configure-only.
│
│   ── Integrations ──
└── webhook_plugin.py            # WebhookPlugin: mounts a named External Webhook
                                 #   Source endpoint and delegates accepted work
                                 #   to ExternalWebhookRuntime. Priority 30.
                                 #   Priority 30.
```

## Key Classes and Their Roles

| Class | Role |
|-------|------|
| `WappaPlugin` (protocol) | Structural interface. Plugins satisfy it without inheriting from it. |
| `WappaCorePlugin` | Mandatory first plugin. Sets up authenticated HTTP client + pooled media download client via `SessionLifecycle`, `BackgroundWorkTracker`, logging, core routes, and core middleware stack. Owns three-phase shutdown: drain mark (90) → background drain (70) → resource close (10). |
| `RedisPlugin` | Infra plugin that initialises connection pools before any feature plugin that requires Redis. |
| `PostgresDatabasePlugin` | Infra plugin that creates the async SQLAlchemy engine and injects `db`/`db_read` into handlers. |
| `RedisPubSubPlugin` | Depends on `RedisPlugin`. Decorates handlers and messenger at startup to fan out Redis notifications. |
| `SSEEventsPlugin` | Self-contained real-time streaming composition plugin. It creates its injected `SSEHub` at configure time (default: `SSEEventHub`) so routes, wrappers, middleware, lifecycle, and health share one object. |
| `AuthPlugin` | Stateless configure-only plugin. Delegates all auth logic to `AuthStrategy` + `AuthMiddleware`. |
| `RateLimitPlugin` | Local per-process route limiter. Stores named `RateLimitProfile` policies on `app.state`; route modules name `Annotated[None, Depends(rate_limit(profile_name))]` once and list that alias in `dependencies=[...]`. |
| `WebhookPlugin` | Mounts an ID-less or `{webhook_id}` external callback, admits it synchronously, and submits handler dispatch to `BackgroundWorkTracker`. |
| `SchedulingPlugin` | Owns the lifecycle of the Redis expiry listener and fastapi-crons engine; both reach `process_scheduled_event` through `Scheduling`. Composes sources only: context stays in `DispatchContextBuilder`, and Host schedulers need no plugin. |

`SchedulingPlugin` registers its cron monitoring router shell when crons are declared at configure time, then calls
`include_router(get_cron_router())` on that shell after the scheduler starts.
FastAPI's router tree makes the added routes available under `/crons`, with
their dependencies and OpenAPI metadata intact.

## Plugin Lifecycle

```
WappaBuilder.add_plugin(plugin)
        │
        ▼
plugin.configure(builder)          ← sync; registers middleware, routers, hooks
        │
        ▼
WappaBuilder.build()               ← creates FastAPI app; wappa_runtime is its
        │                            root lifespan dependency (runtime_lifespan.py)
        ▼ (wappa_runtime opens)
startup hooks sorted by priority   ← async; connections opened, state populated
        │
        ▼ (Host lifespan dependencies on Wappa resources open)
        │
        ▼ (serving)
        │
        ▼ (lifespan= exits: Drain Stage)
shutdown hooks ≥ 70, high first    ← mark draining, stop cron/expiry, drain tasks
        │
        ▼ (Host lifespan dependencies close)
        │
        ▼ (wappa_runtime closes: Release Stage)
shutdown hooks < 70, high first    ← connections closed, state cleaned up
```

`wappa/core/factory/runtime_lifespan.py` owns the two stages and the hand-over of the app to `wappa_runtime`; `wappa/core/factory/resources.py` holds the typed resource dependencies (`from wappa.lifespan import ...`). ADR-0027 records why the runtime is a lifespan dependency and why shutdown splits at priority 70.

**Invariant**: `configure()` is always synchronous and runs before the `FastAPI` app exists. Any operation that requires an open connection (Redis ping, DB handshake, task spawning) belongs in a startup hook, not in `configure()`.

## Design Patterns

- **Protocol / structural typing**: `WappaPlugin` is a `typing.Protocol`. No base class, no inheritance tax.
- **Builder pattern**: Plugins express intent by calling `WappaBuilder` methods; the builder owns final assembly order.
- **Priority-based ordering**: Startup hooks run low → high (10 → 90); shutdown hooks run high → low (90 → 10). This guarantees infra teardown happens before core teardown.
- **Messenger middleware pipeline**: Cross-cutting outbound concerns (SSE, PubSub, caching, retry) are registered as `MessengerMiddleware` entries rather than subclassing the messenger. Priority bands: 10 reliability, 30 notifications, 50 cache, 70 lifecycle/SSE, 90 observability.
- **Fail-fast startup, fault-tolerant shutdown**: Startup hooks re-raise on error; shutdown hooks log and continue so one bad plugin cannot prevent others from cleaning up.

## External Webhook Source Dispatch

`WebhookPlugin` stays at the HTTP edge. It mounts an ID-less route by default or
an optional dynamic `{webhook_id}` route, snapshots the request, maps admission
errors to HTTP responses, and submits only admitted handler work. Each plugin may
provide an `IExternalWebhookContextResolver`; there is no application-wide route
mode and Webhook ID never selects an Inbox. The deeper behavior lives in
[`wappa/core/external_webhooks/ARCHITECTURE.md`](../external_webhooks/ARCHITECTURE.md).

## Route-Level Rate Limiting

`RateLimitPlugin` is Wappa-owned local infrastructure, not a bring-your-own
middleware adapter. It registers named `RateLimitProfile` objects on
`app.state.wappa_rate_limiter` during startup. Individual API routes opt in by
naming `Annotated[None, Depends(rate_limit("profile_name"))]` once and listing
that alias in `dependencies=[...]`; the dependency receives the limiter as a
lifespan dependency, so a route that uses it without the plugin fails startup.

The limiter is intentionally in-process and fixed-window. It can key by client
IP, by `inbox_id`, or by the pair of `inbox_id` and client IP. Distributed
storage, Redis-backed counters, and global quotas are outside this module's
current responsibility.

## Startup callback guidance

WappaCorePlugin lists installed callback adapters when Meta configuration is
mounted. Explicit mode lists WhatsApp and Instagram; legacy mode lists only
WhatsApp because its settings resolver cannot authorize an Instagram Inbox.
URLs use the startup display base URL and the canonical Platform route shape.
The banner does not query the Directory, enumerate connected customers, or
claim that a displayed callback has completed Meta verification. It identifies
the shared GET verify-token setting and requires public HTTPS for dashboard use.
