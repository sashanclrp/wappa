---
name: bump-version
description: Runs the end-of-session release workflow for the Wappa library — bumps the version, checks whether a migration guide is needed and creates it when required, refreshes CHANGELOG.md and the shipped Host skills, rebuilds the wheel, and creates a tagged commit. Use when the user says "bump version", "/bump-version", "release", "cut a release", "tag a new version", or asks to ship/publish the next version of wappa. Optionally runs the code-simplifier subagent first to clean up recently changed code before the release.
---

# bump-version

Release workflow for the Wappa library. The user runs this at the end of a working session when they're ready to ship the changes that just landed on `main`.

## Argument parsing

The user invokes this skill three ways:

| Invocation | Behavior |
|---|---|
| `/bump-version run code-simplifier` | Run code-simplifier first, then proceed with the release |
| `/bump-version don't run code-simplifier` (or `skip code-simplifier`) | Skip simplifier, go straight to release |
| `/bump-version` (no qualifier) | **Ask** the user whether to run code-simplifier before continuing |

Don't assume. If the user's invocation doesn't explicitly include "run code-simplifier" or "don't / skip / no code-simplifier", stop and ask once: *"Run code-simplifier first, or skip it?"* — then proceed based on the answer.

## Workflow

Execute the steps in this order. Each step depends on the previous one — don't parallelize.

### Step 0 — (optional) code-simplifier pass

Only if the user opted in. Spawn the `code-simplifier` subagent on the Sonnet model with this brief:

> Review the code changed in this session (git diff against the last release tag, or against `HEAD~N` covering the session's commits). Improve code quality, optimize where it helps, and tighten SOLID compliance. Do not introduce new features or change public behavior. Report what you changed.

After it returns, show the user a one-paragraph summary of what changed and **wait for explicit confirmation** before proceeding. The simplifier touches working code — the user must approve before we bake those edits into a release.

Use the Agent tool:
```
Agent(subagent_type="code-simplifier", model="sonnet", prompt="<the brief above>")
```

### Step 1 — Decide the new version

1. Read the current version from `pyproject.toml` (the `version = "..."` line near the top).
2. Look at `git log <last-tag>..HEAD` and the diff to judge bump type:
   - Breaking public API change → **major** (`X+1.0.0`)
   - New feature / additive change → **minor** (`0.X+1.0`)
   - Fix / docs / internal only → **patch** (`0.0.X+1`)
3. Tell the user the proposed new version and the reasoning in one line. Wait for confirmation before continuing.

### Step 2 — Delete `/dist`

```bash
rm -rf dist
```

If the directory doesn't exist, that's fine — keep going.

### Step 3 — Update `CHANGELOG.md`

First complete the migration-guide gate below, before writing the changelog or pruning backlog sources.

#### Migration-guide gate — every release

Review the full release diff and `git log <last-tag>..HEAD`, including any working-tree changes entering the release, against `docs/public-contract.md`, existing guides and completed backlog runbooks. Decide whether upgrading existing Host Applications needs code, configuration, data, deployment or operational action. Check every release, including patches; unchanged signatures and no data migration do not establish that no guide is needed.

- **Guide required:** renamed/removed APIs or serialized keys, changed defaults or observable behavior, changed environment variables or credentials, persistence/cache/namespace changes, cutover commands, or new operational requirements affecting existing Hosts. Optional new features alone do not require a guide unless upgrading changes an existing Host's behavior or obligations.
- **Guide not needed:** the diff establishes that existing Hosts can upgrade without adaptation or operational action. Record `Migration guide: not needed — <reason grounded in the release diff>`; create no placeholder guide. If impact is unclear, resolve it from the code and contract before proceeding.

When required, create or complete `docs/migration/<NEW_VERSION>.md` in the repository root (for example, `docs/migration/0.34.8.md`). Migration guides live in **`docs/migration/`**. Reuse an existing guide for this release, including one using a legacy filename such as `v0.34.3-from-0.34.2.md`; preserve historical filenames and links. Copy any needed upgrade instructions out of completed backlog items before Step 3b deletes them.

The guide must identify source and target versions, affected Hosts, each upgrade impact and the action it requires. Include before/after API, configuration or payload examples where relevant; ordered upgrade/cutover commands and prerequisites for operational changes; verification checks with expected results; and recovery/rollback limits where applicable. State explicitly when code or data migration is unnecessary despite a behavior change. Derive commands and claims from the implementation and existing runbooks; never invent tooling or promise safe rollback for irreversible changes.

Check each upgrade impact found in the diff against a concrete guide section, validate commands/examples against the implementation, and link the guide from this release's CHANGELOG entry using a repository-relative Markdown link. Add or update its entry in `docs/migration/README.md`, preserving existing entries and filenames. This gate passes only with an explicit no-guide rationale or a complete, verified guide and working links in the CHANGELOG and migration index. Do not build, commit or tag while a required guide is missing or incomplete.

#### Write the release entry

Open `CHANGELOG.md` and prepend a new entry above the current top section. Match the existing format the project uses (look at the most recent entry as a template). Typical structure:

```markdown
## [NEW_VERSION] - YYYY-MM-DD

<one-paragraph summary of what shipped>

### Added / Changed / Fixed / Removed
- bullet
- bullet
```

Source the bullets from `git log <last-tag>..HEAD --oneline` and the actual diff — don't fabricate. Only include user-visible changes; skip pure refactors unless they're notable.

### Step 3b — Prune the backlog

Delete the backlog items this release completes (per `docs/backlog/README.md`) and regenerate the backlog plan (`docs/backlog/BACKLOG-EXECUTION-PLAN.md`) so it lists every remaining top-level item in the drafts, pending and in_progress folders. Use `git rm` for deleted items; git history is the archive.

### Step 4 — Bump the version everywhere

Update the current package version references. At minimum:

- `pyproject.toml` — `version = "..."`
- `README.md` — the version badge (`img.shields.io/badge/version-X.Y.Z-...`)

Then sweep for stragglers:
```bash
grep -rn "<OLD_VERSION>" --include="*.toml" --include="*.md" --include="*.py" --include="*.cfg" .
```
Update hits that identify the current package version; skip unrelated coincidences like `python_version` or third-party dependencies. Preserve historical release references, including migration guide filenames, source and target versions, and examples. The README badge in particular has historically gone stale — always check it.

### Step 4b — Check the shipped Host skills

The wheel ships `wappa/cli/skills/`, and `wappa init` copies it into every new Host. Run `uv run pytest tests/test_shipped_skills.py -q`, then read this release's CHANGELOG "Breaking" lines against the skills: every renamed or removed API, new limit, new lane or closed known gap must already be reflected there (the `wappa-develop` skill, `references/shipped-skills.md`). Update the version the `wappa-apps` skill says it assumes. If anything is stale, fix it before building; a release never ships skills that teach a removed name.

### Step 5 — Build

```bash
uv build
```

This regenerates `dist/`. If the build fails, stop and report the error — don't proceed to commit.

### Step 6 — Commit and tag

```bash
git add -A
git commit -m "[REL] vNEW_VERSION — <one-line summary matching the CHANGELOG headline>"
git tag vNEW_VERSION
```

Match the project's existing release commit style (look at `git log --oneline | grep "^.* \[REL\]"` for examples — current convention is `[REL] vX.Y.Z — summary`).

Do **not** push, and do **not** publish to PyPI from here. Publishing is automated:
pushing the tag triggers `.github/workflows/publish.yml`, which rebuilds and
publishes to PyPI via Trusted Publishing (OIDC — no token). Tell the user the
commit and tag were created locally and that pushing the tag ships the release:

```bash
git push && git push --tags
```

Then they can watch the run under the repo's **Actions** tab. Never run
`uv publish` locally or read a PyPI token from `.env` — that path is deprecated in
favor of CI trusted publishing (see `docs/maintainers/publishing.md`).

## Why this order matters

- **Simplifier before everything** — its edits must land in the release commit, not as a follow-up.
- **Delete `/dist` before build** — stale artifacts from a previous version would otherwise ship inside the new wheel.
- **CHANGELOG before version bump** — the changelog entry references the new version number, so we need to know it; but we write the prose before the mechanical version-string sweep so we don't conflate the two.
- **Migration gate before backlog pruning and build** — preserve upgrade runbooks before deleting their source, and ship a verified, linked guide whenever existing Hosts need upgrade action.
- **Build before commit** — if the build is broken, we want to know before we've made a tagged commit that promises a working artifact. (The build here is a local sanity check; CI rebuilds from the tag before publishing.)
- **Tag at the end** — a tag is a public promise, and here it's also the publish trigger: pushing it makes CI ship to PyPI. Only create it once everything else is verified.

## What to report at the end

One short summary:
- New version
- Whether simplifier ran
- New CHANGELOG entry headline
- Migration-guide decision: path and CHANGELOG link when required, otherwise the reason no guide is needed
- Files touched by the version sweep
- Reminder: `git push && git push --tags` — pushing the tag triggers the CI
  workflow that publishes to PyPI (Trusted Publishing, no token). Nothing is
  published until the tag is pushed.

## Skill evaluation

Release scenarios and migration-gate assertions are in `evals/evals.json`.
