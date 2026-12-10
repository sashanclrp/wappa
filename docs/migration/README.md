# Migration guides

[Documentation map](../README.md) · [Release changelog](../../CHANGELOG.md)

Migration guides live in `docs/migration/`, relative to the Wappa repository root. They describe actions for an existing Host upgrading between releases. Start with the guide for your source version, then apply later relevant guides in release order. Releases absent from this index may still have upgrade notes in the changelog; absence of a guide is not proof of compatibility.

## Version index

| Target release | Upgrade from / affected integration | Guide |
| --- | --- | --- |
| 0.35.2 | 0.35.1; FastAPI 0.167 and `Annotated` aliases in `dependencies=[...]` | [0.35.2.md](0.35.2.md) |
| 0.35.1 | 0.35.0; Wappa routes take the runtime only from lifespan dependencies | [0.35.1.md](0.35.1.md) |
| 0.35.0 | 0.34.10; FastAPI 0.166 and the runtime as a lifespan dependency | [0.35.0.md](0.35.0.md) |
| 0.34.10 | 0.34.9; native WhatsApp referral schema rename | [0.34.10.md](0.34.10.md) |
| 0.34.8 | 0.34.7; Instagram quoting and result evidence | [0.34.8.md](0.34.8.md) |
| 0.34.7 | 0.34.6, or legacy expiry timers; recovery index cutover and retention | [0.34.7.md](0.34.7.md) |
| 0.34.6 | Earlier 0.34; uniform message serialization and expiry recovery | [0.34.6.md](0.34.6.md) |
| 0.34.3 | 0.34.2; environment variable renames | [v0.34.3-from-0.34.2.md](v0.34.3-from-0.34.2.md) |
| 0.34.1 | 0.34.0; custom identity resolvers and Inbox reconnect | [v0.34.1-from-0.34.0.md](v0.34.1-from-0.34.0.md) |
| 0.34.0 | 0.33; explicit message targets, namespaces and event contracts | [v0.34.0-from-0.33.md](v0.34.0-from-0.33.md) |
| 0.34.0 | Instagram capabilities; supplemental detail to the version checklist | [instagram-conversation-contracts.md](instagram-conversation-contracts.md) |
| 0.29.0 | Custom SSE hubs and slow-client behavior | [pluggable-sse-hub.md](pluggable-sse-hub.md) |
| 0.28.0 | External webhook callbacks and context resolvers | [external-webhook-context-resolution.md](external-webhook-context-resolution.md) |
| 0.27.0 | Earlier single-Inbox applications; Inbox Directory and credentials | [v0.27.0-multi-inbox.md](v0.27.0-multi-inbox.md) |

These are version-specific instructions. For example, the 0.29 SSE guide must be read with later hub-contract changes in the changelog and the [current SSE contract](../public-contract.md#server-sent-events). Use [current Host guides](../guides/README.md) for a fresh installation.

## Release gate

Every release records whether existing Hosts need code, configuration, data, deployment or operational action. A patch can need a migration guide even when no signature changes. When a guide is required, the release cannot build or tag until the guide covers every upgrade impact and its CHANGELOG link resolves. The [bump-version skill](../../.agents/skills/bump-version/SKILL.md) runs this gate before deleting completed backlog sources.

Use `VERSION.md` for a new guide, for example `0.34.8.md`. Complete an existing guide for the target release instead of creating a duplicate. Keep historical filenames and links intact. Add the guide to the version table above and link it from that release's changelog entry.

## Guide structure

Use these sections when they apply; omit empty sections.

1. Source and target versions, affected Hosts, and a short impact summary.
2. Required changes, with before/after API, environment or payload examples.
3. Ordered cutover steps and prerequisites, including dry-run/apply commands when supported.
4. Verification commands or observations and expected results.
5. Failure recovery, rollback limits and irreversible operations.

Say explicitly when no code or data migration is required despite a behavior change. Validate commands against the implementation, preserve completed backlog runbooks before deletion, and distinguish required actions from optional Host recommendations. A release needing no guide records the reason in its release report instead of creating an empty file.
