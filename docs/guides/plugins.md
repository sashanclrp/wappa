# Plugins and infrastructure

[Usage guide index](README.md) · [Plugin development](../../wappa/core/plugins/README.md)

Start with the portable [Host plugin guide](../../wappa/cli/skills/wappa-host-integration/references/plugins.md) for app assembly, authentication, rate limiting and middleware examples. This page locates the implementation options and operational constraints previously scattered across individual plugin READMEs.

## Choose a plugin

All built-in plugins below are exported by `wappa.core.plugins`. Follow the linked constructor for its full options rather than maintaining another copy of defaults here.

| Plugin | Job | Configuration owner |
| --- | --- | --- |
| `WappaCorePlugin` | Core resources, middleware and optional HTTP route groups | [Constructor](../../wappa/core/plugins/wappa_core_plugin.py), [route composition](../public-contract.md#http-route-composition) |
| `AuthPlugin` | Authenticate HTTP callers with a strategy | [Constructor](../../wappa/core/plugins/auth_plugin.py), [Host auth guide](../../wappa/cli/skills/wappa-host-integration/references/plugins.md#auth) |
| `CORSPlugin` | Browser origins, methods, headers and credentials | [Constructor](../../wappa/core/plugins/cors_plugin.py) |
| `RateLimitPlugin` | Per-process, opt-in route limits | [Constructor](../../wappa/core/plugins/rate_limit_plugin.py), [rate-limit contract](../public-contract.md#rate-limiting) |
| `CustomMiddlewarePlugin` | Register a Host ASGI middleware class | [Constructor](../../wappa/core/plugins/custom_middleware_plugin.py) |
| `RedisPlugin` | Redis connection pools | [Constructor](../../wappa/core/plugins/redis_plugin.py), [Redis usage](../../wappa/cli/skills/wappa-state-and-storage/references/redis.md) |
| `PostgresDatabasePlugin` | Async database sessions and optional read replicas | [Constructor](../../wappa/core/plugins/postgres_database_plugin.py), [database usage](../../wappa/cli/skills/wappa-state-and-storage/references/database.md) |
| `SSEEventsPlugin` | Browser event feed | [Event streams](event-streams.md#server-sent-events) |
| `RedisPubSubPlugin` | Redis notification feed | [Redis PubSub](event-streams.md#redis-pubsub) |
| `SchedulingPlugin` | Redis expiry/recovery and declared static crons | [Scheduled-task skill](../../wappa/cli/skills/wappa-scheduled-tasks/SKILL.md) |
| `WebhookPlugin` | External callbacks with optional context resolution | [External webhooks](external-webhooks.md) |

## App assembly and lifecycle

`Wappa(...)` adds the core plugin, and `cache="redis"` adds `RedisPlugin`. Register only additional plugins before building the app. A bare `WappaBuilder` does not supply that composition or the Meta callback router automatically; use it when the Host deliberately owns assembly.

The [plugin protocol](../../wappa/core/factory/plugin.py) requires synchronous `configure(builder)`. Register async work through `add_startup_hook` and `add_shutdown_hook`; the builder never calls a plugin's `startup()` or `shutdown()` method directly. For implementation boundaries, read the [plugin architecture](../../wappa/core/plugins/ARCHITECTURE.md).

Startup hooks run in ascending priority and shutdown hooks in descending priority. Their numbers are separate from middleware ordering. Redis expiry/recovery starts at 95 so Host hooks can register handlers first. Core shutdown marks drain at 90, drains tracked work at 70 and closes resources at 10. See the [Host startup guide](../../wappa/cli/skills/wappa-host-integration/references/plugins.md#startup-order) and [core implementation](../../wappa/core/plugins/wappa_core_plugin.py) for the full sequence. Since 0.35 every hook runs inside `wappa_runtime`, the app's root FastAPI lifespan dependency: shutdown hooks at 70 and above run before Host lifespan dependencies close, the rest after. A Host resource that routes use is better declared as a lifespan dependency on a typed Wappa resource (`from wappa.lifespan import ...`); see [Lifespan dependencies](../../wappa/cli/skills/wappa-host-integration/references/plugins.md#lifespan-dependencies) and the [public contract](../public-contract.md#lifespan-dependencies-035).

## HTTP middleware

Lower HTTP middleware priority runs first on the request, as the outer layer. Higher priority runs nearer the route. For example, `CustomMiddlewarePlugin(MyMiddleware, priority=50, name="audit", **options)` forwards the options to the middleware constructor. Use an outer priority for a concern that must see responses rejected by inner middleware. Messenger middleware uses a different ordering convention; follow its [own guide](messenger-middleware.md).

`AuthPlugin` accepts Bearer, Basic, JWT or a custom async authentication strategy. `protect` and `exclude` are mutually exclusive. With `expose_user=True`, the middleware exposes `request.state.auth_user` and `auth_metadata`. Public routers authenticate through their own callback mechanism; Meta callbacks must remain reachable by Meta and authenticate their exact request bytes with the App Secret. Check the [current auth middleware](../../wappa/core/auth/middleware.py) for mounted-prefix matching rather than treating an old prefix example as a routing guarantee.

`CORSPlugin` defaults to all origins and GET only. Configure the actual frontend origins, methods and headers. Its default priority 90 is inner; choose a lower priority when preflight responses need to bypass authentication. List explicit origins when allowing credentials.

`RateLimitPlugin` creates named fixed-window profiles; routes opt in by naming the profile once, `SendsLimit = Annotated[None, Depends(rate_limit("sends"))]`, and listing it: `dependencies=[SendsLimit]`. Supported keys are `client_ip`, `inbox_id` and `inbox_id_and_client_ip`. It is per process, so multiple workers do not share a global quota. An over-limit request receives 429 with `Retry-After`; missing configuration does not fail open. Payload-routed callbacks have no trusted Inbox before signature authentication and parsing, so choose a boundary policy accordingly.

## Storage

Redis connections initialize before dependent listeners. `Wappa(cache="redis")` handles registration; adding another `RedisPlugin` repeats its lifecycle. The plugin reads `REDIS_URL` from settings and uses `REDIS_MAX_CONNECTIONS` unless a constructor override is supplied. Its `**redis_config` parameter does not establish an alternate URL source; check the implementation before relying on it. Use the injected Cache Factory from handlers rather than composing raw cache namespaces.

`PostgresDatabasePlugin` receives the database URL explicitly. It provides `self.db()` and `self.db_read()` session factories, including for Inbox-independent work. Follow the [database guide](../../wappa/cli/skills/wappa-state-and-storage/references/database.md) for transactions, replicas, pooling, connect/statement timeouts, migrations and pgBouncer configuration. `session.add()` is synchronous; execute, commit and rollback are awaited. Connection retries do not replay arbitrary statements inside an open transaction. Keep Platform I/O outside database transactions.

Plugin health methods provide process-local diagnostics. For Redis and database plugins, call `await plugin.get_health_status(app)` on the configured instance. SSE also exposes `/api/sse/status`. Health does not prove delivery, durable persistence or a successful Host workflow.

## Scheduled work

Use the [scheduled-task skill](../../wappa/cli/skills/wappa-scheduled-tasks/SKILL.md) for Redis expiry, static crons and Host-owned scheduler callbacks. Indexed Redis expiry work has at-least-once recovery; legacy unindexed timers require the [0.34.7 cutover guide](../migration/0.34.7.md). Retain trigger keys and recovery index together, and follow the guide's persistence and eviction requirements. A recovered occurrence is not an exactly-once business-effect guarantee.
