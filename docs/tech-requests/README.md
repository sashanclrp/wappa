# Historical engineering requests

[Documentation map](../README.md) · [Active backlog](../backlog/BACKLOG-EXECUTION-PLAN.md)

These existing numbered records explain prior requests and execution traces. They are not an implementation queue. Read the linked current owner before using an old API or treating a requested behavior as shipped. New unfinished work belongs in the backlog.

| Record | Recorded state / current owner |
| --- | --- |
| [001: Inbox identity documentation](001-inbox-identity-refactor.md) | Completed documentation bootstrap; [context map](../../CONTEXT-MAP.md) owns today's layout |
| [002: Database credential store](002-database-inbox-credential-store.md) | Superseded and removed; [ADR-0022](../adr/0022-inbox-identity-and-directory.md) and [0.27 migration](../migration/v0.27.0-multi-inbox.md) own the replacement |
| [003: Inbound Runtime and Dispatch Context](003-inbound-runtime-dispatch-context.md) | Implemented; historical routing statements superseded by [ADR-0023](../adr/0023-inbound-webhooks.md) |
| [004: Webhook schemas and Universal Models](004-consolidate-webhook-schemas-and-universal-models.md) | Implemented; [webhook architecture](../../wappa/webhooks/ARCHITECTURE.md) owns current structure |
| [005: Compatibility removal](005-clean-break-remove-compatibility-shims.md) | Implemented; [public contract](../public-contract.md) owns supported imports |
| [006: Deferred Messenger split](006-defer-messenger-split.md) | Accepted decision; [ADR-0025](../adr/0025-messenger-contract.md) owns current Messenger boundaries |
| [007: Uniform Platform contract](007-uniform-platform-contract.md) | Request based on a 0.34.5 audit, with later addenda; use the [changelog](../../CHANGELOG.md) and [migration index](../migration/README.md) to establish what shipped |

Preserve these records when their reasoning or execution evidence is distinct. Avoid copying their old acceptance criteria into new plans without checking the implementation. DDD records remain at their established paths.
