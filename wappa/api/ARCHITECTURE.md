# API Context — Architecture

Shared local discovery routes in `routes/limits.py` read typed PlatformEntry.discovery without credentials or Inbox lookup: GET /capabilities, /messages/limits and /media/limits under /api/{platform}. Existing WhatsApp limit URLs and historical fields remain. DeliveryRequest preserves nonblank opaque addresses; adapter validation is the same as Python sends. API events carry qualified identity evidence and preserve the Host-resolved User ID.

Wappa's HTTP edge: the Meta webhook callback and the optional Messaging HTTP API. Route modules adapt HTTP to Wappa modules; Platform parsing, credential lookup, cache namespaces and dispatch policy live behind them. Decisions: [ADR-0024](../../docs/adr/0024-outbound-http-routes-and-transports.md) and [ADR-0025](../../docs/adr/0025-messenger-contract.md). Contract: `docs/public-contract.md` ("Inbox Execution Context", "HTTP route composition").

## Router tree

`WappaCorePlugin` (`wappa/core/plugins/wappa_core_plugin.py`) mounts the health router (public) and `create_messaging_router(...)`; `Wappa` (`wappa/core/wappa_app.py`) mounts `create_webhook_router(...)` as public; `SSEEventsPlugin` mounts `/api/sse` from `wappa/api/routes/sse.py`.

```
/health, /health/detailed wappa/api/routes/health.py           health_router (public)
/webhook                  wappa/api/routes/webhooks.py          create_webhook_router
  /inboxes/{platform}       GET verify, POST callback -> api/controllers/webhook_controller.py
                            (400 unless {platform} is in wappa.platforms.PLATFORMS)
  /inboxes/{platform}/status, /platforms
/api/{platform}           wappa/api/routes/messaging_router.py create_messaging_router
  reads (always)            whatsapp_extension_router (routes/whatsapp/, 501 off WhatsApp),
                            media reads, interactive limits,
                            conversation_reads_router (posts, comments, history)
  outbound_transport        messages, media, interactive, specialized send routers, private_reply_router
  template_transport        templates.py (TemplateMessagingDep: requires_capability(ITemplateMessaging))
  media_upload              POST /media/upload
  media_management          DELETE /media/{id}
  state_handler_api         state_handlers.py (/state-handlers/*)
  comment_controls          conversations.py comment_controls_router
/api/sse                  wappa/api/routes/sse.py               (SSEEventsPlugin)
```

Shared route modules live in `wappa/api/routes/` (`messages.py`, `media.py`, `interactive.py`, `specialized.py`, `templates.py`, `state_handlers.py`) and `wappa/api/routes/conversations.py` (comments, post and history reads, private reply). A module that mixes capability groups mints one router per group from `RouteFamily` in `wappa/api/routes/families.py`, so the group is decided at the decorator. `wappa/api/routes/__init__.py` exports `create_messaging_router` and `health_router`.

Routes reach the runtime only through lifespan dependencies, never through `request.app` or `app.state`: `RuntimeCapabilitiesDep`, `InboxRuntimeDep` and `BackgroundWorkTrackerDep` (`wappa/api/dependencies/runtime.py`, the one module here that reads `app.state`), and the public `OutboundRuntimeDep`, `SSEEventHubDep` and `APIEventDispatcherDep` (`wappa.lifespan`). FastAPI resolves them once at startup, after every startup hook (ADR-0027), so every route needs a started lifespan. `tests/test_lifespan_dependencies.py` fails if a module under `wappa/api/` reads `app.state`.

Only the WhatsApp extension router lives in `wappa/api/routes/whatsapp/`: `validators.py` (`POST /specialized/validate-contact`, `/validate-coordinates`), `template_info.py` (`/templates/info*`, `/templates/limits`) and `health.py` (`GET /health`: platform, inbox_id, api_version). `wappa/api/routes/whatsapp/__init__.py` mounts them on `whatsapp_extension_router`, whose one router dependency `WhatsAppOnlyDep` (`whatsapp_only`, `wappa/api/dependencies/whatsapp_dependencies.py`) answers 501 under any other Platform's path before any Inbox lookup; it is the only Platform-name gate in the HTTP API. Its client comes from `get_whatsapp_client` in the same module, built from `InboxExecutionContext.credentials`; the shared context imports no Platform client.

## Inbox selection

`wappa/api/dependencies/inbox_context.py` owns it. The router-level `RoutePlatformDep` (`route_platform`) validates `{platform}` against the app's Platform Registry table (`RuntimeCapabilities.platforms`) and answers 404 for anything else; OpenAPI documents the installed set (`whatsapp`, `instagram`). `select_inbox_ref` builds `InboxRef(path platform, X-Wappa-Inbox-ID)`; without the header it falls back to the legacy default Inbox only when that Inbox is on the path's Platform, else 400. `get_inbox_execution_context` resolves the active record once per request (unknown → 404, directory failures → 503) and returns the shared `InboxExecutionContext`. Send routes take `get_inbox_messenger`, which builds the Inbox's own Messenger through `OutboundRuntime`, so app Messenger middleware runs on API sends. Host authentication runs first; the header selects scope and grants nothing.

## Capability gates and status mapping (ADR-0024)

- `requires_capability(kind)` asks the Inbox's Messenger for a Focused Capability (`ICommentControls`, `IConversationContentReader`, `IConversationHistoryReader`, `IMediaLibrary` for media upload, download, info and delete, `IUserDataRequests` for `/specialized/send-location-request` and `/send-contact-request`, with no Platform branch) and answers 501 `"<platform> does not provide <kind>"` when it is missing.
- `ITemplateMessaging` gates the Template send routes the same way (`TemplateMessagingDep`, `requires_capability(ITemplateMessaging)`, on the router); `InboxTemplateTransport.send` also checks it before any I/O and returns REJECTED `capability_unsupported`. Routes with no capability interface (validators, Template info, `/health`) are WhatsApp extension routes behind the single `WhatsAppOnlyDep` gate, which answers the same 501. A capability method the Platform has no endpoint for (Instagram `IMediaLibrary.info`/`delete`) raises `UnsupportedOperationError`, which `map_send_errors` turns into the same 501.
- Send routes own no status mapping. Each builds its target with `direct_target(messenger, request)` and is decorated with `map_send_errors(operation)` (`wappa/api/utils/error_helpers.py`), the one mapper: `UnsupportedOperationError` → 501, `ValueError` (a local rule violation, raised before I/O) → 400, any other exception → 500, and a failed `MessageResult` (or `MediaUploadResult`) → the status its `error_code` maps to in `ERROR_CODE_MAPPING` (default 400) through `raise_for_failed_result`. Pydantic validation stays 422.

## Capability groups and profiles (ADR-0024)

`MessagingRouteCapabilities` (in `wappa/api/routes/families.py`) has six groups: `outbound_transport`, `template_transport`, `media_management`, `media_upload`, `state_handler_api`, `comment_controls`. `MessagingRouteProfile.STANDALONE` mounts all but `template_transport`; `EMBEDDED` keeps only `media_upload` plus the reads. `resolve_capabilities` applies explicit overrides over the profile; passing `include_outbound_transport=False` without a profile implies `EMBEDDED`. Hosts set them through the `Wappa(route_profile=..., include_*_api=...)` constructor. Groups apply to every Platform at once.

## Event tracking

`dispatch_message_event` in `wappa/api/utils/event_decorators.py` decorates send routes: after the route returns a `MessageResult`, it builds an `APIMessageEvent` and submits `APIEventDispatcher` work (`process_api_message`) through `BackgroundWorkTracker`. The event's Platform is `result.platform`, the Platform that sent; the decorator takes none. The message-type label comes from `classify_outbound_payload` (`wappa/messaging/classification.py`) unless a route passes one. `map_send_errors` sits above it, so a failed result is still recorded (`response_success=False`) before the route answers its error status. The dispatcher comes from `APIEventDispatcherDep` (`wappa.lifespan`); it carries the started runtime, so routes pass it no `Request`.

## Request models

- Send request models subclass `DeliveryRequest` (`wappa/schemas/core/recipient.py`, carrying `recipient` plus every known address) and live in the neutral `wappa/schemas/requests/`: `wappa/schemas/requests/basic_models.py`, `wappa/schemas/requests/media_models.py`, `wappa/schemas/requests/interactive_models.py`, `wappa/schemas/requests/specialized_models.py`. They sit in the schemas layer so the routes and `classify_outbound_payload` share them, use the shared limits from `wappa/domain/interactive.py` (`TEXT_MAX`, `CAPTION_MAX` and the structured minimums), and import nothing from an adapter. The WhatsApp extension's own models (Template info, validator results) stay in `wappa/messaging/whatsapp/models/`.
- Route-local models: `CarouselMessage` in `wappa/api/routes/interactive.py`, `ContactRequest` / `LocationRequest` / `LocationRequestRequest` / `ContactRequestRequest` in `wappa/api/routes/specialized.py`, `CoordinateValidationRequest` in `wappa/api/routes/whatsapp/validators.py`, `CommentReplyRequest` / `PrivateReplyRequest` in `wappa/api/routes/conversations.py`.
- Template transport requests: `wappa/messaging/template_transport/`. State handler requests: `wappa/api/models/handler_models.py`.

## Tests that pin the API

- `tests/test_platform_messaging_api.py`: `/api/{platform}` per Platform, Inbox selection, 501/400 mapping.
- `tests/test_router_tree_and_public_routes.py`: router-tree composition and public route prefixes.
- `tests/test_outbound_route_composition.py`: which URLs each profile and override mounts.
- `tests/test_api_event_tracking.py`: API events submit through `BackgroundWorkTracker`.
- `tests/test_inbox_execution_context.py`: header, legacy default and failure classes.
- `tests/test_lifespan_dependencies.py`: routes need a started lifespan; nothing under `wappa/api/` reads `app.state`.

Tests serve apps through `tests/started_app.py`: `started(app)` and `started_async(app)` run the lifespan, and `stub_runtime(app)` lets an app the test built by hand count as started.

## Adding a route

1. Pick its capability group; mint its router from the module's `RouteFamily` and include it in the matching branch of `create_messaging_router`. A route that exists only on WhatsApp and has no capability interface goes on the WhatsApp extension router in `wappa/api/routes/whatsapp/` instead, behind its existing gate. A new group needs a `MessagingRouteCapabilities` field, both profiles, `resolve_capabilities`, the `create_messaging_router` and `Wappa` parameters, and an ADR-0024 review.
2. Depend on `get_inbox_messenger`, `requires_capability(kind)` or `get_inbox_execution_context`; never build a Messenger or client by hand. Anything else from the runtime comes from a lifespan dependency, never `request.app`. A router-level dependency is an `Annotated` alias listed as itself (`dependencies=[RoutePlatformDep]`), the same alias a parameter takes; never a second `Depends(...)` spelling of it.
3. Use a `DeliveryRequest` subclass for sends and build the target with `direct_target(messenger, request)`; the handler body is the one Messenger call.
4. Decorate send routes with `@map_send_errors("<operation>")` above `@dispatch_message_event()`, and teach `classify_outbound_payload` any new request model.
5. Cover it in `tests/test_platform_messaging_api.py` and, for a new group, `tests/test_outbound_route_composition.py`; update `docs/public-contract.md` and `CHANGELOG.md`.
