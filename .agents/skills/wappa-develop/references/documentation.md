# Documentation gaps

Use this workflow for a missing, moved, or stale document, a new context or package, or a change that alters what a Host or maintainer needs to know. Read `docs/documentation.md` for document roles and placement.

For agent instructions and skills, apply `writing-for-agents`; use the global `skills-engineering` skill when changing a skill workflow, and `unslop` when revising prose.

1. Read `CONTEXT-MAP.md` to find the affected context paths and their declared language and architecture owners. Read those owners and relevant ADRs before writing; an owner can be the root document or an ADR. Inspect the implementation and tests for the current behavior.
2. List the affected readers and gaps. Update the language owner first when terminology changes, then decisions and architecture when responsibilities or trade-offs change. Update the public contract when a Host-facing behavior changes.
3. Write or update the package README as the entry point to its purpose, entry points, and relevant owners. Add task-oriented instructions under `docs/guides/` and link them from the relevant index. Put maintainer procedures under `docs/maintainers/`. Add migration guidance and changelog entries for breaks. Reuse the mapped owners instead of creating a separate glossary or architecture file for every folder.
4. Update links from indexes and nearby documentation after moves. Run `python3 scripts/check-docs.py` to check mapped README and owner files, collection indexes, and local links in navigation and managed guides. Resolve each reported gap, then run the applicable documentation tests and normal gates. The audit checks paths, not factual accuracy; verify claims and examples against code. Treat historical migration examples as historical, not current API claims.
