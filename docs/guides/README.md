# Usage guides

[Documentation map](../README.md) · [Upgrade an existing Host](../migration/README.md)

The shipped skills own portable Host instructions and are copied by `wappa init`. Read them directly here, or use their copies inside a generated Host. Repository guides provide longer examples and maintainer references without creating another copy of the same setup procedure.

## Host skill map

| Task | Start here | Focused references |
| --- | --- | --- |
| Create an app, connect accounts, send and receive messages | [Wappa apps](../../wappa/cli/skills/wappa-apps/SKILL.md) | [Meta setup](../../wappa/cli/skills/wappa-apps/references/meta-app-setup.md), [connection](../../wappa/cli/skills/wappa-apps/references/connecting-accounts.md), [messaging](../../wappa/cli/skills/wappa-apps/references/messaging.md), [troubleshooting](../../wappa/cli/skills/wappa-apps/references/testing-and-troubleshooting.md) |
| Embed Wappa in a Host | [Host integration](../../wappa/cli/skills/wappa-host-integration/SKILL.md) | [Multiple Inboxes](../../wappa/cli/skills/wappa-host-integration/references/multi-inbox.md), [runtime lanes](../../wappa/cli/skills/wappa-host-integration/references/runtime-lanes.md), [plugins](../../wappa/cli/skills/wappa-host-integration/references/plugins.md) |
| Store state and use a database | [State and storage](../../wappa/cli/skills/wappa-state-and-storage/SKILL.md) | [Redis](../../wappa/cli/skills/wappa-state-and-storage/references/redis.md), [database](../../wappa/cli/skills/wappa-state-and-storage/references/database.md), [isolation tests](../../wappa/cli/skills/wappa-state-and-storage/references/isolation-tests.md) |
| Run scheduled work and expiry actions | [Scheduled tasks](../../wappa/cli/skills/wappa-scheduled-tasks/SKILL.md) | [Expiry](../../wappa/cli/skills/wappa-scheduled-tasks/references/expiry-triggers.md), [static crons](../../wappa/cli/skills/wappa-scheduled-tasks/references/static-crons.md), [Host schedulers](../../wappa/cli/skills/wappa-scheduled-tasks/references/host-schedulers.md) |
| Build a conversational flow | [Conversational scores](../../wappa/cli/skills/wappa-conversational-scores/SKILL.md) | [Intake flow](../../wappa/cli/skills/wappa-conversational-scores/references/intake-flow.md) |

## Repository guides

- [Plugins](plugins.md): choose a plugin, configure HTTP middleware and infrastructure, and find its implementation options.
- [Messenger middleware](messenger-middleware.md): intercept sends, inspect targets and order observers.
- [Event streams](event-streams.md): SSE subscription filters, metadata, broker delivery and Redis Pub/Sub.
- [External webhooks](external-webhooks.md): authenticate callbacks and resolve their optional Inbox context.
- [Host frontends](host-frontends.md): connect a UI and understand the limits of the historical Reflex exploration.

For working applications, use the [example inventory](../../wappa/cli/examples/). Keep example-specific deployment instructions beside the example, such as [Railway deployment](../../wappa/cli/examples/wappa_full_example/RAILWAY_DEPLOYMENT.md).
