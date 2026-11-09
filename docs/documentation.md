# Documentation guide

Use this when adding, reviewing, moving, merging or deleting documentation. Start at the [documentation index](README.md) to find its existing owner.

## Document types and ownership

Each type answers a different question. Keep one owner for each fact and link to it from other documents.

| Type | Question it answers | Home and naming | Upkeep |
| --- | --- | --- | --- |
| Entry point | Where do I start? | Root README and this map; folder `README.md` indexes | Link to detail; avoid copying procedures |
| Usage guide | How do I do this on this checkout? | [guides/](guides/README.md), `subject.md`; portable Host instructions stay in [shipped skills](../wappa/cli/skills/) | Update with the implementation |
| Public contract | What can a Host rely on? | [public-contract.md](public-contract.md) | Update with every relevant behavior change |
| Migration guide | What must an existing Host change? | [migration/](migration/README.md), `VERSION.md` | Version-specific; preserve old upgrade paths |
| Release record | What shipped, and when? | [CHANGELOG.md](../CHANGELOG.md) | One entry per release; link required migrations |
| Platform reference | What does the Platform support or require? | [platforms/](platforms/README.md), `platform-topic.md` or shared `topic.md` | Stamp external facts with `checked_on`, source and limits |
| Verification record | What was observed in a particular test? | [verification/](verification/README.md), `YYMMDD-subject.md` | Preserve dated results and unverified cases |
| Maintainer procedure | How do we operate this repository? | [maintainers/](maintainers/), `subject.md` | Keep executable commands aligned with tooling |
| Backlog item | What remains to build? | [backlog/](backlog/README.md), state folders and their naming rules | Remove completed items after preserving durable knowledge |
| Historical request | What was requested or tried? | [tech-requests/](tech-requests/README.md), existing numbered records | Historical only; new work goes in backlog |
| DDD documentation | What are the language, boundaries and decisions? | Root and code-adjacent `CONTEXT.md` / `ARCHITECTURE.md`, [ADRs](adr/), [design sessions](design-sessions/) | Keep their established conventions |

## Authority and lifecycle

Current usage guides explain the public contract. Platform references supply external facts and verification records supply dated evidence. ADRs explain design decisions; the context docs own domain language. Historical requests and old release notes can describe APIs that were later removed. When documents disagree, inspect the implementation and current contract, correct the current guide, and retain the historical record's date and limitations.

A useful change leaves a short trail: implementation and contract → usage guide → release entry → migration guide when existing Hosts need action. Link the supporting verification record where a claim depends on live results. The release skill checks this migration decision for every version, including patches.

Before deleting a completed plan, move required upgrade instructions to its migration guide, reusable procedures to their usage guide, and live outcomes to a verification record. Preserve unresolved requirements in the active backlog. Delete duplicate prose after its unique information has a durable home; git history retains the original. Do not create another backlog, personal-doc folder, archive or session-summary collection.

## Writing and navigation rules

Use sentence-case headings, one prose paragraph per line, and repository-relative Markdown links. Link to a section when a large document owns the answer. Give a new document one type, audience and canonical home; use a short status note for historical or unverified content. Add it to its folder index in the same change. Avoid placeholders, generated summaries that restate the source, and copied constructor tables that drift from code.

Keep examples with their scaffold under `wappa/cli/examples/`. Shipped skills under `wappa/cli/skills/` must work after copying into a Host; they cannot depend on repository-only guides. Maintainer skills live under `.agents/skills/`, with `.claude/skills/` mirroring them. DDD files stay at their established paths. Check local links, documented Python and affected skill lanes before finishing a docs change.

## Package reading order

For each context declared in [CONTEXT-MAP.md](../CONTEXT-MAP.md), its README is the entry point. Read root agent instructions, the package README, its declared glossary, its architecture or owning ADR, and the relevant public contract before changing behavior. Then follow the source/test change chain linked by that package. Read large owners by headings and load only relevant sections.

A README answers what is here, who should read it and where to go next. `CONTEXT.md` defines language; `ARCHITECTURE.md` explains responsibilities and dependency direction. A local glossary or architecture is useful when local vocabulary or responsibilities need their own maintained explanation. Otherwise link the inherited owner explicitly, as the context map does for API, Connections and the Platform Registry. An adapter may need a focused README without becoming another bounded context.

`AGENTS.md` and `CODING_STANDARDS.md` are engineering policy; they are not domain models. Preserve their authority and use short conditional pointers to detailed workflows. Wappa's rules concern the messaging runtime and its Host boundary. Application business rules and RBAC belong in the consuming Host, so this repository needs no parallel business-rules or RBAC catalog.

## Review checklist

1. Identify the audience, question and owner before adding a file. Reuse an existing answer when its reader and task match.
2. Inspect code and tests before writing claims. A missing local file may be intentional inheritance; a stale claim needs correction even when its link works.
3. Give each maintained package or collection a reachable entry point. Link new guides from their folder index and update moved paths in readers and skills.
4. Preserve unique instructions, unresolved requirements and necessary evidence before merging or deletion. Search inbound references with `rg`, and retain version-specific migrations at their original paths.
5. Run `python3 scripts/check-docs.py` for declared-context coverage, local navigation links and collection indexes. It also reports unindexed documents and unrecognized collections so new material gets an explicit home. Run the affected documentation tests and skill lint/lane checks. The script does not prove external URLs, heading fragments, live behavior or factual correctness.

Done means each affected reader can reach the correct answer in order, the answer matches the implementation, necessary evidence survives, and checks pass. Reducing the file count alone does not establish better documentation.
