# Messenger middleware

[Usage guide index](README.md) · [Messaging development](../../wappa/messaging/README.md)

Register outbound observers and guards once per app through a plugin's `configure(builder)`. Read the portable [middleware example](../../wappa/cli/skills/wappa-host-integration/references/plugins.md#messenger-middleware) first. The public contract owns [Messenger behavior](../public-contract.md#messenger); this page explains ordering and inspection.

## Registration and ordering

`builder.add_messenger_middleware(instance, priority=50)` registers an object with `name` and `async handle(invocation, call_next) -> MessageResult`. A middleware awaits `call_next(invocation)` to continue and returns its result, or returns a failed result to refuse the send.

Higher Messenger priority is outer. Its pre-send work runs first; its post-send work runs last. These numbers have a different meaning from [HTTP middleware priority](plugins.md#http-middleware).

| Priority band | Use |
| --- | --- |
| 10 | Reliability |
| 30 | Notifications, including `PubSubNotificationMiddleware` |
| 50 | Host cache or persistence observers |
| 70 | Lifecycle events, including `SSELifecycleMiddleware` |
| 90 | Observability |

For a cache observer at 50 and SSE at 70, the call is SSE → cache → transport → cache completion → SSE publication. This lets a frontend read persisted state when it receives the SSE notification. The bands are conventions; the [pipeline implementation](../../wappa/core/messaging/pipeline/) owns actual binding.

## Invocation and identity

Import `MessengerMiddleware`, `SendInvocation`, `SendNext` and `MessageResult` from `wappa.messaging`. `SendInvocation` carries `method_name`, `message_type`, an explicit `target`, positional/keyword arguments, and the same inputs keyed by name in `arguments`. `to_request_payload()` produces their serializable representation.

Read Inbox identity from `invocation.target.inbox_ref`. The target can be a Direct Message or a Private Reply, so `invocation.recipient` is address evidence, not a universal User ID. Keep request identity out of instance fields: one middleware instance serves concurrent requests. Event metadata comes from the active SSE context when present; background sends still need an explicit target.

The invocation is immutable. `with_arguments(...)` creates a revised call; validate its named and positional/keyword arguments together. It retains the original target, so it is not a target-replacement API. See [SendInvocation](../../wappa/core/messaging/pipeline/invocation.py) before rewriting arguments.

## Failure and introspection

A guard refuses a send by returning a failed `MessageResult` without calling `call_next`. Do not fabricate successful provider delivery for a dry run. A retry policy must distinguish a definitely rejected attempt from an uncertain accepted send; blindly replaying a Platform send can duplicate effects.

`MessengerPipeline.raw_messenger` exposes the underlying transport and `middleware_chain` exposes the registered chain for inspection. Use these for diagnostics; changing private wrapper attributes or bypassing the pipeline changes which observers run.

Enable built-in SSE and PubSub middleware through their plugins. Their legacy wrapper classes are removed; see the [migration index](../migration/README.md) for version-specific upgrade work.

## Future work

A Domain Event Bus remains deferred. Revisit when at least five production observers need the same event or when cross-event subscriber composition creates concrete pressure. The earlier scratch plan is recoverable with `git log --diff-filter=D -- '*messenger-middleware-domain-event-bus*'`; a deferred idea is not an active backlog item.
