# Deterministic inbox processing

[ADR 0001](decisions/0001-private-vault-intake.md) records the accepted,
not-yet-implemented changes to repair catalog dates, admit private submissions
and distinguish filing permission from cloud-processing consent. The procedures
below describe the existing implementation.

The `reader inbox` executable is the entry point. It starts the deterministic
script without requiring a skill or an agent session. Reader's **You got mail**
and Obsidian's **Process inbox** call the same supervisor; the optional
`you-got-mail` skill is a convenience adapter. By default filing starts manually.
The workflow requires an existing Reader environment, an
initialized vault Git repository with a configured commit identity, git-locks,
and at least one usable model: see [the model order](#the-model-order). Install the pinned wide-md companion for
reading derivatives; formatter refusals remain visible in the report. Existing
library documents must already have valid catalog metadata; intake reports any
required catalog migration before moving its first arrival.

The script owns inventory, preservation, filing, validation and commits. A model
supplies bounded editorial decisions through a JSON schema. It runs without tools,
the operator's MCP/app configuration, subagents, web search or project instructions.
Existing legacy permission arguments remain accepted for older clients, but do not
grant the editorial model write access.

## Automatic filing

Set `READER_AUTOFILE=1` on the Reader web service and restart it to enable
[automatic filing](decisions/0030-automatic-filing.md). For a managed Mac
installation, include `--env READER_AUTOFILE=1` in the service install
command. Set the value to `0` to disable it. Enable only one service per vault.

The service checks every ten seconds, including after a restart. Existing
eligible receipt bundles can start filing as soon as the service starts.
Review the filing model order and privacy defaults **before** enabling it.
This can invoke models and create local commits without another click.
The [pending work step](#filing-and-verification) can also commit unfinished
library writing and index changes separately before filing.
Use **Backstage → Inbox** for progress and receipts. Manual processing
remains available for loose drops and for deliveries that were deferred.
A held delivery stays out of the batch until released.

The watcher leaves the legacy drop box alone. Use manual intake for loose files,
bundles still in the legacy folder, and uploads from delivery-only tokens.
A scoped Publish start follows the latest automatic batch when it contains
that receipt, even if already finished. Use **You got mail** or the CLI to
retry a deferred receipt explicitly.
Encrypting a waiting delivery and filing are mutually exclusive.

The supervisor tracks manual and automatic attempts in the ignored
`.reader/inbox-runner/auto-attempts.json`. It skips repeated automatic
attempts for the same waiting delivery. After a failure or stop, inspect
the run and resume with **You got mail**. Do not remove its checkpoint.
If the service is offline, deliveries wait in the inbox.

When local processing is enabled, Reader budgets the prompt including the
response schema. Large inputs use multiple bounded requests and a synthesis
step. The receipt and all attachments stay together.

## The model order

Each decision walks a prescribed order: Codex, then Claude, then agy, then the
local model. Any failure moves to the next provider: not installed, out of usage,
not signed in, timed out, unreachable, or an answer that fails validation. A
provider found missing, out of usage or signed out is not asked again in that run.
Stopping a run stops the walk. If every provider fails, the run fails with each
reason, its queue is kept, and retrying resumes it. An arrival limited to the local model is deferred
instead and stays in the inbox, so waiting for a local model holds nothing else back.

Every step appears as it happens, naming the provider and the reason but never
source text: as a line in the Activity transcript, and under `model_chain` in
`GET /api/inbox`. The provider that decided each arrival is recorded as
`editorial_models` in the batch evidence, because the quality of a title or
description depends on it. Each decision's prompt, steps and accepted answer are
archived under `logs/llm/inbox/` and committed on their own at the end of the run.
For local calls, open **Admin → LLM logs**, filter to **inbox**, and open the
decision entry. `local-request.json` holds the request body Reader sent,
including the model name, messages, token cap and strict JSON Schema in
`response_format`. Reader still applies its editorial validator to the reply.
`local-response.json` holds the reply text before parsing and any finish reason
or usage the server supplied. Reader records the reply even when it fails
parsing or validation. If the server reports a length stop, the attempt records
`token-cap` and archives the number of output events, reasoning characters and
answer characters alongside any partial reply.

| Provider | How it is confined |
| --- | --- |
| Codex | `--sandbox read-only`, ignoring user configuration, with its tool features disabled |
| Claude | `--tools ""`, no setting sources, no MCP servers, no session persistence |
| agy | An empty scratch workspace whose `PreToolUse` hook denies every tool except `finish`. agy has no flag that removes its tools: `--mode plan` and `--sandbox` still allowed reads and writes when tested. An answer is discarded if the workspace changed. agy keeps its own conversation history under `~/.gemini`, so excerpts are retained there |
| Local | The Reader Admin provider, over HTTP, under the workstation GPU lock. No tools exist. A prompt over about 24,000 tokens is refused rather than truncated |

Codex, Claude and agy send excerpts to their vendors. Remove a provider from the
order to prevent that. Local-model decisions pass the same validation but have not
been shown to match the others' editorial quality.

Filing is librarian work, and Codex is the librarian. Any other provider is told in
its prompt that the librarian is out of office and that it is a stand-in for this one
task, not to adopt the librarian's persona, voice or name. The transcript says who is
standing in, and the archive's `meta.json` records `stand_in`.

An arrival uses the whole order if its receipt says `"privacy": "normal"`. A receipt with no level or a dropped file with no receipt uses the saved inbox default (initially Normal), configurable on Publish. Explicit `no-cloud` or an unrecognized level only uses the local model. Existing per-arrival choices still take precedence.

Receipts stay as delivered, so what you decide about an arrival lives in ignored `.reader/arrival-choices.json`, from the Inbox page or `reader inbox hold|release|allow-cloud ARRIVAL`:

- **Hold** keeps the arrival out of every run, including a run that names it with `--only`. It leaves no trace in the batch record, unless the hold arrives after the run's queue was frozen. Then the arrival is deferred before its model call, and the batch record keeps its name and hashes. A hold can't stop a model call already under way or filing already decided.
- **Allow cloud models** lets the arrival use the whole order. What a cloud model reads can't be recalled.

An unreadable or invalid choices file stops the run, since it might be holding something. Setting `READER_UNMARKED_PRIVACY=normal` in the server's environment treats arrivals with no level as `normal`, for a machine with no local model.

`--only ARRIVAL` (repeatable) and `arrivals` on `POST /api/inbox` limit a new run to those arrivals. A retry of a failed or interrupted run resumes its frozen queue instead, so a chosen arrival waits until that queue finishes.

The chain otherwise serves decisions that belong to no one. Voice turns and coding jobs do
not use it: an answer under one voice's name written by another provider would
forge that voice, and coding jobs run with write access.

**Settings** are per machine, in the ignored `.reader/model-chain.json`, edited on
Reader Admin's Models page (*Filing models*), and served by `GET` and
`POST /api/model-chain`:

```json
{"order": ["codex", "claude", "agy", "local"],
 "local": {"start": "lmstudio", "command": [], "model": ""},
 "claude": {"model": "opus"}}
```

`claude.model` is always passed to Claude Code as `--model`, so the CLI's own
interactive default never decides whether filing works. It defaults to the `opus`
alias, which the CLI resolves to its current Opus. If the CLI says it does not
recognize a configured name, the call is retried once with `opus`, and the
transcript records a `model-fallback` step naming the rejected model. Saving the
settings without a `claude` field keeps the saved model.

`local.start` says what to do when the local model is not ready: `off` fails over
with that reason; `lmstudio` (the default) runs `lms server start` and loads
`local.model`; `command` runs `local.command`. The command is an argument list with
an absolute program path, run without a shell, with a 5-minute limit. Only a browser
on the vault machine can see or change it, since it names a program to run there.
Shell aliases are not available: name the script itself. An empty `local.model` uses
the first text model the server lists. When LM Studio has just-in-time loading
disabled and no text model loaded, set `local.model` to an installed model ID.
With `local.start` set to `lmstudio`, Reader loads that model when the running
server’s native model endpoint reports that it is unloaded, even if the list
is empty. If the native endpoint is unavailable, the load state is unknown
and Reader tries chat directly. If the `lms` command is unavailable
and the running server lists the configured model, Reader lets the server load
it on the first chat request. Startup commands and `lms` apply only to a
loopback endpoint. A server on another machine manages its own models.
Reader checks remote reachability before waiting for the GPU lock. The lock
covers workstation startup, local model loading and all chat requests.
For HTTP errors reported by model discovery (`/models`) or chat, the run
summary shows the status and the call log retains a bounded, key-redacted
error. Reader omits error bodies larger than 4,096 bytes to avoid storing
truncated keys. A missing discovery endpoint (404) counts as an empty model list.
The optional native endpoint supplies load state only.
`READER_MODEL_CHAIN=codex,claude` overrides the order
for one process.

### Choosing a model for each filing step

In [Models by task](topics/models.md#models-by-task), select the collection
choice, full arrival, metadata, inventory or synthesis task. The preferred
provider goes first only if already enabled and permitted. Explicit
`READER_MODEL_CHAIN` order takes precedence. Private intake also checks
that the local endpoint is on this machine before sending a request.
Deterministic decisions still skip inference.

## Entry points

From the installed code checkout, invoke the executable directly:

```sh
.venv/bin/reader --root /path/to/vault inbox status
.venv/bin/reader --root /path/to/vault inbox start
.venv/bin/reader --root /path/to/vault inbox status
.venv/bin/reader --root /path/to/vault inbox stop
```

With `reader` on PATH, omit `.venv/bin/`. `READER_ROOT` can supply the vault path.
The executable dispatches to the supervisor, which invokes the intake script;
the intake script invokes the LLM and resumes deterministic processing afterward.
Neither script loads the optional ingress skill.
`start` returns the run identity without waiting. Inspect `status` for completion
and the report; use `stop` for explicit cancellation. These commands never push
or publish. A successful launch is not a completed import.

Only one supervisor runs per vault. Existing Upkeep intake claims and active
voice-chat turns block admission. Finish or reconcile those owners before
starting. A starting, running or interrupted inbox job blocks new Upkeep claims.

## Selection and editorial work

The runner freezes the selected file inventory, including substantive hidden
attachments. It rejects symlinks, embedded Git metadata, non-regular entries,
changing sources and invalid delivery receipts. It hashes every source before
classification. Receipts must have a canonical UUID, fit the delivery store's
128 KiB lookup limit, and uniquely identify their arrival. Later arrivals are
outside this queue.

The delivery's declared primary document gets excerpt priority over attachments.
The catalog planner checks incoming sources before filing. Unsupported wrapper
filenames containing `[]|#` and incompatible source metadata are deferred with a
diagnostic, preserving their original names and bytes. Identical raw bundles remain
distinct arrivals, with destinations bound to both arrival identity and content.
Before moving a fresh batch, the script checks aggregate catalog file capacity,
reserving catalog notes, collection indexes, possible reading copies and local
image assets. This count is conservative when formatting changes nothing or
several image references share one asset.
Byte admission also reserves the journal's existing 128 MiB generated-output
budget, so generated files cannot push an admitted batch over catalog capacity.

The script automatically partitions the queue into sequential commit batches,
keeping every original delivery bundle intact. It also partitions oversized
editorial context, including oversized provenance, into bounded calls and
combines their structured observations.
These are internal work boundaries: the user does not split deliveries or choose
chunk sizes. Completed model responses are cached by context hash in the journal
so an interrupted classification can resume without repeating those calls.

Context contains receipt provenance, the file inventory, existing collections,
configured `existing_projects` from `indexes/settings.json` when present,
and at most 96 KiB of excerpt and embedded-metadata UTF-8 payloads, with at most
16,000 bytes from one file. Inventory, context labels and JSON framing are separate
from this payload budget; oversized context uses the partitioning described above. Coverage
is explicit; a filename or truncated excerpt is not full reading. A model returns
the source key and snapshot hash, a file/defer decision, collection, slug, title,
source-stated author, canonical project (or empty), bounded description and defer reason. Unknown authorship
and project stay empty. An author naming the vault's librarian is not a source author: the model's author,
receipt provenance, source frontmatter and opening byline are each checked against `navigation_author` from
`indexes/settings.json` (default `Reader`) with the rules in [Browsing](browsing.md). A match is skipped, and intake
takes the next of those that isn't the librarian; the catalog author stays empty only when none is left. Intake reads those settings before it moves anything and refuses to file while they
are invalid. Invalid output or stale identity cannot authorize filing. Original
writing namespaces belonging to Reader librarian, Agy and Claude are reserved,
as are directory names excluded by Browse, such as `assets`, `reading` and `evidence`.

For a delivery whose primary file is a diff (`.diff`), JSON (`.json`) or Zsh
script (`.zsh`), Reader checks a bounded prefix locally for nonblank UTF-8
text without NUL bytes. It uses the delivery title, file type and byte count
to describe the item. A matching project collection permits the usual
deterministic filing. Reader never runs the script, sends these file bodies
to the model or uses the receipt itself as reading material. This check
does not validate the file syntax or add support for displaying the format.
See [ADR 0008](decisions/0008-deterministic-intake-classification.md) for the
sample limits and filing criteria.

PDFs supply extracted text and embedded title/author fields through the existing
`pypdf` dependency. Metadata is labelled untrusted and never becomes verified
authorship or filing authority. Extracted restriction markings remain visible to
the editor. Each excerpt is explicitly incomplete: text extraction does not
establish image, layout or whole-document reading. Originals remain unchanged.

Extraction admits a regular file of at most 32 MiB through a read-only descriptor,
then hashes the exact bytes against the frozen inventory before parsing. A separate
child extracts text from at most the first 16 pages; the parser may inspect more of
the page tree. Title and author each receive at most 512 UTF-8 bytes, charged to
the same payload budget. A context call attempts at most eight PDFs within a shared
20-second work deadline. Unlisted PDFs remain in the inventory and are labelled
unread. Markdown and text companions can still supply evidence.

Each child has a five-second wall deadline and a two-second CPU limit, preserving
any tighter inherited limit. Linux also enforces a 512 MiB address-space limit;
Linux and macOS sample the child's resident memory against 512 MiB every 20 ms
while supervising output. Sampling is not a hard peak-memory guarantee on macOS.
Unmeasurable live children are refused. The parent caps serialized output at
128 KiB and kills and reaps the direct child on failure or interruption. The
trusted parser creates no subprocesses or new session and remains inside the
intake supervisor's process group. These controls are not an OS security sandbox.

Scanned/no-text, encrypted, malformed, changed and resource-refused PDFs carry an
explicit reason. A PDF-containing arrival with no readable excerpt defers without
invoking an editorial model. Mixed readable evidence can still reach the model
with the PDF refusal attached. Supply an unlocked or text-bearing source, correct
a malformed file, or request human review; extraction does not add OCR or silently
raise limits. A changed source requires a fresh intake snapshot. Tests for this
boundary are `tests/test_intake_pdf.py` and `tests/test_pdf_context_limits.py`.

## Filing and verification

Each destination is `library/<collection>/<slug>-<arrival-identity-prefix>/`. The whole
bundle moves into `originals/`; raw single files use the same layout. Receipts
and original bytes remain unchanged. Catalog metadata uses independent sidecars
for these originals, including supplied frontmatter that is invalid or already
contains identity fields. Sibling reading copies retain their relative link
base. [Portable link repairs](portable-links.md) run on originals and derivatives.
The frozen paths of all arrivals in a commit batch map to their preserved
destinations, so absolute inbox links to attachments or other arrivals in that
batch keep working after filing. Repair records retain that mapping for later
repair passes without changing the source URLs.
Browse and curation associate a receipt beneath `originals/` with the outer
catalog, retaining its identity, primary document, provenance and arrival time.

The script acquires the vault's shared repository locks before mutation. It
refuses unrelated dirty catalog/navigation outputs. Every generated write has a
write-ahead hash and prepared bytes; retry accepts only its expected before/after
state. It verifies payload hashes, receipt integrity, catalog SQL consistency and
opted-in browse navigation, then commits exact owned files with normal Git hooks.
Another participant's staged files and later arrivals are excluded.

Uncommitted work under `library/` and `writings/`, or in the generated `catalog/`,
`indexes/`, `README.md` and `link-repairs/` that filing rewrites, does not block
filing. Before any arrival moves, intake commits every such change that is not the batch's own
(for example, a voice's new essay and its index link) in a separate commit,
*Commit pending library work before Reader inbox batch …*, whose body lists the
paths. Hooks run normally: a refusal stops the batch with its arrivals still in
the inbox and the work unchanged. Documents that the catalog can only describe
by a sidecar under `catalog/metadata/` are then cataloged in the batch commit;
intake never rewrites another document's own bytes or frontmatter, and still
refuses a library that needs that. Other app state, such as `annotations/`,
`engagement/` and `bookmarks/`, is never swept. The batch record and run report
name the sweep commit and its paths under `swept`.

Canonical batch evidence lives in `activity/intake/<batch-id>.json`. Mechanical
filing does not mark independent reading, advance curation receipts or generate
quota-driven reaction essays. Search indexing remains a separate explicit action.

## Recovery and limits

Ignored `.reader/inbox-runner/` retains the frozen queue, pending batch journal,
prepared output blobs, model context, schema, structured responses, state, logs
and final result. A failed or stopped run keeps its queue and journal. Resolve
the reported cause, then explicitly retry `start`, including when the inbox is
empty because the batch already moved. Retries reconcile recorded destinations
and bytes; they never infer completion from an empty inbox.

In Admin, open **Run details** for a failed run to see the end of its stderr log.
When Reader receives and rejects a local model reply, this log includes the
model name, the rejection reason and the reply as JSON-quoted text. Long replies
show the beginning and end with a truncation marker. The reply can quote the
arrival and is kept in the ignored run log until the next run or retry replaces it.

A hook refusal remains an uncommitted batch. Repair the hook's reported cause;
do not bypass it. The built-in whitespace check covers generated outputs, not
preserved payloads. A vault hook that rejects original source whitespace requires
an explicit hook-policy decision; never edit preserved source bytes to appease it. Changed source bytes or edits to a journal-owned output require
reconciliation. Preserve both versions and the journal rather than deleting
records to force a restart. A previously existing destination is a conflict.

If the supervisor disappears, status becomes interrupted. Verify the recorded
supervisor and owned process groups, stop only processes confirmed to belong to
that run, then remove only stale `state.json` to permit a retry. Keep `queue.json`,
`pending.json` and prepared blobs. A lock left by a forcibly killed worker retains
its recorded lease; never steal another owner's acquisition.

The supervisor allows at most 30 minutes without script-owned progress. A completed
snapshot, a step down the model order, validated model response, recorded decision,
entry into filing, or committed batch renews that deadline. Model output streaming alone does not. Each
filing stage remains bounded to 30 minutes, within its 40-minute repository lease.
A finite frozen queue can span several such stages without manual restarts.

**Progress.** Each counted checkpoint in `progress.json` also carries `done` and `total`, in arrivals: reading
counts arrivals snapshotted; classification (a `decision` checkpoint as soon as the queue is frozen, then one per
recorded decision), filing and committed count arrivals decided, including those an earlier, resumed batch decided.
Steps without counts (a step down the model order) keep the last counts. The supervisor copies `phase` and, when
`done` and `total` are integers with `0 ≤ done ≤ total` and `total > 0`, `progress` (`{"done", "total"}`) into its
state; `/api/inbox` reports both on the runner, and Admin › Inbox draws a progress bar from them (reading is the
first tenth, classification most of the rest, and a fully committed queue the end). Implausible counts are ignored,
never shown.
Cancellation allows up to 35 seconds for cleanup, including the 30-second lock
release call, before forcefully terminating remaining descendants.

The supervisor retains its 50 GiB host free-space reserve,
4 GiB runtime-data and process-memory bounds, 16 MiB aggregate output budget and
8 MiB per-stream cap. It tracks descendant process groups and terminates them on
cancellation or monitoring failure. The existing bounded-tmpfs exception applies
in test workers. These process controls are not filesystem quotas. Inputs remain
subject to the existing inbox/catalog capacity guards. Editorial calls have a
10-minute timeout and bounded input/output; automatic partitioning handles call
size, while invalid responses and exhausted resource budgets remain explicit
failures with recovery evidence.

Prepared generated output is capped at 128 MiB per commit batch. Queue/journal
JSON is capped at 8 MiB. Superseded prepared blobs are reclaimed only after their
replacement journal record is durable; blobs still referenced by another output
remain available for replay. Local image imports and link records have their own
[documented limits](portable-links.md). No heavy build or arbitrary source command
is part of intake. Each provider's account and authentication state is managed by
that provider outside Reader's disposable runtime output.

## Verification

Use the repository's guarded Python runner for `tests/test_intake.py`,
`tests/test_inbox_runner.py`, `tests/test_inbox_view.py`, and
`tests/test_portable_links.py`; then run the full checks before landing. Synthetic
fixtures exercise preservation, hidden attachments, context partitioning, later
arrivals, invalid decisions, source mutation, write interruption, hook failure,
retry ownership and child-process cancellation. A real authenticated model trial
and installed entry-point check are separate acceptance evidence.
