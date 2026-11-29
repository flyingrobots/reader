# Reader roadmap

GitHub issues are the executable task plans. Their first fenced YAML block, using `issue-dag/2`, owns dependencies; milestones group outcomes and do not add blocking edges. This page is a generated view with a short priority guide, not a second tracker.

The current plan contains **119 tasks and 15 containers**, with **435 estimated hours of active work and 8 hours of explicitly deferred work**. Estimates describe scoped engineering effort, not delivery dates or commitments. Source and issue review used `main` at `2a4381a`; the graph below was compiled from live GitHub issue bodies. This agent-written plan is ready for maintainer review.

## Milestones and priority

Start with reliability and safe operation. Reading improvements can proceed in parallel where the issue graph permits. Search/model foundations are explicit decisions or contracts before their consumers. The ordering below expresses product priority; it does not force every task in one milestone to wait for an entire earlier milestone.

| Milestone | Tasks | Estimated hours | Completion theme |
| --- | ---: | ---: | --- |
| [Reliable verification and runtime](https://github.com/flyingrobots/reader/milestone/1) | 31 | 102 | Trustworthy browser checks, bounded workers and reproducible lifecycle/reading fixes. |
| [Safe intake and administration](https://github.com/flyingrobots/reader/milestone/2) | 21 | 73 | Durable post-intake indexing, honest coding-job contracts and usable Admin state. |
| [Reading and navigation](https://github.com/flyingrobots/reader/milestone/3) | 24 | 81 | Readable layouts, predictable focus and commands, and useful media/code rendering. |
| [Search and provenance](https://github.com/flyingrobots/reader/milestone/4) | 11 | 49 | Exact source coordinates, verified citation records, search facets and portable exports. |
| [Local models and writing tools](https://github.com/flyingrobots/reader/milestone/5) | 21 | 96 | Bounded provider/editor integrations and explicit claims/debate contracts. |
| [Distribution and integrations](https://github.com/flyingrobots/reader/milestone/6) | 8 | 34 | Reproducible demo images, service updates and companion installation. |
| [Later: deferred options](https://github.com/flyingrobots/reader/milestone/7) | 3 | 8 | Retain proposals without scheduling implementation. |

A useful first batch is [fixture cleanup coverage](https://github.com/flyingrobots/reader/issues/75), [pinned calendar clocks](https://github.com/flyingrobots/reader/issues/162), [host-wide validation admission](https://github.com/flyingrobots/reader/issues/317), and [browser CI](https://github.com/flyingrobots/reader/issues/290). Choose a worker count that fits actual resource admission; the graph's parallel width is not a recommendation to launch that many agents.

Next, prioritize [durable post-intake indexing](https://github.com/flyingrobots/reader/issues/309) and [inbox bulk actions](https://github.com/flyingrobots/reader/issues/244). Settle [citation coordinates](https://github.com/flyingrobots/reader/issues/127) and [coding-job disclosure](https://github.com/flyingrobots/reader/issues/185) before their dependent implementations. These are triage priorities, not implementation started by this document.

## Dependency contracts

The longest currently estimated chain is **25 hours**: [claims contract #343](https://github.com/flyingrobots/reader/issues/343) → [source assembler #345](https://github.com/flyingrobots/reader/issues/345) → [identity cache #346](https://github.com/flyingrobots/reader/issues/346) → [proposal runner #347](https://github.com/flyingrobots/reader/issues/347) → either [consensus #348](https://github.com/flyingrobots/reader/issues/348) or [local-model evaluation #349](https://github.com/flyingrobots/reader/issues/349). The corpus task is an additional prerequisite of the final two outcomes. Human review and decision waits are not included in these effort estimates.

Other material chains are the prose output bound → unsaved-text endpoint → scratch decorations/lint; verified citation records → attribution/occurrence display; the server indexing pipeline → its UI; and the demo image contract → release publication. The graph records their exact issue numbers below.

No edge is added merely for shared source files, a common milestone, or a runtime lock. In particular, incremental index receipts (#212) do not block the post-intake pipeline (#309), which may use current full-scan indexers. The two citation-coordinate approaches are alternatives: #127 must choose a contract before #128 runs. If that decision rejects the runtime resolver, close or rescope #128 and rewire its navigation consumer before dispatch.

## Limits and deferred scope

- [#25](https://github.com/flyingrobots/reader/issues/25), [#27](https://github.com/flyingrobots/reader/issues/27), and [#28](https://github.com/flyingrobots/reader/issues/28) retain the maintainer's deferment, use `.status: blocked`, and are excluded from dispatch. A milestone does not resume them.
- [#190](https://github.com/flyingrobots/reader/issues/190) retains an existing exactly-one sandbox-run authorization. Its first step is to reconcile whether that allowance was already consumed; this roadmap grants no extra real run.
- The graph has 88 isolated tasks and edge density below Taskalisk's advisory band. Many are distinct UI defects or tests, but absence of an edge is not proof of independence. Recheck contracts when dispatching; add a demonstrated prerequisite rather than inventing edges to improve a metric.
- Triage inspected all 84 original open issues, their comments and relevant source. It did not reproduce every reported bug. Issues without closure evidence stay open; their task must establish current RED evidence before a repair.
- [Unscheduled design considerations](planning/roadmap.md) and the broader [TypeScript port plan](docs/port/plan.md) remain outside these estimates unless represented by a listed issue. Physical-device acceptance and unapproved storage/watcher proposals are not silently counted as scheduled work.

## Refresh this view

Run the installed Taskalisk helper from this checkout with `--from-github --emit-roadmap`. Require a successful `taskalisk.plan` and final `parley.end` before replacing the generated block. Recompute milestone task totals and effort estimates from the same issue snapshot when scope changes. The source of truth remains GitHub, and completed work belongs in release/activity records rather than this roadmap.

<details>
<summary>Full Taskalisk graph, execution waves and issue inventory</summary>

<!-- BEGIN GENERATED ISSUE DAG (taskalisk --emit-roadmap; do not edit by hand) -->

Compiled from issue frontmatter (`issue-dag/2`), home `flyingrobots/reader`, roots `all open home issues`. Artifact hash `fc8e94c36d000410`. Regenerate with `taskalisk.py --from-github [--root <ref>] --emit-roadmap`.

## DAG Structural Health

| Metric | Value |
| --- | --- |
| Open nodes | 119 |
| Reduced edges (raw) | 24 (25) |
| Edge density | 0.0034 (outside band 0.01–0.50) |
| Max parallel width | 98 |
| Critical path (5) | flyingrobots/reader#343 → flyingrobots/reader#345 → flyingrobots/reader#346 → flyingrobots/reader#347 → flyingrobots/reader#349 |
| Isolated nodes | 88 |
| Containers excluded | flyingrobots/reader#24, flyingrobots/reader#26, flyingrobots/reader#32, flyingrobots/reader#86, flyingrobots/reader#90, flyingrobots/reader#125, flyingrobots/reader#129, flyingrobots/reader#132, flyingrobots/reader#182, flyingrobots/reader#186, flyingrobots/reader#187, flyingrobots/reader#188, flyingrobots/reader#213, flyingrobots/reader#217, flyingrobots/reader#240 |

## Ranked Open Frontier (Wave 0)

| Rank | Score | Issue | Title | Status | Unblocks | Depth | Resources | Directly unlocks |
| ---: | ---: | --- | --- | --- | ---: | ---: | --- | --- |
| 1 | 652 | [flyingrobots/reader#343](https://github.com/flyingrobots/reader/issues/343) | Claims: define the extraction schema and deterministic validity rules | open | 6 | 5 | — | flyingrobots/reader#344, flyingrobots/reader#345 |
| 2 | 331 | [flyingrobots/reader#169](https://github.com/flyingrobots/reader/issues/169) | Prose: a full 512 KiB request can exceed the 16 MiB Colorful output cap | open | 3 | 3 | — | flyingrobots/reader#358 |
| 3 | 323 | [flyingrobots/reader#335](https://github.com/flyingrobots/reader/issues/335) | Citations: validate and persist source-bound citation records | open | 3 | 2 | — | flyingrobots/reader#336, flyingrobots/reader#337, flyingrobots/reader#338 |
| 4 | 231 | [flyingrobots/reader#127](https://github.com/flyingrobots/reader/issues/127) | Decision: choose the exact source-coordinate contract for citations | open | 2 | 3 | — | flyingrobots/reader#128 |
| 5 | 231 | [flyingrobots/reader#330](https://github.com/flyingrobots/reader/issues/330) | Debate: run one bounded isolated round sequence without a daemon | open | 2 | 3 | — | flyingrobots/reader#331 |
| 6 | 222 | [flyingrobots/reader#185](https://github.com/flyingrobots/reader/issues/185) | Coding jobs: make the host-folder and credential claims true, or narrow them | open | 2 | 2 | — | flyingrobots/reader#323, flyingrobots/reader#324 |
| 7 | 121 | [flyingrobots/reader#309](https://github.com/flyingrobots/reader/issues/309) | Resume post-intake index stages on the server | open | 1 | 2 | — | flyingrobots/reader#310 |
| 8 | 121 | [flyingrobots/reader#350](https://github.com/flyingrobots/reader/issues/350) | Reading: provide a source-bound connection form | open | 1 | 2 | — | flyingrobots/reader#351 |
| 9 | 121 | [flyingrobots/reader#353](https://github.com/flyingrobots/reader/issues/353) | Discussion: list unread threads across the library within bounds | open | 1 | 2 | — | flyingrobots/reader#354 |
| 10 | 121 | [flyingrobots/reader#360](https://github.com/flyingrobots/reader/issues/360) | Demo: package an offline non-root Reader container | open | 1 | 2 | — | flyingrobots/reader#96 |
| 11 | 10 | [flyingrobots/reader#103](https://github.com/flyingrobots/reader/issues/103) | Companions: optional confirmed run of AI-TTS's own installer | open | 0 | 1 | — | — |
| 12 | 10 | [flyingrobots/reader#109](https://github.com/flyingrobots/reader/issues/109) | Add a devcontainer and an "Open in GitHub Codespaces" button that runs reader demo | open | 0 | 1 | — | — |
| 13 | 10 | [flyingrobots/reader#112](https://github.com/flyingrobots/reader/issues/112) | Flatten Obsidian embeds in exports (reading pack, static demo) from the /api/embeds tree | open | 0 | 1 | — | — |
| 14 | 10 | [flyingrobots/reader#113](https://github.com/flyingrobots/reader/issues/113) | Resolve ambiguous wikilink and embed names like Obsidian (same folder, then shortest path) | open | 0 | 1 | — | — |
| 15 | 10 | [flyingrobots/reader#115](https://github.com/flyingrobots/reader/issues/115) | Audio and video embeds (!\[\[clip.mp3\]\], !\[\[talk.mp4\]\]) as players | open | 0 | 1 | — | — |
| 16 | 10 | [flyingrobots/reader#120](https://github.com/flyingrobots/reader/issues/120) | Article art kill switch measures CPU submit time, not GPU time | open | 0 | 1 | — | — |
| 17 | 10 | [flyingrobots/reader#121](https://github.com/flyingrobots/reader/issues/121) | Article art: WebGL-less still image is captured in whichever theme first drew it | open | 0 | 1 | — | — |
| 18 | 10 | [flyingrobots/reader#122](https://github.com/flyingrobots/reader/issues/122) | Article art: a per-voice read-only argv for art commissions | open | 0 | 1 | — | — |
| 19 | 10 | [flyingrobots/reader#130](https://github.com/flyingrobots/reader/issues/130) | Deterministic closed-class prose syntax highlighting in Journal Desk (RW-39 + Colorful Language) | open | 0 | 1 | — | — |
| 20 | 10 | [flyingrobots/reader#137](https://github.com/flyingrobots/reader/issues/137) | First open still waits on /api/changes; insert the change banner late like the version chip | open | 0 | 1 | — | — |
| 21 | 10 | [flyingrobots/reader#139](https://github.com/flyingrobots/reader/issues/139) | Browse navigation author and inbox runner prompt still default to a deployment-specific librarian name | open | 0 | 1 | — | — |
| 22 | 10 | [flyingrobots/reader#140](https://github.com/flyingrobots/reader/issues/140) | Flaky: test_chats.py::test_listening_checks_run_after_the_exchange_in_order_one_at_a_time under full pytest load | open | 0 | 1 | — | — |
| 23 | 10 | [flyingrobots/reader#141](https://github.com/flyingrobots/reader/issues/141) | Flaky: tests/web_prose.cjs (DOM-unchanged check at line 86, PDF settle at line 168) on main | open | 0 | 1 | — | — |
| 24 | 10 | [flyingrobots/reader#143](https://github.com/flyingrobots/reader/issues/143) | Smooth scrolling: bookmark restore and heading links land off-target on long documents | open | 0 | 1 | — | — |
| 25 | 10 | [flyingrobots/reader#144](https://github.com/flyingrobots/reader/issues/144) | Static demo: show the export date where the magazine says "this week" | open | 0 | 1 | — | — |
| 26 | 10 | [flyingrobots/reader#148](https://github.com/flyingrobots/reader/issues/148) | Flaky: tests/web_art.cjs 'a heavy scene keeps 8 fps or becomes a still' fails in isolation on main | open | 0 | 1 | — | — |
| 27 | 10 | [flyingrobots/reader#150](https://github.com/flyingrobots/reader/issues/150) | Remote delivery: ssh-agent offers another key first, so the gate never runs | open | 0 | 1 | — | — |
| 28 | 10 | [flyingrobots/reader#158](https://github.com/flyingrobots/reader/issues/158) | Smooth scrolling can stall short after the page grows mid-glide (scrollbar drag) | open | 0 | 1 | — | — |
| 29 | 10 | [flyingrobots/reader#16](https://github.com/flyingrobots/reader/issues/16) | voice_runner duplicates supervision patterns from inbox_runner | open | 0 | 1 | — | — |
| 30 | 10 | [flyingrobots/reader#161](https://github.com/flyingrobots/reader/issues/161) | browse: the 32 MiB metadata budget is reached by ~2,000 long documents, far below the 10,000-work limit | open | 0 | 1 | — | — |
| 31 | 10 | [flyingrobots/reader#162](https://github.com/flyingrobots/reader/issues/162) | Some calendar timestamps bypass reader_mcp.clock, so READER_TEST_CLOCK cannot pin them | open | 0 | 1 | — | — |
| 32 | 10 | [flyingrobots/reader#163](https://github.com/flyingrobots/reader/issues/163) | index: frontmatter is parsed twice by the pure-Python YAML loader; most of keyword indexing time | open | 0 | 1 | — | — |
| 33 | 10 | [flyingrobots/reader#167](https://github.com/flyingrobots/reader/issues/167) | web_versions_late: a late version timeline restores Paragraph 20 about 95 px from a quick one | open | 0 | 1 | — | — |
| 34 | 10 | [flyingrobots/reader#172](https://github.com/flyingrobots/reader/issues/172) | Docs: what a coding job does to your repository, GitHub account and model provider, and how to set one up | open | 0 | 1 | — | — |
| 35 | 10 | [flyingrobots/reader#176](https://github.com/flyingrobots/reader/issues/176) | Reader Admin: choosing the open section returns to its list and its top | open | 0 | 1 | — | — |
| 36 | 10 | [flyingrobots/reader#177](https://github.com/flyingrobots/reader/issues/177) | Reader Admin: remove the remaining user-visible "Behind the scenes" labels | open | 0 | 1 | — | — |
| 37 | 10 | [flyingrobots/reader#18](https://github.com/flyingrobots/reader/issues/18) | Local-model: verify lms CLI JSON shapes against the real CLI | open | 0 | 1 | — | — |
| 38 | 10 | [flyingrobots/reader#183](https://github.com/flyingrobots/reader/issues/183) | Docs: Reader Admin and coding-job reference matches the shipped behaviour | open | 0 | 1 | — | — |
| 39 | 10 | [flyingrobots/reader#189](https://github.com/flyingrobots/reader/issues/189) | Contract: pin populated coding-job, repository and LLM-log shapes | open | 0 | 1 | — | — |
| 40 | 10 | [flyingrobots/reader#190](https://github.com/flyingrobots/reader/issues/190) | Validate one authorized coding job against the sandbox repository | open | 0 | 1 | — | — |
| 41 | 10 | [flyingrobots/reader#211](https://github.com/flyingrobots/reader/issues/211) | Bound freshness probe lock waits so one audit cannot monopolize maintenance | open | 0 | 1 | — | — |
| 42 | 10 | [flyingrobots/reader#212](https://github.com/flyingrobots/reader/issues/212) | Use Git checkpoints and per-index build receipts for cheap durable freshness | open | 0 | 1 | — | — |
| 43 | 10 | [flyingrobots/reader#218](https://github.com/flyingrobots/reader/issues/218) | Bug: Make Find reveal the selected article passage | open | 0 | 1 | — | — |
| 44 | 10 | [flyingrobots/reader#219](https://github.com/flyingrobots/reader/issues/219) | Feature: Keep all article words at readable contrast | open | 0 | 1 | — | — |
| 45 | 10 | [flyingrobots/reader#22](https://github.com/flyingrobots/reader/issues/22) | Editorial pass needed on CHANGELOG.md and docs/web.md after mechanical merges | open | 0 | 1 | — | — |
| 46 | 10 | [flyingrobots/reader#220](https://github.com/flyingrobots/reader/issues/220) | Feature: Give File Explorer the full phone width | open | 0 | 1 | — | — |
| 47 | 10 | [flyingrobots/reader#221](https://github.com/flyingrobots/reader/issues/221) | Feature: Keep Search status readable on phones | open | 0 | 1 | — | — |
| 48 | 10 | [flyingrobots/reader#223](https://github.com/flyingrobots/reader/issues/223) | Feature: Keep full run names readable in LLM logs | open | 0 | 1 | — | — |
| 49 | 10 | [flyingrobots/reader#224](https://github.com/flyingrobots/reader/issues/224) | Feature: Bring article text closer to its title and metadata | open | 0 | 1 | — | — |
| 50 | 10 | [flyingrobots/reader#225](https://github.com/flyingrobots/reader/issues/225) | Feature: Size Admin content and reference by available width | open | 0 | 1 | — | — |
| 51 | 10 | [flyingrobots/reader#227](https://github.com/flyingrobots/reader/issues/227) | Feature: Show where secondary panes can scroll | open | 0 | 1 | — | — |
| 52 | 10 | [flyingrobots/reader#228](https://github.com/flyingrobots/reader/issues/228) | Feature: Use shared focus and transition rules for controls | open | 0 | 1 | — | — |
| 53 | 10 | [flyingrobots/reader#229](https://github.com/flyingrobots/reader/issues/229) | Feature: Give panel feedback states consistent spacing | open | 0 | 1 | — | — |
| 54 | 10 | [flyingrobots/reader#231](https://github.com/flyingrobots/reader/issues/231) | Download a complete companion bundle with original paths and receipt | open | 0 | 1 | — | — |
| 55 | 10 | [flyingrobots/reader#233](https://github.com/flyingrobots/reader/issues/233) | Two-page PDF reading keeps the title block, so pages get about 27% less height than Markdown | open | 0 | 1 | — | — |
| 56 | 10 | [flyingrobots/reader#235](https://github.com/flyingrobots/reader/issues/235) | Inbox: show a provider retry time when a quota response supplies one | open | 0 | 1 | — | — |
| 57 | 10 | [flyingrobots/reader#241](https://github.com/flyingrobots/reader/issues/241) | Bookmark inside a long callout restores too far back | open | 0 | 1 | — | — |
| 58 | 10 | [flyingrobots/reader#243](https://github.com/flyingrobots/reader/issues/243) | web_page_review: queue panel intermittently never opens | open | 0 | 1 | — | — |
| 59 | 10 | [flyingrobots/reader#244](https://github.com/flyingrobots/reader/issues/244) | Inbox: show waiting arrivals in a selectable data table with bulk actions | open | 0 | 1 | — | — |
| 60 | 10 | [flyingrobots/reader#25](https://github.com/flyingrobots/reader/issues/25) | Sync registers across devices | blocked | 0 | 1 | — | — |
| 61 | 10 | [flyingrobots/reader#27](https://github.com/flyingrobots/reader/issues/27) | Deferred decision: allow voices to use existing reading suggestions | blocked | 0 | 1 | — | — |
| 62 | 10 | [flyingrobots/reader#28](https://github.com/flyingrobots/reader/issues/28) | Deferred decision: retain additional per-turn trace references | blocked | 0 | 1 | — | — |
| 63 | 10 | [flyingrobots/reader#290](https://github.com/flyingrobots/reader/issues/290) | CI does not run the browser suites | open | 0 | 1 | — | — |
| 64 | 10 | [flyingrobots/reader#311](https://github.com/flyingrobots/reader/issues/311) | Calibrate current coding-job execution guards | open | 0 | 1 | — | — |
| 65 | 10 | [flyingrobots/reader#312](https://github.com/flyingrobots/reader/issues/312) | Exercise the coding-job read-only stream contract | open | 0 | 1 | — | — |
| 66 | 10 | [flyingrobots/reader#313](https://github.com/flyingrobots/reader/issues/313) | Verify pytest selection reaches the validation worker | open | 0 | 1 | — | — |
| 67 | 10 | [flyingrobots/reader#314](https://github.com/flyingrobots/reader/issues/314) | Page coding-job queries from a durable index | open | 0 | 1 | — | — |
| 68 | 10 | [flyingrobots/reader#315](https://github.com/flyingrobots/reader/issues/315) | Seek LLM log inventory cursors without rescanning history | open | 0 | 1 | — | — |
| 69 | 10 | [flyingrobots/reader#316](https://github.com/flyingrobots/reader/issues/316) | Bound coding-job transient scratch retention | open | 0 | 1 | — | — |
| 70 | 10 | [flyingrobots/reader#317](https://github.com/flyingrobots/reader/issues/317) | Serialize validation workers across checkouts | open | 0 | 1 | — | — |
| 71 | 10 | [flyingrobots/reader#318](https://github.com/flyingrobots/reader/issues/318) | Reject pytest options in positional test selectors | open | 0 | 1 | — | — |
| 72 | 10 | [flyingrobots/reader#319](https://github.com/flyingrobots/reader/issues/319) | Surface coding jobs needing reconciliation in Admin Attention | open | 0 | 1 | — | — |
| 73 | 10 | [flyingrobots/reader#320](https://github.com/flyingrobots/reader/issues/320) | Preserve the selected artifact preview size during job events | open | 0 | 1 | — | — |
| 74 | 10 | [flyingrobots/reader#321](https://github.com/flyingrobots/reader/issues/321) | Refresh active coding-job rows automatically | open | 0 | 1 | — | — |
| 75 | 10 | [flyingrobots/reader#322](https://github.com/flyingrobots/reader/issues/322) | Refresh prompt actions when a tab regains focus | open | 0 | 1 | — | — |
| 76 | 10 | [flyingrobots/reader#325](https://github.com/flyingrobots/reader/issues/325) | Reading position: distinguish consecutive embeds in one paragraph | open | 0 | 1 | — | — |
| 77 | 10 | [flyingrobots/reader#326](https://github.com/flyingrobots/reader/issues/326) | Reading position: exclude embedded blocks from table bookmark restoration | open | 0 | 1 | — | — |
| 78 | 10 | [flyingrobots/reader#327](https://github.com/flyingrobots/reader/issues/327) | Reading position: keep a no-H1 document at its top when it starts with an embed | open | 0 | 1 | — | — |
| 79 | 10 | [flyingrobots/reader#328](https://github.com/flyingrobots/reader/issues/328) | Reading position: preserve a table passage across scroll and spread layouts | open | 0 | 1 | — | — |
| 80 | 10 | [flyingrobots/reader#329](https://github.com/flyingrobots/reader/issues/329) | Reading position: cover the review’s surviving invariant mutations | open | 0 | 1 | — | — |
| 81 | 10 | [flyingrobots/reader#333](https://github.com/flyingrobots/reader/issues/333) | Code highlighting: load bounded C++ syntax support | open | 0 | 1 | — | — |
| 82 | 10 | [flyingrobots/reader#334](https://github.com/flyingrobots/reader/issues/334) | Code highlighting: lazy-load GraphQL embedded languages | open | 0 | 1 | — | — |
| 83 | 10 | [flyingrobots/reader#339](https://github.com/flyingrobots/reader/issues/339) | Search: save reusable queries in the vault | open | 0 | 1 | — | — |
| 84 | 10 | [flyingrobots/reader#340](https://github.com/flyingrobots/reader/issues/340) | Search: find margin threads through a dedicated facet | open | 0 | 1 | — | — |
| 85 | 10 | [flyingrobots/reader#341](https://github.com/flyingrobots/reader/issues/341) | Local models: schedule optional idle runs under GPU courtesy | open | 0 | 1 | — | — |
| 86 | 10 | [flyingrobots/reader#342](https://github.com/flyingrobots/reader/issues/342) | Chat: use an optional local classifier before expensive listening checks | open | 0 | 1 | — | — |
| 87 | 10 | [flyingrobots/reader#352](https://github.com/flyingrobots/reader/issues/352) | Keyboard: address a voice with the chat command | open | 0 | 1 | — | — |
| 88 | 10 | [flyingrobots/reader#355](https://github.com/flyingrobots/reader/issues/355) | Keyboard: open a named edition directly | open | 0 | 1 | — | — |
| 89 | 10 | [flyingrobots/reader#356](https://github.com/flyingrobots/reader/issues/356) | Keyboard: retain the tab jump list across reloads | open | 0 | 1 | — | — |
| 90 | 10 | [flyingrobots/reader#357](https://github.com/flyingrobots/reader/issues/357) | Keyboard: register CHAT as an explicit keymap mode | open | 0 | 1 | — | — |
| 91 | 10 | [flyingrobots/reader#37](https://github.com/flyingrobots/reader/issues/37) | Service updater: sync Python dependencies for the live worktree | open | 0 | 1 | — | — |
| 92 | 10 | [flyingrobots/reader#38](https://github.com/flyingrobots/reader/issues/38) | Service: verify restart --detach survives launchd's job teardown; consider an updater-driven restart | open | 0 | 1 | — | — |
| 93 | 10 | [flyingrobots/reader#44](https://github.com/flyingrobots/reader/issues/44) | idea: prose colors' open-class roles are nearly empty because Colorful's seed lexicon has 16 words | open | 0 | 1 | — | — |
| 94 | 10 | [flyingrobots/reader#59](https://github.com/flyingrobots/reader/issues/59) | Investigate nested Versions/comparison Escape behavior | open | 0 | 1 | — | — |
| 95 | 10 | [flyingrobots/reader#75](https://github.com/flyingrobots/reader/issues/75) | Tests: lock in browser fixture cleanup on SIGTERM | open | 0 | 1 | — | — |
| 96 | 10 | [flyingrobots/reader#83](https://github.com/flyingrobots/reader/issues/83) | Local model: per-provider model metadata (context length, type) instead of name heuristics | open | 0 | 1 | — | — |
| 97 | 10 | [flyingrobots/reader#94](https://github.com/flyingrobots/reader/issues/94) | idea: reader demo could show the inbox runner and local model with labeled stand-ins | open | 0 | 1 | — | — |
| 98 | 10 | [flyingrobots/reader#99](https://github.com/flyingrobots/reader/issues/99) | Render file:// links that point inside the vault as working vault links | open | 0 | 1 | — | — |

### Conflict-Free git-locks Batch

- [flyingrobots/reader#343](https://github.com/flyingrobots/reader/issues/343) Claims: define the extraction schema and deterministic validity rules — no resources
- [flyingrobots/reader#169](https://github.com/flyingrobots/reader/issues/169) Prose: a full 512 KiB request can exceed the 16 MiB Colorful output cap — no resources
- [flyingrobots/reader#335](https://github.com/flyingrobots/reader/issues/335) Citations: validate and persist source-bound citation records — no resources
- [flyingrobots/reader#127](https://github.com/flyingrobots/reader/issues/127) Decision: choose the exact source-coordinate contract for citations — no resources
- [flyingrobots/reader#330](https://github.com/flyingrobots/reader/issues/330) Debate: run one bounded isolated round sequence without a daemon — no resources
- [flyingrobots/reader#185](https://github.com/flyingrobots/reader/issues/185) Coding jobs: make the host-folder and credential claims true, or narrow them — no resources
- [flyingrobots/reader#309](https://github.com/flyingrobots/reader/issues/309) Resume post-intake index stages on the server — no resources
- [flyingrobots/reader#350](https://github.com/flyingrobots/reader/issues/350) Reading: provide a source-bound connection form — no resources
- [flyingrobots/reader#353](https://github.com/flyingrobots/reader/issues/353) Discussion: list unread threads across the library within bounds — no resources
- [flyingrobots/reader#360](https://github.com/flyingrobots/reader/issues/360) Demo: package an offline non-root Reader container — no resources
- [flyingrobots/reader#103](https://github.com/flyingrobots/reader/issues/103) Companions: optional confirmed run of AI-TTS's own installer — no resources
- [flyingrobots/reader#109](https://github.com/flyingrobots/reader/issues/109) Add a devcontainer and an "Open in GitHub Codespaces" button that runs reader demo — no resources
- [flyingrobots/reader#112](https://github.com/flyingrobots/reader/issues/112) Flatten Obsidian embeds in exports (reading pack, static demo) from the /api/embeds tree — no resources
- [flyingrobots/reader#113](https://github.com/flyingrobots/reader/issues/113) Resolve ambiguous wikilink and embed names like Obsidian (same folder, then shortest path) — no resources
- [flyingrobots/reader#115](https://github.com/flyingrobots/reader/issues/115) Audio and video embeds (!\[\[clip.mp3\]\], !\[\[talk.mp4\]\]) as players — no resources
- [flyingrobots/reader#120](https://github.com/flyingrobots/reader/issues/120) Article art kill switch measures CPU submit time, not GPU time — no resources
- [flyingrobots/reader#121](https://github.com/flyingrobots/reader/issues/121) Article art: WebGL-less still image is captured in whichever theme first drew it — no resources
- [flyingrobots/reader#122](https://github.com/flyingrobots/reader/issues/122) Article art: a per-voice read-only argv for art commissions — no resources
- [flyingrobots/reader#130](https://github.com/flyingrobots/reader/issues/130) Deterministic closed-class prose syntax highlighting in Journal Desk (RW-39 + Colorful Language) — no resources
- [flyingrobots/reader#137](https://github.com/flyingrobots/reader/issues/137) First open still waits on /api/changes; insert the change banner late like the version chip — no resources
- [flyingrobots/reader#139](https://github.com/flyingrobots/reader/issues/139) Browse navigation author and inbox runner prompt still default to a deployment-specific librarian name — no resources
- [flyingrobots/reader#140](https://github.com/flyingrobots/reader/issues/140) Flaky: test_chats.py::test_listening_checks_run_after_the_exchange_in_order_one_at_a_time under full pytest load — no resources
- [flyingrobots/reader#141](https://github.com/flyingrobots/reader/issues/141) Flaky: tests/web_prose.cjs (DOM-unchanged check at line 86, PDF settle at line 168) on main — no resources
- [flyingrobots/reader#143](https://github.com/flyingrobots/reader/issues/143) Smooth scrolling: bookmark restore and heading links land off-target on long documents — no resources
- [flyingrobots/reader#144](https://github.com/flyingrobots/reader/issues/144) Static demo: show the export date where the magazine says "this week" — no resources
- [flyingrobots/reader#148](https://github.com/flyingrobots/reader/issues/148) Flaky: tests/web_art.cjs 'a heavy scene keeps 8 fps or becomes a still' fails in isolation on main — no resources
- [flyingrobots/reader#150](https://github.com/flyingrobots/reader/issues/150) Remote delivery: ssh-agent offers another key first, so the gate never runs — no resources
- [flyingrobots/reader#158](https://github.com/flyingrobots/reader/issues/158) Smooth scrolling can stall short after the page grows mid-glide (scrollbar drag) — no resources
- [flyingrobots/reader#16](https://github.com/flyingrobots/reader/issues/16) voice_runner duplicates supervision patterns from inbox_runner — no resources
- [flyingrobots/reader#161](https://github.com/flyingrobots/reader/issues/161) browse: the 32 MiB metadata budget is reached by ~2,000 long documents, far below the 10,000-work limit — no resources
- [flyingrobots/reader#162](https://github.com/flyingrobots/reader/issues/162) Some calendar timestamps bypass reader_mcp.clock, so READER_TEST_CLOCK cannot pin them — no resources
- [flyingrobots/reader#163](https://github.com/flyingrobots/reader/issues/163) index: frontmatter is parsed twice by the pure-Python YAML loader; most of keyword indexing time — no resources
- [flyingrobots/reader#167](https://github.com/flyingrobots/reader/issues/167) web_versions_late: a late version timeline restores Paragraph 20 about 95 px from a quick one — no resources
- [flyingrobots/reader#172](https://github.com/flyingrobots/reader/issues/172) Docs: what a coding job does to your repository, GitHub account and model provider, and how to set one up — no resources
- [flyingrobots/reader#176](https://github.com/flyingrobots/reader/issues/176) Reader Admin: choosing the open section returns to its list and its top — no resources
- [flyingrobots/reader#177](https://github.com/flyingrobots/reader/issues/177) Reader Admin: remove the remaining user-visible "Behind the scenes" labels — no resources
- [flyingrobots/reader#18](https://github.com/flyingrobots/reader/issues/18) Local-model: verify lms CLI JSON shapes against the real CLI — no resources
- [flyingrobots/reader#183](https://github.com/flyingrobots/reader/issues/183) Docs: Reader Admin and coding-job reference matches the shipped behaviour — no resources
- [flyingrobots/reader#189](https://github.com/flyingrobots/reader/issues/189) Contract: pin populated coding-job, repository and LLM-log shapes — no resources
- [flyingrobots/reader#190](https://github.com/flyingrobots/reader/issues/190) Validate one authorized coding job against the sandbox repository — no resources
- [flyingrobots/reader#211](https://github.com/flyingrobots/reader/issues/211) Bound freshness probe lock waits so one audit cannot monopolize maintenance — no resources
- [flyingrobots/reader#212](https://github.com/flyingrobots/reader/issues/212) Use Git checkpoints and per-index build receipts for cheap durable freshness — no resources
- [flyingrobots/reader#218](https://github.com/flyingrobots/reader/issues/218) Bug: Make Find reveal the selected article passage — no resources
- [flyingrobots/reader#219](https://github.com/flyingrobots/reader/issues/219) Feature: Keep all article words at readable contrast — no resources
- [flyingrobots/reader#22](https://github.com/flyingrobots/reader/issues/22) Editorial pass needed on CHANGELOG.md and docs/web.md after mechanical merges — no resources
- [flyingrobots/reader#220](https://github.com/flyingrobots/reader/issues/220) Feature: Give File Explorer the full phone width — no resources
- [flyingrobots/reader#221](https://github.com/flyingrobots/reader/issues/221) Feature: Keep Search status readable on phones — no resources
- [flyingrobots/reader#223](https://github.com/flyingrobots/reader/issues/223) Feature: Keep full run names readable in LLM logs — no resources
- [flyingrobots/reader#224](https://github.com/flyingrobots/reader/issues/224) Feature: Bring article text closer to its title and metadata — no resources
- [flyingrobots/reader#225](https://github.com/flyingrobots/reader/issues/225) Feature: Size Admin content and reference by available width — no resources
- [flyingrobots/reader#227](https://github.com/flyingrobots/reader/issues/227) Feature: Show where secondary panes can scroll — no resources
- [flyingrobots/reader#228](https://github.com/flyingrobots/reader/issues/228) Feature: Use shared focus and transition rules for controls — no resources
- [flyingrobots/reader#229](https://github.com/flyingrobots/reader/issues/229) Feature: Give panel feedback states consistent spacing — no resources
- [flyingrobots/reader#231](https://github.com/flyingrobots/reader/issues/231) Download a complete companion bundle with original paths and receipt — no resources
- [flyingrobots/reader#233](https://github.com/flyingrobots/reader/issues/233) Two-page PDF reading keeps the title block, so pages get about 27% less height than Markdown — no resources
- [flyingrobots/reader#235](https://github.com/flyingrobots/reader/issues/235) Inbox: show a provider retry time when a quota response supplies one — no resources
- [flyingrobots/reader#241](https://github.com/flyingrobots/reader/issues/241) Bookmark inside a long callout restores too far back — no resources
- [flyingrobots/reader#243](https://github.com/flyingrobots/reader/issues/243) web_page_review: queue panel intermittently never opens — no resources
- [flyingrobots/reader#244](https://github.com/flyingrobots/reader/issues/244) Inbox: show waiting arrivals in a selectable data table with bulk actions — no resources
- [flyingrobots/reader#290](https://github.com/flyingrobots/reader/issues/290) CI does not run the browser suites — no resources
- [flyingrobots/reader#311](https://github.com/flyingrobots/reader/issues/311) Calibrate current coding-job execution guards — no resources
- [flyingrobots/reader#312](https://github.com/flyingrobots/reader/issues/312) Exercise the coding-job read-only stream contract — no resources
- [flyingrobots/reader#313](https://github.com/flyingrobots/reader/issues/313) Verify pytest selection reaches the validation worker — no resources
- [flyingrobots/reader#314](https://github.com/flyingrobots/reader/issues/314) Page coding-job queries from a durable index — no resources
- [flyingrobots/reader#315](https://github.com/flyingrobots/reader/issues/315) Seek LLM log inventory cursors without rescanning history — no resources
- [flyingrobots/reader#316](https://github.com/flyingrobots/reader/issues/316) Bound coding-job transient scratch retention — no resources
- [flyingrobots/reader#317](https://github.com/flyingrobots/reader/issues/317) Serialize validation workers across checkouts — no resources
- [flyingrobots/reader#318](https://github.com/flyingrobots/reader/issues/318) Reject pytest options in positional test selectors — no resources
- [flyingrobots/reader#319](https://github.com/flyingrobots/reader/issues/319) Surface coding jobs needing reconciliation in Admin Attention — no resources
- [flyingrobots/reader#320](https://github.com/flyingrobots/reader/issues/320) Preserve the selected artifact preview size during job events — no resources
- [flyingrobots/reader#321](https://github.com/flyingrobots/reader/issues/321) Refresh active coding-job rows automatically — no resources
- [flyingrobots/reader#322](https://github.com/flyingrobots/reader/issues/322) Refresh prompt actions when a tab regains focus — no resources
- [flyingrobots/reader#325](https://github.com/flyingrobots/reader/issues/325) Reading position: distinguish consecutive embeds in one paragraph — no resources
- [flyingrobots/reader#326](https://github.com/flyingrobots/reader/issues/326) Reading position: exclude embedded blocks from table bookmark restoration — no resources
- [flyingrobots/reader#327](https://github.com/flyingrobots/reader/issues/327) Reading position: keep a no-H1 document at its top when it starts with an embed — no resources
- [flyingrobots/reader#328](https://github.com/flyingrobots/reader/issues/328) Reading position: preserve a table passage across scroll and spread layouts — no resources
- [flyingrobots/reader#329](https://github.com/flyingrobots/reader/issues/329) Reading position: cover the review’s surviving invariant mutations — no resources
- [flyingrobots/reader#333](https://github.com/flyingrobots/reader/issues/333) Code highlighting: load bounded C++ syntax support — no resources
- [flyingrobots/reader#334](https://github.com/flyingrobots/reader/issues/334) Code highlighting: lazy-load GraphQL embedded languages — no resources
- [flyingrobots/reader#339](https://github.com/flyingrobots/reader/issues/339) Search: save reusable queries in the vault — no resources
- [flyingrobots/reader#340](https://github.com/flyingrobots/reader/issues/340) Search: find margin threads through a dedicated facet — no resources
- [flyingrobots/reader#341](https://github.com/flyingrobots/reader/issues/341) Local models: schedule optional idle runs under GPU courtesy — no resources
- [flyingrobots/reader#342](https://github.com/flyingrobots/reader/issues/342) Chat: use an optional local classifier before expensive listening checks — no resources
- [flyingrobots/reader#352](https://github.com/flyingrobots/reader/issues/352) Keyboard: address a voice with the chat command — no resources
- [flyingrobots/reader#355](https://github.com/flyingrobots/reader/issues/355) Keyboard: open a named edition directly — no resources
- [flyingrobots/reader#356](https://github.com/flyingrobots/reader/issues/356) Keyboard: retain the tab jump list across reloads — no resources
- [flyingrobots/reader#357](https://github.com/flyingrobots/reader/issues/357) Keyboard: register CHAT as an explicit keymap mode — no resources
- [flyingrobots/reader#37](https://github.com/flyingrobots/reader/issues/37) Service updater: sync Python dependencies for the live worktree — no resources
- [flyingrobots/reader#38](https://github.com/flyingrobots/reader/issues/38) Service: verify restart --detach survives launchd's job teardown; consider an updater-driven restart — no resources
- [flyingrobots/reader#44](https://github.com/flyingrobots/reader/issues/44) idea: prose colors' open-class roles are nearly empty because Colorful's seed lexicon has 16 words — no resources
- [flyingrobots/reader#59](https://github.com/flyingrobots/reader/issues/59) Investigate nested Versions/comparison Escape behavior — no resources
- [flyingrobots/reader#75](https://github.com/flyingrobots/reader/issues/75) Tests: lock in browser fixture cleanup on SIGTERM — no resources
- [flyingrobots/reader#83](https://github.com/flyingrobots/reader/issues/83) Local model: per-provider model metadata (context length, type) instead of name heuristics — no resources
- [flyingrobots/reader#94](https://github.com/flyingrobots/reader/issues/94) idea: reader demo could show the inbox runner and local model with labeled stand-ins — no resources
- [flyingrobots/reader#99](https://github.com/flyingrobots/reader/issues/99) Render file:// links that point inside the vault as working vault links — no resources

## Task Checklist by Wave

### Wave 0

- [ ] [flyingrobots/reader#343](https://github.com/flyingrobots/reader/issues/343) Claims: define the extraction schema and deterministic validity rules (open)
- [ ] [flyingrobots/reader#169](https://github.com/flyingrobots/reader/issues/169) Prose: a full 512 KiB request can exceed the 16 MiB Colorful output cap (open)
- [ ] [flyingrobots/reader#335](https://github.com/flyingrobots/reader/issues/335) Citations: validate and persist source-bound citation records (open)
- [ ] [flyingrobots/reader#127](https://github.com/flyingrobots/reader/issues/127) Decision: choose the exact source-coordinate contract for citations (open)
- [ ] [flyingrobots/reader#330](https://github.com/flyingrobots/reader/issues/330) Debate: run one bounded isolated round sequence without a daemon (open)
- [ ] [flyingrobots/reader#185](https://github.com/flyingrobots/reader/issues/185) Coding jobs: make the host-folder and credential claims true, or narrow them (open)
- [ ] [flyingrobots/reader#309](https://github.com/flyingrobots/reader/issues/309) Resume post-intake index stages on the server (open)
- [ ] [flyingrobots/reader#350](https://github.com/flyingrobots/reader/issues/350) Reading: provide a source-bound connection form (open)
- [ ] [flyingrobots/reader#353](https://github.com/flyingrobots/reader/issues/353) Discussion: list unread threads across the library within bounds (open)
- [ ] [flyingrobots/reader#360](https://github.com/flyingrobots/reader/issues/360) Demo: package an offline non-root Reader container (open)
- [ ] [flyingrobots/reader#103](https://github.com/flyingrobots/reader/issues/103) Companions: optional confirmed run of AI-TTS's own installer (open)
- [ ] [flyingrobots/reader#109](https://github.com/flyingrobots/reader/issues/109) Add a devcontainer and an "Open in GitHub Codespaces" button that runs reader demo (open)
- [ ] [flyingrobots/reader#112](https://github.com/flyingrobots/reader/issues/112) Flatten Obsidian embeds in exports (reading pack, static demo) from the /api/embeds tree (open)
- [ ] [flyingrobots/reader#113](https://github.com/flyingrobots/reader/issues/113) Resolve ambiguous wikilink and embed names like Obsidian (same folder, then shortest path) (open)
- [ ] [flyingrobots/reader#115](https://github.com/flyingrobots/reader/issues/115) Audio and video embeds (!\[\[clip.mp3\]\], !\[\[talk.mp4\]\]) as players (open)
- [ ] [flyingrobots/reader#120](https://github.com/flyingrobots/reader/issues/120) Article art kill switch measures CPU submit time, not GPU time (open)
- [ ] [flyingrobots/reader#121](https://github.com/flyingrobots/reader/issues/121) Article art: WebGL-less still image is captured in whichever theme first drew it (open)
- [ ] [flyingrobots/reader#122](https://github.com/flyingrobots/reader/issues/122) Article art: a per-voice read-only argv for art commissions (open)
- [ ] [flyingrobots/reader#130](https://github.com/flyingrobots/reader/issues/130) Deterministic closed-class prose syntax highlighting in Journal Desk (RW-39 + Colorful Language) (open)
- [ ] [flyingrobots/reader#137](https://github.com/flyingrobots/reader/issues/137) First open still waits on /api/changes; insert the change banner late like the version chip (open)
- [ ] [flyingrobots/reader#139](https://github.com/flyingrobots/reader/issues/139) Browse navigation author and inbox runner prompt still default to a deployment-specific librarian name (open)
- [ ] [flyingrobots/reader#140](https://github.com/flyingrobots/reader/issues/140) Flaky: test_chats.py::test_listening_checks_run_after_the_exchange_in_order_one_at_a_time under full pytest load (open)
- [ ] [flyingrobots/reader#141](https://github.com/flyingrobots/reader/issues/141) Flaky: tests/web_prose.cjs (DOM-unchanged check at line 86, PDF settle at line 168) on main (open)
- [ ] [flyingrobots/reader#143](https://github.com/flyingrobots/reader/issues/143) Smooth scrolling: bookmark restore and heading links land off-target on long documents (open)
- [ ] [flyingrobots/reader#144](https://github.com/flyingrobots/reader/issues/144) Static demo: show the export date where the magazine says "this week" (open)
- [ ] [flyingrobots/reader#148](https://github.com/flyingrobots/reader/issues/148) Flaky: tests/web_art.cjs 'a heavy scene keeps 8 fps or becomes a still' fails in isolation on main (open)
- [ ] [flyingrobots/reader#150](https://github.com/flyingrobots/reader/issues/150) Remote delivery: ssh-agent offers another key first, so the gate never runs (open)
- [ ] [flyingrobots/reader#158](https://github.com/flyingrobots/reader/issues/158) Smooth scrolling can stall short after the page grows mid-glide (scrollbar drag) (open)
- [ ] [flyingrobots/reader#16](https://github.com/flyingrobots/reader/issues/16) voice_runner duplicates supervision patterns from inbox_runner (open)
- [ ] [flyingrobots/reader#161](https://github.com/flyingrobots/reader/issues/161) browse: the 32 MiB metadata budget is reached by ~2,000 long documents, far below the 10,000-work limit (open)
- [ ] [flyingrobots/reader#162](https://github.com/flyingrobots/reader/issues/162) Some calendar timestamps bypass reader_mcp.clock, so READER_TEST_CLOCK cannot pin them (open)
- [ ] [flyingrobots/reader#163](https://github.com/flyingrobots/reader/issues/163) index: frontmatter is parsed twice by the pure-Python YAML loader; most of keyword indexing time (open)
- [ ] [flyingrobots/reader#167](https://github.com/flyingrobots/reader/issues/167) web_versions_late: a late version timeline restores Paragraph 20 about 95 px from a quick one (open)
- [ ] [flyingrobots/reader#172](https://github.com/flyingrobots/reader/issues/172) Docs: what a coding job does to your repository, GitHub account and model provider, and how to set one up (open)
- [ ] [flyingrobots/reader#176](https://github.com/flyingrobots/reader/issues/176) Reader Admin: choosing the open section returns to its list and its top (open)
- [ ] [flyingrobots/reader#177](https://github.com/flyingrobots/reader/issues/177) Reader Admin: remove the remaining user-visible "Behind the scenes" labels (open)
- [ ] [flyingrobots/reader#18](https://github.com/flyingrobots/reader/issues/18) Local-model: verify lms CLI JSON shapes against the real CLI (open)
- [ ] [flyingrobots/reader#183](https://github.com/flyingrobots/reader/issues/183) Docs: Reader Admin and coding-job reference matches the shipped behaviour (open)
- [ ] [flyingrobots/reader#189](https://github.com/flyingrobots/reader/issues/189) Contract: pin populated coding-job, repository and LLM-log shapes (open)
- [ ] [flyingrobots/reader#190](https://github.com/flyingrobots/reader/issues/190) Validate one authorized coding job against the sandbox repository (open)
- [ ] [flyingrobots/reader#211](https://github.com/flyingrobots/reader/issues/211) Bound freshness probe lock waits so one audit cannot monopolize maintenance (open)
- [ ] [flyingrobots/reader#212](https://github.com/flyingrobots/reader/issues/212) Use Git checkpoints and per-index build receipts for cheap durable freshness (open)
- [ ] [flyingrobots/reader#218](https://github.com/flyingrobots/reader/issues/218) Bug: Make Find reveal the selected article passage (open)
- [ ] [flyingrobots/reader#219](https://github.com/flyingrobots/reader/issues/219) Feature: Keep all article words at readable contrast (open)
- [ ] [flyingrobots/reader#22](https://github.com/flyingrobots/reader/issues/22) Editorial pass needed on CHANGELOG.md and docs/web.md after mechanical merges (open)
- [ ] [flyingrobots/reader#220](https://github.com/flyingrobots/reader/issues/220) Feature: Give File Explorer the full phone width (open)
- [ ] [flyingrobots/reader#221](https://github.com/flyingrobots/reader/issues/221) Feature: Keep Search status readable on phones (open)
- [ ] [flyingrobots/reader#223](https://github.com/flyingrobots/reader/issues/223) Feature: Keep full run names readable in LLM logs (open)
- [ ] [flyingrobots/reader#224](https://github.com/flyingrobots/reader/issues/224) Feature: Bring article text closer to its title and metadata (open)
- [ ] [flyingrobots/reader#225](https://github.com/flyingrobots/reader/issues/225) Feature: Size Admin content and reference by available width (open)
- [ ] [flyingrobots/reader#227](https://github.com/flyingrobots/reader/issues/227) Feature: Show where secondary panes can scroll (open)
- [ ] [flyingrobots/reader#228](https://github.com/flyingrobots/reader/issues/228) Feature: Use shared focus and transition rules for controls (open)
- [ ] [flyingrobots/reader#229](https://github.com/flyingrobots/reader/issues/229) Feature: Give panel feedback states consistent spacing (open)
- [ ] [flyingrobots/reader#231](https://github.com/flyingrobots/reader/issues/231) Download a complete companion bundle with original paths and receipt (open)
- [ ] [flyingrobots/reader#233](https://github.com/flyingrobots/reader/issues/233) Two-page PDF reading keeps the title block, so pages get about 27% less height than Markdown (open)
- [ ] [flyingrobots/reader#235](https://github.com/flyingrobots/reader/issues/235) Inbox: show a provider retry time when a quota response supplies one (open)
- [ ] [flyingrobots/reader#241](https://github.com/flyingrobots/reader/issues/241) Bookmark inside a long callout restores too far back (open)
- [ ] [flyingrobots/reader#243](https://github.com/flyingrobots/reader/issues/243) web_page_review: queue panel intermittently never opens (open)
- [ ] [flyingrobots/reader#244](https://github.com/flyingrobots/reader/issues/244) Inbox: show waiting arrivals in a selectable data table with bulk actions (open)
- [ ] [flyingrobots/reader#25](https://github.com/flyingrobots/reader/issues/25) Sync registers across devices (blocked)
- [ ] [flyingrobots/reader#27](https://github.com/flyingrobots/reader/issues/27) Deferred decision: allow voices to use existing reading suggestions (blocked)
- [ ] [flyingrobots/reader#28](https://github.com/flyingrobots/reader/issues/28) Deferred decision: retain additional per-turn trace references (blocked)
- [ ] [flyingrobots/reader#290](https://github.com/flyingrobots/reader/issues/290) CI does not run the browser suites (open)
- [ ] [flyingrobots/reader#311](https://github.com/flyingrobots/reader/issues/311) Calibrate current coding-job execution guards (open)
- [ ] [flyingrobots/reader#312](https://github.com/flyingrobots/reader/issues/312) Exercise the coding-job read-only stream contract (open)
- [ ] [flyingrobots/reader#313](https://github.com/flyingrobots/reader/issues/313) Verify pytest selection reaches the validation worker (open)
- [ ] [flyingrobots/reader#314](https://github.com/flyingrobots/reader/issues/314) Page coding-job queries from a durable index (open)
- [ ] [flyingrobots/reader#315](https://github.com/flyingrobots/reader/issues/315) Seek LLM log inventory cursors without rescanning history (open)
- [ ] [flyingrobots/reader#316](https://github.com/flyingrobots/reader/issues/316) Bound coding-job transient scratch retention (open)
- [ ] [flyingrobots/reader#317](https://github.com/flyingrobots/reader/issues/317) Serialize validation workers across checkouts (open)
- [ ] [flyingrobots/reader#318](https://github.com/flyingrobots/reader/issues/318) Reject pytest options in positional test selectors (open)
- [ ] [flyingrobots/reader#319](https://github.com/flyingrobots/reader/issues/319) Surface coding jobs needing reconciliation in Admin Attention (open)
- [ ] [flyingrobots/reader#320](https://github.com/flyingrobots/reader/issues/320) Preserve the selected artifact preview size during job events (open)
- [ ] [flyingrobots/reader#321](https://github.com/flyingrobots/reader/issues/321) Refresh active coding-job rows automatically (open)
- [ ] [flyingrobots/reader#322](https://github.com/flyingrobots/reader/issues/322) Refresh prompt actions when a tab regains focus (open)
- [ ] [flyingrobots/reader#325](https://github.com/flyingrobots/reader/issues/325) Reading position: distinguish consecutive embeds in one paragraph (open)
- [ ] [flyingrobots/reader#326](https://github.com/flyingrobots/reader/issues/326) Reading position: exclude embedded blocks from table bookmark restoration (open)
- [ ] [flyingrobots/reader#327](https://github.com/flyingrobots/reader/issues/327) Reading position: keep a no-H1 document at its top when it starts with an embed (open)
- [ ] [flyingrobots/reader#328](https://github.com/flyingrobots/reader/issues/328) Reading position: preserve a table passage across scroll and spread layouts (open)
- [ ] [flyingrobots/reader#329](https://github.com/flyingrobots/reader/issues/329) Reading position: cover the review’s surviving invariant mutations (open)
- [ ] [flyingrobots/reader#333](https://github.com/flyingrobots/reader/issues/333) Code highlighting: load bounded C++ syntax support (open)
- [ ] [flyingrobots/reader#334](https://github.com/flyingrobots/reader/issues/334) Code highlighting: lazy-load GraphQL embedded languages (open)
- [ ] [flyingrobots/reader#339](https://github.com/flyingrobots/reader/issues/339) Search: save reusable queries in the vault (open)
- [ ] [flyingrobots/reader#340](https://github.com/flyingrobots/reader/issues/340) Search: find margin threads through a dedicated facet (open)
- [ ] [flyingrobots/reader#341](https://github.com/flyingrobots/reader/issues/341) Local models: schedule optional idle runs under GPU courtesy (open)
- [ ] [flyingrobots/reader#342](https://github.com/flyingrobots/reader/issues/342) Chat: use an optional local classifier before expensive listening checks (open)
- [ ] [flyingrobots/reader#352](https://github.com/flyingrobots/reader/issues/352) Keyboard: address a voice with the chat command (open)
- [ ] [flyingrobots/reader#355](https://github.com/flyingrobots/reader/issues/355) Keyboard: open a named edition directly (open)
- [ ] [flyingrobots/reader#356](https://github.com/flyingrobots/reader/issues/356) Keyboard: retain the tab jump list across reloads (open)
- [ ] [flyingrobots/reader#357](https://github.com/flyingrobots/reader/issues/357) Keyboard: register CHAT as an explicit keymap mode (open)
- [ ] [flyingrobots/reader#37](https://github.com/flyingrobots/reader/issues/37) Service updater: sync Python dependencies for the live worktree (open)
- [ ] [flyingrobots/reader#38](https://github.com/flyingrobots/reader/issues/38) Service: verify restart --detach survives launchd's job teardown; consider an updater-driven restart (open)
- [ ] [flyingrobots/reader#44](https://github.com/flyingrobots/reader/issues/44) idea: prose colors' open-class roles are nearly empty because Colorful's seed lexicon has 16 words (open)
- [ ] [flyingrobots/reader#59](https://github.com/flyingrobots/reader/issues/59) Investigate nested Versions/comparison Escape behavior (open)
- [ ] [flyingrobots/reader#75](https://github.com/flyingrobots/reader/issues/75) Tests: lock in browser fixture cleanup on SIGTERM (open)
- [ ] [flyingrobots/reader#83](https://github.com/flyingrobots/reader/issues/83) Local model: per-provider model metadata (context length, type) instead of name heuristics (open)
- [ ] [flyingrobots/reader#94](https://github.com/flyingrobots/reader/issues/94) idea: reader demo could show the inbox runner and local model with labeled stand-ins (open)
- [ ] [flyingrobots/reader#99](https://github.com/flyingrobots/reader/issues/99) Render file:// links that point inside the vault as working vault links (open)

### Wave 1

- [ ] [flyingrobots/reader#345](https://github.com/flyingrobots/reader/issues/345) Claims: assemble proposals into verified source spans (open)
- [ ] [flyingrobots/reader#344](https://github.com/flyingrobots/reader/issues/344) Claims: create a human-reviewed public evaluation corpus (open)
- [ ] [flyingrobots/reader#358](https://github.com/flyingrobots/reader/issues/358) Prose: analyze unsaved text through a bounded endpoint (open)
- [ ] [flyingrobots/reader#128](https://github.com/flyingrobots/reader/issues/128) Bounded Snap Pipeline: runtime coordinate alignment from search chunks to annotation anchors (RW-36) (open)
- [ ] [flyingrobots/reader#331](https://github.com/flyingrobots/reader/issues/331) Debate: preserve round commitments as signed Git records (open)
- [ ] [flyingrobots/reader#310](https://github.com/flyingrobots/reader/issues/310) Show durable post-intake projection status (open)
- [ ] [flyingrobots/reader#323](https://github.com/flyingrobots/reader/issues/323) Implement the decided coding-job path disclosure contract (open)
- [ ] [flyingrobots/reader#324](https://github.com/flyingrobots/reader/issues/324) Make coding-job credential disclosure claims match the accepted policy (open)
- [ ] [flyingrobots/reader#336](https://github.com/flyingrobots/reader/issues/336) Citations: distinguish words quoted within the cited source (open)
- [ ] [flyingrobots/reader#337](https://github.com/flyingrobots/reader/issues/337) Citations: show other indexed occurrences without retargeting (open)
- [ ] [flyingrobots/reader#351](https://github.com/flyingrobots/reader/issues/351) Keyboard: open a connection from a named register (open)
- [ ] [flyingrobots/reader#354](https://github.com/flyingrobots/reader/issues/354) Keyboard: browse library-wide unread threads as locations (open)
- [ ] [flyingrobots/reader#96](https://github.com/flyingrobots/reader/issues/96) Publish a ready-made Docker image so anyone can try the demo with one command (open)

### Wave 2

- [ ] [flyingrobots/reader#346](https://github.com/flyingrobots/reader/issues/346) Claims: cache extraction results by source and extractor identity (open)
- [ ] [flyingrobots/reader#23](https://github.com/flyingrobots/reader/issues/23) Surface prose lint in a writing scratchpad (open)
- [ ] [flyingrobots/reader#332](https://github.com/flyingrobots/reader/issues/332) Debate: verify signed round history offline (open)
- [ ] [flyingrobots/reader#338](https://github.com/flyingrobots/reader/issues/338) Citations: reveal a validated quote in the reading surface (open)
- [ ] [flyingrobots/reader#359](https://github.com/flyingrobots/reader/issues/359) Scratch pad: display prose roles in the source editor (open)

### Wave 3

- [ ] [flyingrobots/reader#347](https://github.com/flyingrobots/reader/issues/347) Claims: run bounded proposals with retained repair attempts (open)

### Wave 4

- [ ] [flyingrobots/reader#348](https://github.com/flyingrobots/reader/issues/348) Claims: retain disagreement when combining repeated proposals (open)
- [ ] [flyingrobots/reader#349](https://github.com/flyingrobots/reader/issues/349) Claims: evaluate small local models on the public corpus (open)

## Task Checklist by Workstream (`area:*`)

### bug

- [ ] [flyingrobots/reader#120](https://github.com/flyingrobots/reader/issues/120) Article art kill switch measures CPU submit time, not GPU time
- [ ] [flyingrobots/reader#139](https://github.com/flyingrobots/reader/issues/139) Browse navigation author and inbox runner prompt still default to a deployment-specific librarian name
- [ ] [flyingrobots/reader#140](https://github.com/flyingrobots/reader/issues/140) Flaky: test_chats.py::test_listening_checks_run_after_the_exchange_in_order_one_at_a_time under full pytest load
- [ ] [flyingrobots/reader#141](https://github.com/flyingrobots/reader/issues/141) Flaky: tests/web_prose.cjs (DOM-unchanged check at line 86, PDF settle at line 168) on main
- [ ] [flyingrobots/reader#143](https://github.com/flyingrobots/reader/issues/143) Smooth scrolling: bookmark restore and heading links land off-target on long documents
- [ ] [flyingrobots/reader#148](https://github.com/flyingrobots/reader/issues/148) Flaky: tests/web_art.cjs 'a heavy scene keeps 8 fps or becomes a still' fails in isolation on main
- [ ] [flyingrobots/reader#150](https://github.com/flyingrobots/reader/issues/150) Remote delivery: ssh-agent offers another key first, so the gate never runs
- [ ] [flyingrobots/reader#158](https://github.com/flyingrobots/reader/issues/158) Smooth scrolling can stall short after the page grows mid-glide (scrollbar drag)
- [ ] [flyingrobots/reader#161](https://github.com/flyingrobots/reader/issues/161) browse: the 32 MiB metadata budget is reached by ~2,000 long documents, far below the 10,000-work limit
- [ ] [flyingrobots/reader#162](https://github.com/flyingrobots/reader/issues/162) Some calendar timestamps bypass reader_mcp.clock, so READER_TEST_CLOCK cannot pin them
- [ ] [flyingrobots/reader#167](https://github.com/flyingrobots/reader/issues/167) web_versions_late: a late version timeline restores Paragraph 20 about 95 px from a quick one
- [ ] [flyingrobots/reader#169](https://github.com/flyingrobots/reader/issues/169) Prose: a full 512 KiB request can exceed the 16 MiB Colorful output cap
- [ ] [flyingrobots/reader#176](https://github.com/flyingrobots/reader/issues/176) Reader Admin: choosing the open section returns to its list and its top
- [ ] [flyingrobots/reader#211](https://github.com/flyingrobots/reader/issues/211) Bound freshness probe lock waits so one audit cannot monopolize maintenance
- [ ] [flyingrobots/reader#218](https://github.com/flyingrobots/reader/issues/218) Bug: Make Find reveal the selected article passage
- [ ] [flyingrobots/reader#233](https://github.com/flyingrobots/reader/issues/233) Two-page PDF reading keeps the title block, so pages get about 27% less height than Markdown
- [ ] [flyingrobots/reader#241](https://github.com/flyingrobots/reader/issues/241) Bookmark inside a long callout restores too far back
- [ ] [flyingrobots/reader#243](https://github.com/flyingrobots/reader/issues/243) web_page_review: queue panel intermittently never opens
- [ ] [flyingrobots/reader#290](https://github.com/flyingrobots/reader/issues/290) CI does not run the browser suites
- [ ] [flyingrobots/reader#314](https://github.com/flyingrobots/reader/issues/314) Page coding-job queries from a durable index
- [ ] [flyingrobots/reader#315](https://github.com/flyingrobots/reader/issues/315) Seek LLM log inventory cursors without rescanning history
- [ ] [flyingrobots/reader#316](https://github.com/flyingrobots/reader/issues/316) Bound coding-job transient scratch retention
- [ ] [flyingrobots/reader#317](https://github.com/flyingrobots/reader/issues/317) Serialize validation workers across checkouts
- [ ] [flyingrobots/reader#318](https://github.com/flyingrobots/reader/issues/318) Reject pytest options in positional test selectors
- [ ] [flyingrobots/reader#319](https://github.com/flyingrobots/reader/issues/319) Surface coding jobs needing reconciliation in Admin Attention
- [ ] [flyingrobots/reader#320](https://github.com/flyingrobots/reader/issues/320) Preserve the selected artifact preview size during job events
- [ ] [flyingrobots/reader#321](https://github.com/flyingrobots/reader/issues/321) Refresh active coding-job rows automatically
- [ ] [flyingrobots/reader#322](https://github.com/flyingrobots/reader/issues/322) Refresh prompt actions when a tab regains focus
- [ ] [flyingrobots/reader#325](https://github.com/flyingrobots/reader/issues/325) Reading position: distinguish consecutive embeds in one paragraph
- [ ] [flyingrobots/reader#326](https://github.com/flyingrobots/reader/issues/326) Reading position: exclude embedded blocks from table bookmark restoration
- [ ] [flyingrobots/reader#327](https://github.com/flyingrobots/reader/issues/327) Reading position: keep a no-H1 document at its top when it starts with an embed
- [ ] [flyingrobots/reader#328](https://github.com/flyingrobots/reader/issues/328) Reading position: preserve a table passage across scroll and spread layouts

### decision

- [ ] [flyingrobots/reader#27](https://github.com/flyingrobots/reader/issues/27) Deferred decision: allow voices to use existing reading suggestions
- [ ] [flyingrobots/reader#28](https://github.com/flyingrobots/reader/issues/28) Deferred decision: retain additional per-turn trace references
- [ ] [flyingrobots/reader#44](https://github.com/flyingrobots/reader/issues/44) idea: prose colors' open-class roles are nearly empty because Colorful's seed lexicon has 16 words
- [ ] [flyingrobots/reader#127](https://github.com/flyingrobots/reader/issues/127) Decision: choose the exact source-coordinate contract for citations
- [ ] [flyingrobots/reader#185](https://github.com/flyingrobots/reader/issues/185) Coding jobs: make the host-folder and credential claims true, or narrow them
- [ ] [flyingrobots/reader#343](https://github.com/flyingrobots/reader/issues/343) Claims: define the extraction schema and deterministic validity rules

### feature

- [ ] [flyingrobots/reader#23](https://github.com/flyingrobots/reader/issues/23) Surface prose lint in a writing scratchpad
- [ ] [flyingrobots/reader#25](https://github.com/flyingrobots/reader/issues/25) Sync registers across devices
- [ ] [flyingrobots/reader#37](https://github.com/flyingrobots/reader/issues/37) Service updater: sync Python dependencies for the live worktree
- [ ] [flyingrobots/reader#83](https://github.com/flyingrobots/reader/issues/83) Local model: per-provider model metadata (context length, type) instead of name heuristics
- [ ] [flyingrobots/reader#94](https://github.com/flyingrobots/reader/issues/94) idea: reader demo could show the inbox runner and local model with labeled stand-ins
- [ ] [flyingrobots/reader#96](https://github.com/flyingrobots/reader/issues/96) Publish a ready-made Docker image so anyone can try the demo with one command
- [ ] [flyingrobots/reader#99](https://github.com/flyingrobots/reader/issues/99) Render file:// links that point inside the vault as working vault links
- [ ] [flyingrobots/reader#103](https://github.com/flyingrobots/reader/issues/103) Companions: optional confirmed run of AI-TTS's own installer
- [ ] [flyingrobots/reader#109](https://github.com/flyingrobots/reader/issues/109) Add a devcontainer and an "Open in GitHub Codespaces" button that runs reader demo
- [ ] [flyingrobots/reader#112](https://github.com/flyingrobots/reader/issues/112) Flatten Obsidian embeds in exports (reading pack, static demo) from the /api/embeds tree
- [ ] [flyingrobots/reader#113](https://github.com/flyingrobots/reader/issues/113) Resolve ambiguous wikilink and embed names like Obsidian (same folder, then shortest path)
- [ ] [flyingrobots/reader#115](https://github.com/flyingrobots/reader/issues/115) Audio and video embeds (!\[\[clip.mp3\]\], !\[\[talk.mp4\]\]) as players
- [ ] [flyingrobots/reader#121](https://github.com/flyingrobots/reader/issues/121) Article art: WebGL-less still image is captured in whichever theme first drew it
- [ ] [flyingrobots/reader#122](https://github.com/flyingrobots/reader/issues/122) Article art: a per-voice read-only argv for art commissions
- [ ] [flyingrobots/reader#128](https://github.com/flyingrobots/reader/issues/128) Bounded Snap Pipeline: runtime coordinate alignment from search chunks to annotation anchors (RW-36)
- [ ] [flyingrobots/reader#130](https://github.com/flyingrobots/reader/issues/130) Deterministic closed-class prose syntax highlighting in Journal Desk (RW-39 + Colorful Language)
- [ ] [flyingrobots/reader#137](https://github.com/flyingrobots/reader/issues/137) First open still waits on /api/changes; insert the change banner late like the version chip
- [ ] [flyingrobots/reader#144](https://github.com/flyingrobots/reader/issues/144) Static demo: show the export date where the magazine says "this week"
- [ ] [flyingrobots/reader#163](https://github.com/flyingrobots/reader/issues/163) index: frontmatter is parsed twice by the pure-Python YAML loader; most of keyword indexing time
- [ ] [flyingrobots/reader#177](https://github.com/flyingrobots/reader/issues/177) Reader Admin: remove the remaining user-visible "Behind the scenes" labels
- [ ] [flyingrobots/reader#212](https://github.com/flyingrobots/reader/issues/212) Use Git checkpoints and per-index build receipts for cheap durable freshness
- [ ] [flyingrobots/reader#219](https://github.com/flyingrobots/reader/issues/219) Feature: Keep all article words at readable contrast
- [ ] [flyingrobots/reader#220](https://github.com/flyingrobots/reader/issues/220) Feature: Give File Explorer the full phone width
- [ ] [flyingrobots/reader#221](https://github.com/flyingrobots/reader/issues/221) Feature: Keep Search status readable on phones
- [ ] [flyingrobots/reader#223](https://github.com/flyingrobots/reader/issues/223) Feature: Keep full run names readable in LLM logs
- [ ] [flyingrobots/reader#224](https://github.com/flyingrobots/reader/issues/224) Feature: Bring article text closer to its title and metadata
- [ ] [flyingrobots/reader#225](https://github.com/flyingrobots/reader/issues/225) Feature: Size Admin content and reference by available width
- [ ] [flyingrobots/reader#227](https://github.com/flyingrobots/reader/issues/227) Feature: Show where secondary panes can scroll
- [ ] [flyingrobots/reader#228](https://github.com/flyingrobots/reader/issues/228) Feature: Use shared focus and transition rules for controls
- [ ] [flyingrobots/reader#229](https://github.com/flyingrobots/reader/issues/229) Feature: Give panel feedback states consistent spacing
- [ ] [flyingrobots/reader#231](https://github.com/flyingrobots/reader/issues/231) Download a complete companion bundle with original paths and receipt
- [ ] [flyingrobots/reader#235](https://github.com/flyingrobots/reader/issues/235) Inbox: show a provider retry time when a quota response supplies one
- [ ] [flyingrobots/reader#244](https://github.com/flyingrobots/reader/issues/244) Inbox: show waiting arrivals in a selectable data table with bulk actions
- [ ] [flyingrobots/reader#309](https://github.com/flyingrobots/reader/issues/309) Resume post-intake index stages on the server
- [ ] [flyingrobots/reader#310](https://github.com/flyingrobots/reader/issues/310) Show durable post-intake projection status
- [ ] [flyingrobots/reader#330](https://github.com/flyingrobots/reader/issues/330) Debate: run one bounded isolated round sequence without a daemon
- [ ] [flyingrobots/reader#331](https://github.com/flyingrobots/reader/issues/331) Debate: preserve round commitments as signed Git records
- [ ] [flyingrobots/reader#332](https://github.com/flyingrobots/reader/issues/332) Debate: verify signed round history offline
- [ ] [flyingrobots/reader#333](https://github.com/flyingrobots/reader/issues/333) Code highlighting: load bounded C++ syntax support
- [ ] [flyingrobots/reader#334](https://github.com/flyingrobots/reader/issues/334) Code highlighting: lazy-load GraphQL embedded languages
- [ ] [flyingrobots/reader#335](https://github.com/flyingrobots/reader/issues/335) Citations: validate and persist source-bound citation records
- [ ] [flyingrobots/reader#336](https://github.com/flyingrobots/reader/issues/336) Citations: distinguish words quoted within the cited source
- [ ] [flyingrobots/reader#337](https://github.com/flyingrobots/reader/issues/337) Citations: show other indexed occurrences without retargeting
- [ ] [flyingrobots/reader#338](https://github.com/flyingrobots/reader/issues/338) Citations: reveal a validated quote in the reading surface
- [ ] [flyingrobots/reader#339](https://github.com/flyingrobots/reader/issues/339) Search: save reusable queries in the vault
- [ ] [flyingrobots/reader#340](https://github.com/flyingrobots/reader/issues/340) Search: find margin threads through a dedicated facet
- [ ] [flyingrobots/reader#341](https://github.com/flyingrobots/reader/issues/341) Local models: schedule optional idle runs under GPU courtesy
- [ ] [flyingrobots/reader#342](https://github.com/flyingrobots/reader/issues/342) Chat: use an optional local classifier before expensive listening checks
- [ ] [flyingrobots/reader#345](https://github.com/flyingrobots/reader/issues/345) Claims: assemble proposals into verified source spans
- [ ] [flyingrobots/reader#346](https://github.com/flyingrobots/reader/issues/346) Claims: cache extraction results by source and extractor identity
- [ ] [flyingrobots/reader#347](https://github.com/flyingrobots/reader/issues/347) Claims: run bounded proposals with retained repair attempts
- [ ] [flyingrobots/reader#348](https://github.com/flyingrobots/reader/issues/348) Claims: retain disagreement when combining repeated proposals
- [ ] [flyingrobots/reader#350](https://github.com/flyingrobots/reader/issues/350) Reading: provide a source-bound connection form
- [ ] [flyingrobots/reader#351](https://github.com/flyingrobots/reader/issues/351) Keyboard: open a connection from a named register
- [ ] [flyingrobots/reader#352](https://github.com/flyingrobots/reader/issues/352) Keyboard: address a voice with the chat command
- [ ] [flyingrobots/reader#353](https://github.com/flyingrobots/reader/issues/353) Discussion: list unread threads across the library within bounds
- [ ] [flyingrobots/reader#354](https://github.com/flyingrobots/reader/issues/354) Keyboard: browse library-wide unread threads as locations
- [ ] [flyingrobots/reader#355](https://github.com/flyingrobots/reader/issues/355) Keyboard: open a named edition directly
- [ ] [flyingrobots/reader#356](https://github.com/flyingrobots/reader/issues/356) Keyboard: retain the tab jump list across reloads
- [ ] [flyingrobots/reader#358](https://github.com/flyingrobots/reader/issues/358) Prose: analyze unsaved text through a bounded endpoint
- [ ] [flyingrobots/reader#359](https://github.com/flyingrobots/reader/issues/359) Scratch pad: display prose roles in the source editor
- [ ] [flyingrobots/reader#360](https://github.com/flyingrobots/reader/issues/360) Demo: package an offline non-root Reader container

### investigation

- [ ] [flyingrobots/reader#59](https://github.com/flyingrobots/reader/issues/59) Investigate nested Versions/comparison Escape behavior
- [ ] [flyingrobots/reader#190](https://github.com/flyingrobots/reader/issues/190) Validate one authorized coding job against the sandbox repository

### research

- [ ] [flyingrobots/reader#38](https://github.com/flyingrobots/reader/issues/38) Service: verify restart --detach survives launchd's job teardown; consider an updater-driven restart
- [ ] [flyingrobots/reader#344](https://github.com/flyingrobots/reader/issues/344) Claims: create a human-reviewed public evaluation corpus
- [ ] [flyingrobots/reader#349](https://github.com/flyingrobots/reader/issues/349) Claims: evaluate small local models on the public corpus

### task

- [ ] [flyingrobots/reader#16](https://github.com/flyingrobots/reader/issues/16) voice_runner duplicates supervision patterns from inbox_runner
- [ ] [flyingrobots/reader#18](https://github.com/flyingrobots/reader/issues/18) Local-model: verify lms CLI JSON shapes against the real CLI
- [ ] [flyingrobots/reader#22](https://github.com/flyingrobots/reader/issues/22) Editorial pass needed on CHANGELOG.md and docs/web.md after mechanical merges
- [ ] [flyingrobots/reader#75](https://github.com/flyingrobots/reader/issues/75) Tests: lock in browser fixture cleanup on SIGTERM
- [ ] [flyingrobots/reader#172](https://github.com/flyingrobots/reader/issues/172) Docs: what a coding job does to your repository, GitHub account and model provider, and how to set one up
- [ ] [flyingrobots/reader#183](https://github.com/flyingrobots/reader/issues/183) Docs: Reader Admin and coding-job reference matches the shipped behaviour
- [ ] [flyingrobots/reader#189](https://github.com/flyingrobots/reader/issues/189) Contract: pin populated coding-job, repository and LLM-log shapes
- [ ] [flyingrobots/reader#311](https://github.com/flyingrobots/reader/issues/311) Calibrate current coding-job execution guards
- [ ] [flyingrobots/reader#312](https://github.com/flyingrobots/reader/issues/312) Exercise the coding-job read-only stream contract
- [ ] [flyingrobots/reader#313](https://github.com/flyingrobots/reader/issues/313) Verify pytest selection reaches the validation worker
- [ ] [flyingrobots/reader#323](https://github.com/flyingrobots/reader/issues/323) Implement the decided coding-job path disclosure contract
- [ ] [flyingrobots/reader#324](https://github.com/flyingrobots/reader/issues/324) Make coding-job credential disclosure claims match the accepted policy
- [ ] [flyingrobots/reader#329](https://github.com/flyingrobots/reader/issues/329) Reading position: cover the review’s surviving invariant mutations
- [ ] [flyingrobots/reader#357](https://github.com/flyingrobots/reader/issues/357) Keyboard: register CHAT as an explicit keymap mode

## Transitively-Reduced Dependency DAG

```mermaid
flowchart TD
  subgraph Wave0["Wave 0: Open Frontier (Zero Incomplete Parents)"]
    N_flyingrobots_reader_343["flyingrobots/reader#343: Claims: define the extraction schema and dete..."]
    N_flyingrobots_reader_169["flyingrobots/reader#169: Prose: a full 512 KiB request can exceed the ..."]
    N_flyingrobots_reader_335["flyingrobots/reader#335: Citations: validate and persist source-bound ..."]
    N_flyingrobots_reader_127["flyingrobots/reader#127: Decision: choose the exact source-coordinate ..."]
    N_flyingrobots_reader_330["flyingrobots/reader#330: Debate: run one bounded isolated round sequen..."]
    N_flyingrobots_reader_185["flyingrobots/reader#185: Coding jobs: make the host-folder and credent..."]
    N_flyingrobots_reader_309["flyingrobots/reader#309: Resume post-intake index stages on the server"]
    N_flyingrobots_reader_350["flyingrobots/reader#350: Reading: provide a source-bound connection form"]
    N_flyingrobots_reader_353["flyingrobots/reader#353: Discussion: list unread threads across the li..."]
    N_flyingrobots_reader_360["flyingrobots/reader#360: Demo: package an offline non-root Reader cont..."]
    N_flyingrobots_reader_103["flyingrobots/reader#103: Companions: optional confirmed run of AI-TTS'..."]
    N_flyingrobots_reader_109["flyingrobots/reader#109: Add a devcontainer and an 'Open in GitHub Cod..."]
    N_flyingrobots_reader_112["flyingrobots/reader#112: Flatten Obsidian embeds in exports (reading p..."]
    N_flyingrobots_reader_113["flyingrobots/reader#113: Resolve ambiguous wikilink and embed names li..."]
    N_flyingrobots_reader_115["flyingrobots/reader#115: Audio and video embeds (!((clip.mp3)), !((tal..."]
    N_flyingrobots_reader_120["flyingrobots/reader#120: Article art kill switch measures CPU submit t..."]
    N_flyingrobots_reader_121["flyingrobots/reader#121: Article art: WebGL-less still image is captur..."]
    N_flyingrobots_reader_122["flyingrobots/reader#122: Article art: a per-voice read-only argv for a..."]
    N_flyingrobots_reader_130["flyingrobots/reader#130: Deterministic closed-class prose syntax highl..."]
    N_flyingrobots_reader_137["flyingrobots/reader#137: First open still waits on /api/changes; inser..."]
    N_flyingrobots_reader_139["flyingrobots/reader#139: Browse navigation author and inbox runner pro..."]
    N_flyingrobots_reader_140["flyingrobots/reader#140: Flaky: test_chats.py::test_listening_checks_r..."]
    N_flyingrobots_reader_141["flyingrobots/reader#141: Flaky: tests/web_prose.cjs (DOM-unchanged che..."]
    N_flyingrobots_reader_143["flyingrobots/reader#143: Smooth scrolling: bookmark restore and headin..."]
    N_flyingrobots_reader_144["flyingrobots/reader#144: Static demo: show the export date where the m..."]
    N_flyingrobots_reader_148["flyingrobots/reader#148: Flaky: tests/web_art.cjs 'a heavy scene keeps..."]
    N_flyingrobots_reader_150["flyingrobots/reader#150: Remote delivery: ssh-agent offers another key..."]
    N_flyingrobots_reader_158["flyingrobots/reader#158: Smooth scrolling can stall short after the pa..."]
    N_flyingrobots_reader_16["flyingrobots/reader#16: voice_runner duplicates supervision patterns ..."]
    N_flyingrobots_reader_161["flyingrobots/reader#161: browse: the 32 MiB metadata budget is reached..."]
    N_flyingrobots_reader_162["flyingrobots/reader#162: Some calendar timestamps bypass reader_mcp.cl..."]
    N_flyingrobots_reader_163["flyingrobots/reader#163: index: frontmatter is parsed twice by the pur..."]
    N_flyingrobots_reader_167["flyingrobots/reader#167: web_versions_late: a late version timeline re..."]
    N_flyingrobots_reader_172["flyingrobots/reader#172: Docs: what a coding job does to your reposito..."]
    N_flyingrobots_reader_176["flyingrobots/reader#176: Reader Admin: choosing the open section retur..."]
    N_flyingrobots_reader_177["flyingrobots/reader#177: Reader Admin: remove the remaining user-visib..."]
    N_flyingrobots_reader_18["flyingrobots/reader#18: Local-model: verify lms CLI JSON shapes again..."]
    N_flyingrobots_reader_183["flyingrobots/reader#183: Docs: Reader Admin and coding-job reference m..."]
    N_flyingrobots_reader_189["flyingrobots/reader#189: Contract: pin populated coding-job, repositor..."]
    N_flyingrobots_reader_190["flyingrobots/reader#190: Validate one authorized coding job against th..."]
    N_flyingrobots_reader_211["flyingrobots/reader#211: Bound freshness probe lock waits so one audit..."]
    N_flyingrobots_reader_212["flyingrobots/reader#212: Use Git checkpoints and per-index build recei..."]
    N_flyingrobots_reader_218["flyingrobots/reader#218: Bug: Make Find reveal the selected article pa..."]
    N_flyingrobots_reader_219["flyingrobots/reader#219: Feature: Keep all article words at readable c..."]
    N_flyingrobots_reader_22["flyingrobots/reader#22: Editorial pass needed on CHANGELOG.md and doc..."]
    N_flyingrobots_reader_220["flyingrobots/reader#220: Feature: Give File Explorer the full phone width"]
    N_flyingrobots_reader_221["flyingrobots/reader#221: Feature: Keep Search status readable on phones"]
    N_flyingrobots_reader_223["flyingrobots/reader#223: Feature: Keep full run names readable in LLM ..."]
    N_flyingrobots_reader_224["flyingrobots/reader#224: Feature: Bring article text closer to its tit..."]
    N_flyingrobots_reader_225["flyingrobots/reader#225: Feature: Size Admin content and reference by ..."]
    N_flyingrobots_reader_227["flyingrobots/reader#227: Feature: Show where secondary panes can scroll"]
    N_flyingrobots_reader_228["flyingrobots/reader#228: Feature: Use shared focus and transition rule..."]
    N_flyingrobots_reader_229["flyingrobots/reader#229: Feature: Give panel feedback states consisten..."]
    N_flyingrobots_reader_231["flyingrobots/reader#231: Download a complete companion bundle with ori..."]
    N_flyingrobots_reader_233["flyingrobots/reader#233: Two-page PDF reading keeps the title block, s..."]
    N_flyingrobots_reader_235["flyingrobots/reader#235: Inbox: show a provider retry time when a quot..."]
    N_flyingrobots_reader_241["flyingrobots/reader#241: Bookmark inside a long callout restores too f..."]
    N_flyingrobots_reader_243["flyingrobots/reader#243: web_page_review: queue panel intermittently n..."]
    N_flyingrobots_reader_244["flyingrobots/reader#244: Inbox: show waiting arrivals in a selectable ..."]
    N_flyingrobots_reader_25["flyingrobots/reader#25: Sync registers across devices"]
    N_flyingrobots_reader_27["flyingrobots/reader#27: Deferred decision: allow voices to use existi..."]
    N_flyingrobots_reader_28["flyingrobots/reader#28: Deferred decision: retain additional per-turn..."]
    N_flyingrobots_reader_290["flyingrobots/reader#290: CI does not run the browser suites"]
    N_flyingrobots_reader_311["flyingrobots/reader#311: Calibrate current coding-job execution guards"]
    N_flyingrobots_reader_312["flyingrobots/reader#312: Exercise the coding-job read-only stream cont..."]
    N_flyingrobots_reader_313["flyingrobots/reader#313: Verify pytest selection reaches the validatio..."]
    N_flyingrobots_reader_314["flyingrobots/reader#314: Page coding-job queries from a durable index"]
    N_flyingrobots_reader_315["flyingrobots/reader#315: Seek LLM log inventory cursors without rescan..."]
    N_flyingrobots_reader_316["flyingrobots/reader#316: Bound coding-job transient scratch retention"]
    N_flyingrobots_reader_317["flyingrobots/reader#317: Serialize validation workers across checkouts"]
    N_flyingrobots_reader_318["flyingrobots/reader#318: Reject pytest options in positional test sele..."]
    N_flyingrobots_reader_319["flyingrobots/reader#319: Surface coding jobs needing reconciliation in..."]
    N_flyingrobots_reader_320["flyingrobots/reader#320: Preserve the selected artifact preview size d..."]
    N_flyingrobots_reader_321["flyingrobots/reader#321: Refresh active coding-job rows automatically"]
    N_flyingrobots_reader_322["flyingrobots/reader#322: Refresh prompt actions when a tab regains focus"]
    N_flyingrobots_reader_325["flyingrobots/reader#325: Reading position: distinguish consecutive emb..."]
    N_flyingrobots_reader_326["flyingrobots/reader#326: Reading position: exclude embedded blocks fro..."]
    N_flyingrobots_reader_327["flyingrobots/reader#327: Reading position: keep a no-H1 document at it..."]
    N_flyingrobots_reader_328["flyingrobots/reader#328: Reading position: preserve a table passage ac..."]
    N_flyingrobots_reader_329["flyingrobots/reader#329: Reading position: cover the review’s survivin..."]
    N_flyingrobots_reader_333["flyingrobots/reader#333: Code highlighting: load bounded C++ syntax su..."]
    N_flyingrobots_reader_334["flyingrobots/reader#334: Code highlighting: lazy-load GraphQL embedded..."]
    N_flyingrobots_reader_339["flyingrobots/reader#339: Search: save reusable queries in the vault"]
    N_flyingrobots_reader_340["flyingrobots/reader#340: Search: find margin threads through a dedicat..."]
    N_flyingrobots_reader_341["flyingrobots/reader#341: Local models: schedule optional idle runs und..."]
    N_flyingrobots_reader_342["flyingrobots/reader#342: Chat: use an optional local classifier before..."]
    N_flyingrobots_reader_352["flyingrobots/reader#352: Keyboard: address a voice with the chat command"]
    N_flyingrobots_reader_355["flyingrobots/reader#355: Keyboard: open a named edition directly"]
    N_flyingrobots_reader_356["flyingrobots/reader#356: Keyboard: retain the tab jump list across rel..."]
    N_flyingrobots_reader_357["flyingrobots/reader#357: Keyboard: register CHAT as an explicit keymap..."]
    N_flyingrobots_reader_37["flyingrobots/reader#37: Service updater: sync Python dependencies for..."]
    N_flyingrobots_reader_38["flyingrobots/reader#38: Service: verify restart --detach survives lau..."]
    N_flyingrobots_reader_44["flyingrobots/reader#44: idea: prose colors' open-class roles are near..."]
    N_flyingrobots_reader_59["flyingrobots/reader#59: Investigate nested Versions/comparison Escape..."]
    N_flyingrobots_reader_75["flyingrobots/reader#75: Tests: lock in browser fixture cleanup on SIG..."]
    N_flyingrobots_reader_83["flyingrobots/reader#83: Local model: per-provider model metadata (con..."]
    N_flyingrobots_reader_94["flyingrobots/reader#94: idea: reader demo could show the inbox runner..."]
    N_flyingrobots_reader_99["flyingrobots/reader#99: Render file:// links that point inside the va..."]
  end
  subgraph Wave1["Wave 1"]
    N_flyingrobots_reader_345["flyingrobots/reader#345: Claims: assemble proposals into verified sour..."]
    N_flyingrobots_reader_344["flyingrobots/reader#344: Claims: create a human-reviewed public evalua..."]
    N_flyingrobots_reader_358["flyingrobots/reader#358: Prose: analyze unsaved text through a bounded..."]
    N_flyingrobots_reader_128["flyingrobots/reader#128: Bounded Snap Pipeline: runtime coordinate ali..."]
    N_flyingrobots_reader_331["flyingrobots/reader#331: Debate: preserve round commitments as signed ..."]
    N_flyingrobots_reader_310["flyingrobots/reader#310: Show durable post-intake projection status"]
    N_flyingrobots_reader_323["flyingrobots/reader#323: Implement the decided coding-job path disclos..."]
    N_flyingrobots_reader_324["flyingrobots/reader#324: Make coding-job credential disclosure claims ..."]
    N_flyingrobots_reader_336["flyingrobots/reader#336: Citations: distinguish words quoted within th..."]
    N_flyingrobots_reader_337["flyingrobots/reader#337: Citations: show other indexed occurrences wit..."]
    N_flyingrobots_reader_351["flyingrobots/reader#351: Keyboard: open a connection from a named regi..."]
    N_flyingrobots_reader_354["flyingrobots/reader#354: Keyboard: browse library-wide unread threads ..."]
    N_flyingrobots_reader_96["flyingrobots/reader#96: Publish a ready-made Docker image so anyone c..."]
  end
  subgraph Wave2["Wave 2"]
    N_flyingrobots_reader_346["flyingrobots/reader#346: Claims: cache extraction results by source an..."]
    N_flyingrobots_reader_23["flyingrobots/reader#23: Surface prose lint in a writing scratchpad"]
    N_flyingrobots_reader_332["flyingrobots/reader#332: Debate: verify signed round history offline"]
    N_flyingrobots_reader_338["flyingrobots/reader#338: Citations: reveal a validated quote in the re..."]
    N_flyingrobots_reader_359["flyingrobots/reader#359: Scratch pad: display prose roles in the sourc..."]
  end
  subgraph Wave3["Wave 3"]
    N_flyingrobots_reader_347["flyingrobots/reader#347: Claims: run bounded proposals with retained r..."]
  end
  subgraph Wave4["Wave 4"]
    N_flyingrobots_reader_348["flyingrobots/reader#348: Claims: retain disagreement when combining re..."]
    N_flyingrobots_reader_349["flyingrobots/reader#349: Claims: evaluate small local models on the pu..."]
  end
  N_flyingrobots_reader_343 --> N_flyingrobots_reader_344
  N_flyingrobots_reader_343 --> N_flyingrobots_reader_345
  N_flyingrobots_reader_169 --> N_flyingrobots_reader_358
  N_flyingrobots_reader_335 --> N_flyingrobots_reader_336
  N_flyingrobots_reader_335 --> N_flyingrobots_reader_337
  N_flyingrobots_reader_335 --> N_flyingrobots_reader_338
  N_flyingrobots_reader_127 --> N_flyingrobots_reader_128
  N_flyingrobots_reader_330 --> N_flyingrobots_reader_331
  N_flyingrobots_reader_185 --> N_flyingrobots_reader_323
  N_flyingrobots_reader_185 --> N_flyingrobots_reader_324
  N_flyingrobots_reader_309 --> N_flyingrobots_reader_310
  N_flyingrobots_reader_350 --> N_flyingrobots_reader_351
  N_flyingrobots_reader_353 --> N_flyingrobots_reader_354
  N_flyingrobots_reader_360 --> N_flyingrobots_reader_96
  N_flyingrobots_reader_345 --> N_flyingrobots_reader_346
  N_flyingrobots_reader_344 --> N_flyingrobots_reader_348
  N_flyingrobots_reader_344 --> N_flyingrobots_reader_349
  N_flyingrobots_reader_358 --> N_flyingrobots_reader_23
  N_flyingrobots_reader_358 --> N_flyingrobots_reader_359
  N_flyingrobots_reader_128 --> N_flyingrobots_reader_338
  N_flyingrobots_reader_331 --> N_flyingrobots_reader_332
  N_flyingrobots_reader_346 --> N_flyingrobots_reader_347
  N_flyingrobots_reader_347 --> N_flyingrobots_reader_348
  N_flyingrobots_reader_347 --> N_flyingrobots_reader_349
```

## Prerequisite Edge Accounting

| Blocker | Blocked | Evidence |
| --- | --- | --- |
| flyingrobots/reader#127 | flyingrobots/reader#128 | frontmatter: flyingrobots/reader#128 .blocked_by flyingrobots/reader#127 |
| flyingrobots/reader#128 | flyingrobots/reader#338 | frontmatter: flyingrobots/reader#338 .blocked_by flyingrobots/reader#128 |
| flyingrobots/reader#169 | flyingrobots/reader#358 | frontmatter: flyingrobots/reader#358 .blocked_by flyingrobots/reader#169 |
| flyingrobots/reader#185 | flyingrobots/reader#323 | frontmatter: flyingrobots/reader#323 .blocked_by flyingrobots/reader#185 |
| flyingrobots/reader#185 | flyingrobots/reader#324 | frontmatter: flyingrobots/reader#324 .blocked_by flyingrobots/reader#185 |
| flyingrobots/reader#309 | flyingrobots/reader#310 | frontmatter: flyingrobots/reader#310 .blocked_by flyingrobots/reader#309 |
| flyingrobots/reader#330 | flyingrobots/reader#331 | frontmatter: flyingrobots/reader#331 .blocked_by flyingrobots/reader#330 |
| flyingrobots/reader#331 | flyingrobots/reader#332 | frontmatter: flyingrobots/reader#332 .blocked_by flyingrobots/reader#331 |
| flyingrobots/reader#335 | flyingrobots/reader#336 | frontmatter: flyingrobots/reader#336 .blocked_by flyingrobots/reader#335 |
| flyingrobots/reader#335 | flyingrobots/reader#337 | frontmatter: flyingrobots/reader#337 .blocked_by flyingrobots/reader#335 |
| flyingrobots/reader#335 | flyingrobots/reader#338 | frontmatter: flyingrobots/reader#338 .blocked_by flyingrobots/reader#335 |
| flyingrobots/reader#343 | flyingrobots/reader#344 | frontmatter: flyingrobots/reader#344 .blocked_by flyingrobots/reader#343 |
| flyingrobots/reader#343 | flyingrobots/reader#345 | frontmatter: flyingrobots/reader#345 .blocked_by flyingrobots/reader#343 |
| flyingrobots/reader#344 | flyingrobots/reader#348 | frontmatter: flyingrobots/reader#348 .blocked_by flyingrobots/reader#344 |
| flyingrobots/reader#344 | flyingrobots/reader#349 | frontmatter: flyingrobots/reader#349 .blocked_by flyingrobots/reader#344 |
| flyingrobots/reader#345 | flyingrobots/reader#346 | frontmatter: flyingrobots/reader#346 .blocked_by flyingrobots/reader#345 |
| flyingrobots/reader#346 | flyingrobots/reader#347 | frontmatter: flyingrobots/reader#347 .blocked_by flyingrobots/reader#346 |
| flyingrobots/reader#347 | flyingrobots/reader#348 | frontmatter: flyingrobots/reader#348 .blocked_by flyingrobots/reader#347 |
| flyingrobots/reader#347 | flyingrobots/reader#349 | frontmatter: flyingrobots/reader#349 .blocked_by flyingrobots/reader#347 |
| flyingrobots/reader#350 | flyingrobots/reader#351 | frontmatter: flyingrobots/reader#351 .blocked_by flyingrobots/reader#350 |
| flyingrobots/reader#353 | flyingrobots/reader#354 | frontmatter: flyingrobots/reader#354 .blocked_by flyingrobots/reader#353 |
| flyingrobots/reader#358 | flyingrobots/reader#23 | frontmatter: flyingrobots/reader#23 .blocked_by flyingrobots/reader#358 |
| flyingrobots/reader#358 | flyingrobots/reader#359 | frontmatter: flyingrobots/reader#359 .blocked_by flyingrobots/reader#358 |
| flyingrobots/reader#360 | flyingrobots/reader#96 | frontmatter: flyingrobots/reader#96 .blocked_by flyingrobots/reader#360 |

Recorded on GitHub but implied by a longer path (kept there as evidence, omitted from the reduced DAG):

- flyingrobots/reader#345 → flyingrobots/reader#347 (via flyingrobots/reader#346)

<!-- END GENERATED ISSUE DAG -->

</details>
