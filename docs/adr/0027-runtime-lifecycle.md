# Runtime lifecycle: HTTP client ownership and graceful drain

Accepted, 2026-11-06; amended 2026-12-09 (0.35.0, the runtime as a FastAPI lifespan dependency; 0.35.1, Wappa's routes take the runtime only from lifespan dependencies). Consolidates the HTTP client lifecycle decision (2026-05-26, amended 2026-08-03) and the graceful shutdown decision (2026-05-27). This ADR states the whole current decision; the earlier ADRs it absorbed were deleted.

## Context

Wappa creates lifespan-scoped HTTP clients at startup. Earlier, a raw client published through application state let consumers and cached Messengers outlive their ownership boundary, and Hosts detected closed sessions and rebound Wappa's internal transport themselves. Wappa also uses clients with different credential boundaries: one global client would send the Meta bearer token to arbitrary media URLs. Shutdown closed the HTTP session before background producers had drained, and fire-and-forget tasks were untracked.

FastAPI 0.166 added lifespan dependencies (`Depends(fn, scope="lifespan")`): resources that open at startup, are shared by every request and close at shutdown, ordered by what depends on what. FastAPI runs them outside the app's `lifespan=` context, so they open before it and close after it, and they cannot receive the app. Hosts had been ordering their own resources against Wappa's with startup-hook priorities and reading them back from untyped `app.state`.

## Decision

1. **`SessionLifecycle` is the only owner of Wappa HTTP clients.** Consumers receive provider callables (`get_session`, `get_media_download_client`), never raw client aliases on application state. It has three states: active (`get_session()` returns the client), recoverable (closed but the runtime is active; `recreate()` is serialized by a lock) and draining (every access raises `RuntimeDrainingError`).
2. **Messengers acquire the client on every build.** `MessengerFactory` asks the lifecycle for the authenticated client on every `create_messenger` call, and a cached Messenger with a stale session is evicted on access. `WappaCorePlugin.recreate_http_session()` is the supported recovery hook. Hosts never detect or repair Wappa's sessions; on `HTTPSessionClosedError` they call the hook or let the message fail.
3. **Each credential boundary gets its own client.**

| Traffic | Owner |
| --- | --- |
| Authenticated Meta API (sends, Template management) | `SessionLifecycle.get_session` (created at startup, pooled) |
| Downloads from arbitrary media URLs | `SessionLifecycle.get_media_download_client` (lazy, no bearer) |
| Host services (databases, external APIs) | the Host |
| Batch uploads (e.g. header media refresh) | a batch-scoped Host adapter |

4. **Shutdown drains before it closes.** Hooks run highest priority first: 90 marks the runtime draining (no new background work or Messenger construction); 85 stops the cron scheduler (15 s bounded drain); 80 cancels the expiry listener and clears AppContext; 70 drains every remaining tracked task (30 s, then cancels stragglers); 25 and below close database, SSE and Redis; 10 closes the HTTP session and cleans up app state.
5. **Framework background work is tracked.** `BackgroundWorkTracker` replaces untracked `asyncio.create_task()` in framework code: it registers tasks, removes them on completion, rejects new work after `begin_drain()` and offers `drain(timeout)`.
6. **`engine.dispose(close=False)`** is the database shutdown: waiting for remote TCP graceful closes has no useful outcome, and the drain guarantees no active operations.
7. **The runtime is the root lifespan dependency (0.35).** `WappaBuilder.build()` registers `wappa_runtime` as a lifespan dependency through a route-less included router, so it is a lifespan root without attaching to any route: a request to a route that declares no lifespan dependency still works when the lifespan never ran (a `TestClient` without `with`). `wappa_runtime` runs every startup hook and yields the started app. Typed resource dependencies (`WappaAppDep`, `SchedulingDep`, `OutboundRuntimeDep`, `PostgresSessionManagerDep`, `RedisManagerDep`, `SSEEventHubDep`, `MetaApplicationConfigDep`, from `wappa.lifespan`) depend on it, so a Host lifespan dependency that names one starts after Wappa. A missing plugin fails startup with a `RuntimeError` naming it. A lifespan dependency cannot receive the app, so the builder wraps `app.router.lifespan_context` and hands the app over through a context variable set only while the lifespan starts; entering that context directly (a worker process) runs the same runtime.
8. **Shutdown has two stages around Host lifespan dependencies.** Hooks with priority ≥ `DRAIN_STAGE_MIN_PRIORITY` (70) form the Drain Stage and run in the app's `lifespan=`, which FastAPI nests inside the lifespan dependencies, so they finish before any Host lifespan dependency closes. The remaining hooks form the Release Stage and run when `wappa_runtime` closes, after every Host lifespan dependency. If startup fails, `wappa_runtime` runs both stages. `WappaBuilder` owns `lifespan=` and refuses a `lifespan` override.
9. **Routes take the runtime only from lifespan dependencies (0.35.1).** No Wappa route, route dependency or controller reads `request.app` or `app.state`. They name `RuntimeCapabilitiesDep`, `BackgroundWorkTrackerDep` (`wappa/api/dependencies/runtime.py`, the one route-layer module that reads `app.state`) or the public `InboxRuntimeDep`, `OutboundRuntimeDep`, `SSEEventHubDep`, `APIEventDispatcherDep`, all resolved once at startup after every hook. Every Wappa route therefore needs a started lifespan, and a route that names a missing plugin's resource (`rate_limit(...)` without `RateLimitPlugin`) fails startup instead of its first request. `APIEventDispatcher` holds its app, so API event dispatch takes no `Request`. `app.state` stays the runtime's store for paths outside a request: startup hooks, dispatch, Scheduled Tasks, workers and middleware (`AuthMiddleware` reads the public route prefixes, since middleware cannot take dependencies).
10. **`dependencies=[...]` lists name aliases (0.35.2).** FastAPI 0.167 accepts an `Annotated` dependency in a `dependencies=[...]` list. Wappa requires it and lists aliases, not `Depends(...)`: the builder roots `wappa_runtime` with `dependencies=[WappaAppDep]`, and the Platform, WhatsApp and Template gates are `RoutePlatformDep`, `WhatsAppOnlyDep` and `TemplateMessagingDep`. A lifespan dependency's `scope` is then written only in its alias, so a router cannot list it per-request by leaving the scope out.

## Consequences

- In-flight background work completes or times out before resources close; work submitted after shutdown begins fails loudly.
- `HTTPSessionClosedError` and `RuntimeDrainingError` are errors callers may meet after shutdown begins; silent failure would be worse.
- `app.state.session_lifecycle` exposes the lifecycle owner to Wappa composition paths; raw client aliases are not public contract.
- A Host resource declared as a lifespan dependency on a Wappa resource opens after Wappa, stays open while handlers drain, and closes before Wappa releases its pools, with no priority number. Startup hooks remain the plugin engine and stay supported for Hosts; they keep their priority order inside the runtime.
- Every Wappa route needs a started lifespan (0.35.1). A server always provides one; a test uses `with TestClient(app)` or runs `app.router.lifespan_context(app)` around its client, and a hand-built test app overrides `wappa_runtime` with a dependency that yields it. Served without a lifespan, a Wappa route answers 500 (`DependencyScopeError`).
- A missing resource fails startup, not the first request that needs it.
- Lifespan dependency values reach requests only. Event handlers, Scheduled Tasks and external events do not receive them; a Host hands a lifespan resource to its handler itself.

## Alternatives rejected

- One process-wide client for all traffic (leaks bearer tokens to media hosts; different services need different timeouts).
- A fresh session per request (destroys pooling for high-volume sends).
- Hosts repairing Wappa's session (crosses ownership boundaries).
- Lazy creation of the authenticated pool (startup ownership makes readiness explicit; only the unauthenticated media pool is lazy).
- Keeping the runtime in `lifespan=` only (0.35): Host lifespan dependencies would open before Wappa and could not use its resources.
- `wappa_runtime` as an app-level `dependencies=[...]` entry (0.35): FastAPI attaches app-level dependencies to every route, so every request would need a started lifespan.
- Running the whole shutdown when `wappa_runtime` closes (0.35): Host lifespan dependencies would close before Wappa drains, under in-flight handlers.
- Keeping `app.state` reads in Wappa's routes so `TestClient(app)` works without `with` (0.35.0, reversed in 0.35.1): it kept two ways to reach the runtime, let a route meet a half-started app, and turned a missing plugin into a request-time error.
- Converting every plugin's resource into its own lifespan dependency (0.35): the non-request paths (dispatch, Scheduled Tasks, workers) need the same objects and keep reaching them through the app; the hooks stay the one owner.
