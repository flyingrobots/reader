# Reader documentation

This corpus describes how Reader works: its architecture, contracts, capabilities, limitations, and operating procedures.

- [Debate editions](debate-editions.md) — a newspaper front page, timeline and related views over ordinary articles.
- [Run an isolated debate](decisions/0023-isolated-debate.md) with standalone WASI participants.
- [Reader guide](guide/index.md) — short task pages for a new user, each done in the demo vault: first steps, the keyboard, layouts, margins, versions, search, the queue, voices, writing, the inbox, themes and phones.
- [Design and conventions](design.md) — structure, metadata, navigation, and implementation decisions.
- [Unwrapped reading copies](reading-copies.md) — wide-md setup, intake formatting, preservation, and recovery.
- [Operations](operations.md) — deposit, intake, verification, and recovery procedures.
- [Delivery integration](delivery.md) — MCP tools, skill, CLI, installation, receipt contract, and recovery.
- [Shared read receipts and Upkeep](engagement.md): participant state, unread discussion, turn-boundary intake, and recovery.
- [Filed-work curation queue](curation.md) — grouped source discovery, curator-specific dispositions, version changes and explicit coverage.
- [Shared highlights and discussion](annotations.md) — source anchors, replies, persistence, and CLI/MCP tools.
- [Portable local links](portable-links.md) — source-preserving GitHub and local-asset repairs.
- [Deterministic inbox runner](inbox-runner.md) — explicit Obsidian launch, deterministic controls, librarian judgment, and recovery.
- [Reader requests for comments](rfc/README.md) — proposals for work pages, attention, and edition-aware resume.
- [ADR 0001: Private-vault intake](decisions/0001-private-vault-intake.md) — accepted rationale for date repair, private filing and separate cloud consent; implementation pending.
- [ADR 0002: Keyboard feedback](decisions/0002-keyboard-feedback.md) — active sequences, inline completion and temporary command history.
- [ADR 0004: Unfinished key sequences do not time out](decisions/0004-sequences-do-not-time-out.md) — a started sequence waits for its next key or Escape.
- [ADR 0005: Vault resolution order](decisions/0005-vault-resolution-order.md) — `--root`, `READER_ROOT`, a user-level default, then the checkout binding.
- [ADR 0008 on deterministic inbox filing](decisions/0008-deterministic-intake-classification.md) — when document metadata, excerpts or a local text sample suffice for filing.
- [ADR 0017 on models by task](decisions/0017-models-by-task.md) — how each model call inherits or overrides a selection.
- [ADR 0019 on debate editions](decisions/0019-debate-editions.md) — keep the selected article and its receipts in the standard viewer.
- [Obsidian Reader sidebar](obsidian-plugin.md) — relationships, dates, filtering, library search, read-aloud, installation, and recovery.
- [Demo vault](demo.md) — `reader demo`: a disposable example vault with public-domain texts, scripted voices and every feature seeded.
- [`reader doctor`](doctor.md) — what is installed, what each missing part disables and how to repair it; check identifiers and the JSON schema.
- [Library website](web.md) — the reference for the web reader: local dashboard, Vim navigation, two-page reading, automatic bookmarks and shared margins.
- [Managed container runtime primitives](container-runtime.md) — storage ownership, supervision, accounting and current integration boundary.
- [GitHub devcontainer discovery](devcontainer-discovery.md) — pinned read-only configuration discovery, error boundaries and current runner limitations.
- [Stray work report](stray-work.md) — finished work not yet on `origin/main`, and which branches and worktrees can safely go.
- [Library charts](library-charts.md) — arrival calendar, reading by topic, and zoomable shelves.
- [Admin documentation](admin-documentation.md) — the Docs sheet, page references, heading links and saved positions.
- [Indexes technical reference](topics/indexes.md) — storage, schemas, extraction, models, determinism, guards, dashboard actions, measurements, jobs and recovery.
- [Reader Admin design sheets](admin-design/index.md) — each Admin page's focused activity, layout, shadcn composition through the atomic tiers, states and test hooks.
- [Reader page design sheets](ui-design/index.md) — Search, the reading queue, the Theme Editor, chat, the prompt card and What changed, and an audit of the plain-JavaScript surfaces.
- [Library search](search.md) — CLI/MCP search, source reading, indexing, local model setup, and recovery.
- [Versioned document metadata](metadata.md) — frontmatter schema, Obsidian placeholders, SQL mirror, migration, and validation.
- [Capabilities and boundaries](capabilities.md) — supported behavior and operational limits.
- [Filing issues](issues.md) — issue types, templates, Taskalisk frontmatter and the dependency graph.
- [Contributing and releases](../CONTRIBUTING.md) — the `## Changelog` section of a pull request, the CI guard on `CHANGELOG.md`, and the Release workflow.
- [Running tests in the sandbox](testing.md) — `scripts/test_jail.py`: what every test run may read, write, reach and start, the canaries that prove it, and the updater's sandboxed smoke step.
- [Librarian instructions](../AGENTS.md) — the standing agent mandate.

Future work belongs in the [roadmap](../ROADMAP.md). Intake, reading, maintenance, and validation history belong in `activity/` in the private vault. Keep those records outside `docs/`.

Open `library/index.md` in your private vault to read cataloged material.

Code and content are separate repositories. Start with [separate-vault setup](separate-vault.md); `$READER_ROOT` in command examples means the private vault path.

- [Article quizzes](quizzes.md) — generation, evidence, edition handling, results, runtime and API contracts.
- [Writing prompts](writing-prompts.md) — questions, Scratch responses, preserved notebook versions and article-chat replies.
- [Server port: surface inventory](port/surface.md) — every route, tool, flag, vault file, process and dependency the Python server exposes, generated by `scripts/port_inventory.py`.
- [Server port: plan](port/plan.md) — the TypeScript port's runtime, libraries, strangler migration, ordered PRs and the `tests/contract/` conformance suite that gates them.
- [Server port: the TypeScript package](port/server-package.md) — `server/`, its packed-install test, Node versions, and the lock adapter that shares `flock` locks with Python.

- [Bounded reading and acquisition](bounded-reading.md) — finite vault-only selection, restricted notes runner, demo exclusion and separately authorized promotion.

- [Reader marks](branding.md) — the homepage wordmark and optional theme-aware circular SVG, shape provenance and regeneration.
