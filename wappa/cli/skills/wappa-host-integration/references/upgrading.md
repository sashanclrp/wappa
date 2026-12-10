---
checked_on: 2026-12-10
checked_against: Wappa CHANGELOG.md (0.35.2) and docs/migration/0.35.2.md, 0.35.1.md, 0.35.0.md, v0.34.0-from-0.33.md, v0.34.1-from-0.34.0.md
revision: 10
---

# Upgrading a Host to a new Wappa version

## Contents

- Moving to 0.35.2
- Moving to 0.35.1
- Moving to 0.35.0
- Moving to 0.34.10
- Moving to 0.34.9
- Moving to 0.34.8

- Method
- 0.34.2 → 0.34.3 checklist
- 0.34.1 → 0.34.2 checklist
- 0.34.0 → 0.34.1 checklist
- 0.33 → 0.34 checklist
- After the upgrade

## Method

Wappa releases are clean cuts: a renamed or removed API has no alias, and every break is listed under its version in `CHANGELOG.md`. Don't search for shims; apply each break.

1. Pin the target version and read its whole `CHANGELOG.md` section, plus `docs/migration/v<new>-from-<old>.md` when present (both ship in Wappa's source; read them from the repository or the installed sdist).
2. Turn every "Breaking" line into a checklist item and grep the Host for each old name.
3. Fix the code, then run the Host's tests with `SYSTEM_STRICT_META_SCHEMA=1` so payload drift fails loudly.
4. Run data migrations (cache namespaces, below) with old workers stopped, then deploy.
5. Refresh this skill set: `wappa init` never overwrites an existing skill, so copy the new version's `wappa/cli/skills/` over the old folders (or delete them and re-run `wappa init` in a scratch folder and copy).

Upgrade one minor version at a time when several are pending.

## 0.34.2 → 0.34.3 checklist

Rename `WP_WEBHOOK_VERIFY_TOKEN` to `META_WEBHOOK_VERIFY_TOKEN`, `WP_ACCESS_TOKEN` to `META_WHATSAPP_ACCESS_TOKEN`, `WP_PHONE_ID` to `META_WHATSAPP_PHONE_NUMBER_ID`, `WP_BID` to `META_WHATSAPP_BUSINESS_ACCOUNT_ID`, and `WAPPA_STRICT_META_SCHEMA` to `SYSTEM_STRICT_META_SCHEMA`. Remove every retired key, including empty ones: settings initialization fails even when the replacement is present. Explicit routing still rejects the three deployment-wide WhatsApp credentials.

Wappa removes `settings.openai_api_key` and `platform_configs.openai` from detailed health. Move provider configuration to the Host's `LLM_PROVIDER_OPENAI_API_KEY`, pass it explicitly to the provider client, and remove `OPENAI_API_KEY` from the environment. Host plugin examples use `CRM_API_TOKEN` and `CRM_WEBHOOK_SECRET`. There is no data migration. See `docs/migration/v0.34.3-from-0.34.2.md`.

## 0.34.1 → 0.34.2 checklist

No signature or data migration is required. Pin 0.34.2 and re-run timer tests with unavailable and inactive Inbox credentials: non-sending Scheduled Event handlers now run, and a send raises the original typed Directory error on first use. Failed resolution is not cached; the next use retries. Delivery logs omit raw Delivery Addresses while results retain them. Cache overrides still require the Host to supply a qualified namespace; validation of raw overrides was deferred.

## 0.34.0 → 0.34.1 checklist

This patch breaks one signature; see `docs/migration/v0.34.1-from-0.34.0.md`.

1. **Resolver.** `IIdentityResolver.resolve(recipient, *, inbox_ref)` replaces `inbox_id`. Key the lookup on the whole `InboxRef` and drop any prefix stripping or Platform guessing. Update fakes too.
2. **Direct constructions.** `HandlerStateService` and `TemplateStateService` require `inbox_ref=`, and `resolve_event_user_id` takes `inbox_ref=`.
3. **Reconnect.** `process_inbox_connection` can now run with `self.messenger` set to `None` on `account_reconnected`. Guard handlers on that lane.
4. **Scripts.** `wappa migrate cache-namespaces` exits 1 while conflicts remain. `--json` gives the full report.

## 0.33 → 0.34 checklist

0. **Cache keys.** WhatsApp namespaces become `whatsapp__<pnid>`. With 0.33 stopped: `wappa migrate cache-namespaces -i <pnid> --redis-url "$REDIS_URL"` (dry run), then add `--apply` (`--json-root` for JSON). Pub/Sub subscribers move to `wappa:notify:whatsapp__<pnid>:*`.
1. **Targets.** Every send takes `target=DirectMessage(inbox_ref=..., addresses=...)`. `recipient=` is gone. Build replies from `webhook.user.delivery_addresses()` and stored addresses with `DeliveryAddresses.of(...)`.
2. **Templates.** `self.whatsapp.templates.send_text_template(...)` (and media and location). `OutboundRuntime.templates(inbox_ref)` takes an `InboxRef`. `override=True` became `routing_policy="cloud_messages_fallback"`.
3. **Media.** Use `self.messenger.media` (`upload`, `download`, `info`, `delete`). `IMediaHandler` and `IAttachmentMediaReader` are removed. Media rules now raise `ValueError` before any call (WhatsApp voice notes OGG/Opus, stickers WebP 512×512, and others).
4. **Event lanes.** Edits and revokes go to `process_message_update`, business echoes to `process_outbound_echo`, history to `process_history_sync`, and offboard and reconnect to `process_inbox_connection`; those `SystemWebhook` types are removed. Exhaustive `match` statements over `UniversalWebhook` need the six new members.
5. **Webhook payloads.** `coexistence_payload`, `ad_referral` and `AdReferralBase` are removed: use `entry_referral` and `is_from_ad()`. `InboundMessageWebhook.whatsapp` is removed: read `webhook.user`.
6. **Results.** `MessageResult` moved to `wappa.domain.results` (also `wappa.messaging`), and `platform` is required. There is no `.failed` or `.outcome`: use `result.success` or `result.aggregate_outcome` (including partial acceptance). Historical `message_outcome(result)` remains available.
7. **Custom Messengers and fakes.** New signatures: `mark_as_read(message_id, target, *, typing=False)`, `send_contact(contacts, target)`, `send_cta_message(header=InteractiveHeader | None)`, `send_audio(..., is_voice=)`. New methods: `send_carousel` and the abstract `resolve_platform_user_profile`. The adapter classes are now `WhatsAppMessengerAdapter` / `InstagramMessengerAdapter`; `WhatsAppMessenger` / `InstagramMessenger` are the Platform Messengers on the handler.
8. **Interactive values.** Use the neutral `InteractiveHeader` (`HeaderType` is removed). Limits are the strictest across Platforms and fail when the value is built.
9. **HTTP.** `create_whatsapp_router` became `create_messaging_router`. Host routes using `get_inbox_execution_context` must declare `{platform}`. Failed sends answer 4xx (they answered 200). WhatsApp-only routes answer 501 under `/api/instagram`. API sends now run Messenger middleware.
10. **`InboxRef` everywhere.** `create_context(inbox_ref, user_id, *, include_messenger)`, `add_cron(..., inbox_ref=)`, `build_channel` / `build_pattern(inbox_ref)`, and `sse_event_scope(platform=)` (now required).
11. **Renames.** `mount_whatsapp_callback` became `mount_webhook_callback`, and `WHATSAPP_WEBHOOK_CONTRACT_DRIFT` became `META_SCHEMA_DRIFT`. `register_webhook_field` requires `platform=`. Unknown WhatsApp fields reach `SystemWebhook(UNSUPPORTED_EVENT)` instead of answering 400.
12. **Your own middleware.** Wappa now falls back from phone to BSUID by itself (131030, 131062). Remove any Host BSUID-fallback middleware, which would fight it.

## After the upgrade

Run one live round trip per Platform and Inbox type, check a status webhook arrives, and check `scripts/redis_inspect.py` (from a Wappa checkout) shows keys under the new namespace. Then read the "Known gaps" line in `wappa-apps` again: a gap closed in the new version is now a supported API.

## Moving from 0.34.5 to 0.34.6

Rename the explicit MetaApplicationConfig constructor parameter and attribute to `webhook_verify_token`; `META_WEBHOOK_VERIFY_TOKEN` stays unchanged. There is no alias. Adopt the shared universal JSON keys: Instagram text `content`, selections `selected_option_id`/`selected_option_title`, media `media_id`/`caption`/`media_family`, context `original_message_id`; WhatsApp Template quick replies use the selection keys too. Native dictionaries are behind `message.get_platform_data()` for text/selection/media/reaction. Unavailable facts are nullable, including evidenced inbound `mime_type`; resolved downloads expose `MediaBytes.content_type`.

Use Inbox-qualified `UserIdentity` from `user.identity(inbox_ref)`, `profile.identity(inbox_ref)` and `result.identity()`, and the SSE envelope's additive identity. Instagram phone fields are now empty, Parent BSUID parsing works, and WhatsApp excludes proven digit echoes before I/O. Shared HTTP addresses remain opaque until selected adapter validation. Use `result.parts` and `result.aggregate_outcome` to avoid whole-call retries after partial acceptance; both serialize. `error_evidence` retains native code/subcode and neutral category; temporary is separate from retry safety. `messenger.discovery` and shared local capabilities/message/media limit routes describe adapter support without Platform branches. Full removed-key and constructor mapping: repository `docs/migration/0.34.6.md`.

The 0.34.6 addendum adds typed MessagePart.content for actual per-part structure (persist only accepted parts), plus Redis expiry due indexing/recovery. Keep Host idempotent fences; recovered events retain the existing hook/source and add metadata.recovered, original scheduled_for and generation execution_id. Old armed keys lack due entries and must be re-armed for recovery. Cancellation/rebind update pending metadata too, without changing trigger key names. See the scheduled-tasks skill's expiry reference.


## Moving to 0.35.2

Set `fastapi>=0.167.0,<0.168.0` next to `wappa==0.35.2` and relock: Wappa now needs FastAPI 0.167, which accepts an `Annotated` dependency in a `dependencies=[...]` list. No Wappa API changed. Recommended: wherever a router or route lists `Depends(fn, ...)` and an alias for `fn` exists, list the alias instead (`APIRouter(dependencies=[PaymentsDep])`), so a lifespan dependency's scope is written once and can't be dropped by a copied line; name rate-limit profiles the same way (`SendsLimit = Annotated[None, Depends(rate_limit("sends"))]`). See repository docs/migration/0.35.2.md.

## Moving to 0.35.1

Every Wappa route now takes the runtime from lifespan dependencies, so every Wappa route needs a started lifespan. Servers always start it; tests that used `TestClient(app)` without `with`, or `httpx.ASGITransport` alone, now get 500 (`DependencyScopeError`): use `with TestClient(app) as client:`. A test that builds its app by hand and fills `app.state` overrides `wappa_runtime` with a dependency that yields the app. API event dispatch takes no `Request`: drop `fastapi_request` from `fire_api_event`, `request` from `dispatch_api_message_event`, `fastapi_request_param` from `dispatch_message_event`, and the `Request` parameter routes added for it; replace `Depends(get_api_event_dispatcher)` with `api_dispatcher: APIEventDispatcherDep` (`wappa.lifespan`); replace `resolve_event_user_id(...)` with `await dispatcher.resolve_user_id(recipient, explicit_user_id, inbox_ref=...)`; build `APIEventDispatcher(handler, app)` and call `dispatch(event)`. A route using `rate_limit(...)` without `RateLimitPlugin` now fails startup. In your own routes replace `request.app.state.<x>` with the typed dependency (`InboxRuntimeDep` for `inbox_runtime`). See repository docs/migration/0.35.1.md.

## Moving to 0.35.0

Set `fastapi>=0.166.0,<0.167.0` next to `wappa==0.35.0` and relock: Wappa now needs FastAPI 0.166 (Starlette 1.10). Remove any `lifespan=` passed to `Wappa(config=...)` or `configure()`; it raises `ValueError`, so move that code into a lifespan dependency (route-only resources) or a startup/shutdown hook pair (shutdown below 70 when handlers use it). Hooks keep their order, and a worker entering `app.router.lifespan_context(app)` is unchanged. Optional: replace `request.app.state.<resource>` in routes with the typed dependencies from `wappa.lifespan`, and declare route-only Host resources as lifespan dependencies on them (see `plugins.md`, Lifespan dependencies). See repository docs/migration/0.35.0.md.

## Moving to 0.34.10

The native WhatsApp referral schema AdReferral is renamed WhatsAppReferral, with no alias: replace every import from wappa.webhooks.whatsapp.models.base and every annotation. Fields and behavior are unchanged from 0.34.9. Hosts that only read webhook.entry_referral or message.referral attributes need no change. See repository docs/migration/0.34.10.md.

## Moving to 0.34.9

WhatsApp messages started from an organic post (referral source_type "post") or from an ad without a greeting are now delivered; 0.34.8 rejected them with HTTP 400. No Host code change is required. entry_referral.kind is POST with post_id for posts. On the native referral, only source_id and source_type are guaranteed: guard source_url, body, headline, media_type and welcome_message for None. is_ad_message and get_ad_context() report only ad referrals.

## Moving to 0.34.8

Instagram temporarily ignores reply_to_message_id on all valid sends before calling Meta. Keep the neutral parameter in Host code; WhatsApp quoting is unchanged. Requested Instagram quotes produce wappa_reply_to with dropped=true and reason=instagram_reply_quotes_disabled, plus typed parts with reply_to_dropped=true. The old fallback error_code is absent because no rejected quote attempt happened. Inbound reply context and IDs are unchanged. See repository docs/migration/0.34.8.md for manual lab research.
