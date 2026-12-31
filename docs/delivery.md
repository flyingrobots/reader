# Delivery integration

A successful submission returns a receipt. With [automatic filing](inbox-runner.md#automatic-filing)
enabled on the web service, Reader can file the bundle before your next status
check. Use the original receipt ID to check for `filed` and `integrity: intact`.
Do not resubmit the same document with a new ID while waiting.

Reader accepts reports from other local projects through a reusable skill, delivery MCP tools, or a command-line helper. All routes use the same ingestion implementation. Delivery puts material in the inbox; it does not classify it or wake a librarian agent.

## Use it

In another project, ask **“Use $reader to write your report to Reader”** or **“Add this document to Reader.”** The skill records known provenance, delivers the document with its attachments, and returns a clickable document path and receipt ID. If MCP is unavailable in that session, the skill uses its local command helper.

For a new installation, start a fresh Codex session if the skill or tools do not appear. This is a local stdio integration: it does not make the library available to hosted chats. Agents on another of your machines can deliver over SSH; see [remote delivery](#remote-delivery-over-ssh).

Say “you got mail” in Reader when you want the librarian to file the delivered material. A successful submission reports `awaiting_filing` and `integrity: intact`; that is receipt of the material, not editorial review or cataloging.

The producing/delivering agent remains the courier. It does not claim inbox work, file its delivery, launch Process inbox or start an intake subagent as part of delivery or ordinary turn-end Upkeep. Cross-project Upkeep is observer-only. A separate active Reader librarian or explicitly assigned intake session owns filing; see [role selection and coordination](engagement.md#upkeep-operation). Delivery, filing and independent curatorial reading remain separate outcomes.

## Setup and dependencies

Supported execution environment: macOS or Linux, Python 3.11+, `uv`, and a local Codex installation for the provided installer. The reader-facing Markdown vault has no runtime dependency. Delivery uses Pydantic 2 and the official MCP Python SDK v1 maintenance line (`mcp>=1.28,<2`); `uv.lock` fixes the resolved environment.

Set `READER_ROOT` to your private vault path. From the separate code checkout:

```sh
uv sync --locked
python3 scripts/install.py --vault "$READER_ROOT"
uv run --locked pytest -q
uv run --locked python scripts/verify_installation.py
```

The installer registers `reader` through `codex mcp add` using this checkout's absolute virtual-environment interpreter and an explicit vault root. It installs Reader, Upkeep, and Reflective Reading skill symlinks; the Reader link is `$CODEX_HOME/skills/reader`, falling back to `~/.codex/skills/reader`. Runtime machine paths are generated during installation, not embedded in source. It refuses to overwrite an unrelated skill or an MCP entry with a different launch command. An identical installation is safe to repeat. The environment must already exist; the installer does not install packages or alter shell configuration.

The symlink keeps the installed skill current with the checked-out source. Keep this checkout available. Run `uv sync --locked` after dependency changes. If the checkout moves, remove the old Reader registration and skill symlink using the uninstall procedure, recreate the virtual environment at the new path, and reinstall.

For clients other than Codex, configure a stdio server whose executable is the Reader checkout's `.venv/bin/python` and whose arguments are `-m reader_mcp.cli --root /absolute/path/to/reader serve`. MCP does not need a network port, daemon, API key, or LM Studio model.

## Tools and request schema

`reader_ingest` takes one `submission` object. `reader_status` takes a `request_id` UUID. The CLI accepts the same submission object without a wrapper.

| Field | Contract |
| --- | --- |
| `request_id` | Required UUID; generate once per delivery and retain for retries |
| `title` | Required nonblank title, at most 500 characters |
| `filename` | Relative document destination; defaults to `report.md` |
| `document_path` | Absolute path to an existing regular local file; copies its bytes |
| `markdown` | Inline Markdown alternative; encoded as UTF-8 |
| `attachments` | Optional list of `{source_path, path}`; source is absolute, destination is bundle-relative |
| `provenance` | Optional known `project`, `source`, `author`, `report_date`, and `commit` strings; an explicit `privacy` filing limit is also supported |

Provide exactly one of `document_path` or `markdown`. Use an appropriate filename and extension for PDFs and other binary originals. Source dates are distinct from the server's UTC receipt timestamp. Unknown provenance is omitted rather than inferred. The service does not extract metadata from document contents or fetch source URLs.

MCP and CLI callers may set `provenance.privacy` to `normal` or `no-cloud`; `no-cloud` limits filing to local models. Omitting it uses the vault's configured default. `uploaded_by` is not a caller provenance field: MCP and CLI requests containing it are refused before a receipt is published, including when its value is empty or null. Only the authenticated web-upload handler supplies this identity, which remains part of the receipt and its retry fingerprint. Existing receipts are not rewritten.

Example submission JSON (replace the example UUID for a new delivery and use actual source paths):

```json
{
  "request_id": "76a45b24-ad61-4b4b-8bb9-c3dc883aebc9",
  "title": "Project audit report",
  "filename": "report.md",
  "document_path": "/absolute/path/to/report.md",
  "attachments": [
    {"source_path": "/absolute/path/to/chart.png", "path": "assets/chart.png"}
  ],
  "provenance": {"project": "example-project"}
}
```

For a report referencing `assets/chart.png`, the attachment destination above preserves the link. If the document is nested, destinations are still relative to the bundle root; account for the document's own directory. The service preserves paths but does not discover attachments or rewrite links. `receipt.json` and `index.md` are reserved at the bundle root; source documents with those names may be placed under `original/` with corresponding attachment paths.

Companion HTML, scripts, data and images use the same attachment contract. Include
every required file with its relative directory structure, for example
`implementation/index.html`, `implementation/app.js` and `assets/figure.svg`.
Filing moves the whole bundle together; it does not flatten attachments or copy
them into a second asset tree. This preserves source links and receipt hashes.
The [web reader](web.md#companion-attachments) previews HTML in isolation, displays
text companions and offers binary downloads. A source-text HTML view on an older
Reader does not establish that its assets were lost during intake. Check the
receipt's `integrity` before repairing or redelivering a bundle.

Paths reject traversal, absolute destinations, hidden components, backslashes, control characters, and several cross-platform filename hazards. Case-insensitive and Unicode-normalized duplicate destinations and file/directory collisions are rejected. Limits are 64 files total, 32 MiB per file, and 64 MiB total payload; inline Markdown additionally has an 8,388,608-character limit. Sources are explicitly selected local files; directories are not recursively imported. A source changing size or modification time during its read is rejected. Callers should finish writing before delivery; this is not a general snapshot of concurrently modified source trees.

## CLI fallback

From Reader:

```sh
uv run --locked reader --root "$READER_ROOT" ingest /absolute/path/to/submission.json
uv run --locked reader --root "$READER_ROOT" status RECEIPT_UUID
```

From any project, using the installed skill's location (adjust for a custom `CODEX_HOME`):

```sh
python3 "$HOME/.codex/skills/reader/scripts/reader.py" ingest /absolute/path/to/submission.json
python3 "$HOME/.codex/skills/reader/scripts/reader.py" status RECEIPT_UUID
```

Without `--root`, the core CLI uses `READER_ROOT`, then your default vault ([Which vault a command uses](separate-vault.md#which-vault-a-command-uses)), and `ingest -` reads JSON from standard input. It does not infer the vault from the calling project's current directory. Successful output is JSON; CLI failures exit nonzero and describe the error on stderr. MCP failures are tool errors. Neither adapter executes source content.

## Where arrivals wait

Arrivals wait in the ignored `.reader/inbox/`, out of sight of Obsidian and Git, and move into `library/` when filed. They keep the logical name `inbox/<arrival>` in queues, receipts' `bundle_path`, previews and URLs, so `document_path` is the only field that names the real location. `READER_INBOX` names another vault-relative folder.

A vault doesn't need an `inbox/` folder. If one exists, it still works as a drop box for people and older helpers: whenever arrivals are read, everything in it except `README.md` moves in, by rename. Nothing is overwritten. A name that's already taken stays where it is and is reported on the Inbox page, and symlinks stay put.

Because `.reader/` is ignored, waiting arrivals aren't in Git, the same as before. `git clean -fdx` would delete them, where `git clean -fd` would not. Back up the folder if you rely on it.

## Upload from the web

Reader Admin's **Publish** page uploads files into the inbox and files them, showing each step. "Publish" means filing into your private vault; nothing becomes public. Publish requests filing for that upload alone (`POST /api/inbox` with `arrivals`). If automatic filing has already started for it, Publish follows that run.

`POST /api/inbox/deliveries` takes the content type `application/vnd.reader.delivery`: one JSON header line, then each file's bytes in header order.

```json
{"upload": 1, "request_id": "UUID", "title": "A title", "privacy": "no-cloud",
 "provenance": {"author": "A. Writer"},
 "files": [{"path": "note.md", "bytes": 7, "sha256": "…"}]}
```

The first file is the main document. It uses the same ingest, receipts, retries and limits as other deliveries: 64 files, 32 MiB per file, 64 MiB in total. Access is the same as every other write: a browser on this machine or an approved Tailscale login, with Host and Origin checks and the page's write token. Sizes are refused from the header and `Content-Length` before the body is stored, two uploads run at once, and each has a 5-minute limit. `GET /api/inbox/deliveries?id=UUID` reports its state without local paths.

The server records `uploaded_by` from how it identified the request; a client cannot set it.

| `privacy` | Who can read it | Pushed with the vault |
| --- | --- | --- |
| `normal` | The whole [model order](inbox-runner.md#the-model-order) | Yes |
| `no-cloud` | Local model only. If none can answer, it is deferred and stays in the inbox | Yes, including its logged excerpts |
| `machine-only` | Nothing through Reader. Encrypted outside the vault | No |

The upload default is Normal. Change it on the Publish page with **Use this choice as the default**. The per-vault setting is stored in `.reader/uploads.json` as `{"default_privacy":"normal"}` (or `"no-cloud"`). `GET /api/upload-settings` reads it; `POST` saves it. Uploads, helper deliveries and dropped files with no privacy label use this setting; explicit choices and existing receipts remain unchanged. Machine-only requires an explicit choice.

### This machine only

The reader opens these as `/api/document?path=private/<id>[/<index>]`, with no names in the URL, under the same local-browser and session rules as `/api/private`.

A `machine-only` upload never enters the vault. It needs a browser on the vault machine with encrypted storage unlocked; any other request stores nothing. The server checks it in memory and passes it to git-cas over stdin, so no plaintext is written to disk. It skips the inbox, intake, catalogs, indexes, LLM logs and read records, so no model or Reader tool can find it.

- **Storage:** a bare Git repository at `~/.reader/private.git` (or under `READER_HOME`), mode `0700`, in git-cas's privacy-mode vault with `framed` AES-256-GCM. Titles and filenames are encrypted too. File sizes, the number of documents and random document IDs remain visible.
- **Guards:** before every write, Reader refuses if the repository has a Git remote, and restores its mode, `core.fsync` for objects and refs, and a `pre-push` hook that refuses every push. Someone can bypass a hook deliberately, so this guards against accidents.
- **Tool:** **Install encrypted storage** on the Publish page runs `npm ci --ignore-scripts` from a pinned lockfile into `~/.reader/tools/git-cas-bridge`. It needs Node.js and npm.
- **Unlocking:** the passphrase goes to the server once. The derived key stays in the server's memory, and the browser gets an `HttpOnly`, `SameSite=Strict` cookie. A session ends on Lock, on a server restart, or after 15 idle minutes. Five wrong passphrases block attempts for a minute.
- **Access:** `/api/private` and its sub-routes answer 404 to anything but a browser on this machine, and need the cookie as well as the page's token.
- **Encrypting a waiting delivery:** the Publish page can move an intact delivery from the inbox into encrypted storage, receipt included, without filing it. Reader reads the encrypted copy back and matches every file before it removes the inbox copy, and refuses while a filing run or an agent's claim could be using it.
- **Deleting:** this removes the document and prunes the repository's unreachable objects. It isn't secure erasure of the disk.

**Limits.** There is no passphrase recovery and no backup: a lost passphrase or a failed disk loses these files. This protects Reader's stored copy. It doesn't protect the original file wherever it came from, a document while it is open, or against a program that can read the server's memory or browser data while it's unlocked. A backup tool would copy only ciphertext. Reading happens only on this page, where an open document shows **Encrypted** and a lock under its title: Obsidian sees nothing, and these documents can't be highlighted or searched.

Other programs running as you can read `~/.reader/private.git`, but only as ciphertext.

## Delivery tokens

A token lets one named machine or agent deliver over HTTPS, as an alternative to an SSH key. Create and revoke tokens on the Publish page; only a browser on the vault machine can, and the secret is shown once. Reader stores only its hash in `.reader/delivery-tokens.json`, mode `0600`.

A token can `POST` deliveries and `GET` the status of receipts it uploaded. It can't read the library, see other receipts, use machine-only storage or start filing, so it can't spend a model's usage. Its uploads wait in the inbox until someone files them, and `uploaded_by` records its name.

A token doesn't open a new door. The request must still reach Reader: from this machine, or through `tailscale serve` from an approved Tailscale login. Public (Funnel) requests stay refused.

**Quotas.** Each token and each tailnet login gets 200 uploads and 512 MiB per UTC day, checked from `Content-Length` before the body is read. A browser on this machine has no quota. Refused uploads answer 400 and store nothing.

To use one from another machine, run this and paste the token:

```sh
python3 /path/to/skills/reader/scripts/reader.py remote-token-setup https://reader.example.ts.net
```

The helper's `ingest` and `status` then use HTTPS, and nothing else is available. It refuses to send a token over plain HTTP except to this machine. Delete `~/.config/reader/remote.json` to stop.

## Remote delivery over SSH

Remote delivery is optional and off by default. Nothing listens on the network, and nothing changes on either machine until you run `remote-setup`. Without `~/.config/reader/remote.json`, the helper behaves exactly as described above.

Once set up, another computer can deliver into this vault's inbox through the skill's command helper. The delivering machine needs Python 3, OpenSSH and a copy of the Reader skill (for example a clone of this repository with `skills/reader` linked into its agent's skills folder). It does not need the Reader environment or a vault. The vault machine needs SSH login enabled (on macOS, System Settings → General → Sharing → Remote Login), an installed Reader checkout, and `python3` on the login `PATH`.

Set it up once, from the delivering machine, in a terminal where you can type the vault machine's password:

```sh
python3 /path/to/skills/reader/scripts/reader.py remote-setup user@vault-host
```

`remote-setup` checks whether a working Reader key is already configured and stops if it is. Otherwise it creates a dedicated key (`~/.ssh/reader_ed25519`, no passphrase unless `--passphrase`), logs in once with your existing SSH credentials or password, and runs `remote-authorize` on the vault machine. That adds one entry to the vault user's `~/.ssh/authorized_keys`:

```text
restrict,command="/path/to/.reader/bin/reader remote-gate --scope deliver" ssh-ed25519 AAAA… reader-remote@laptop
```

`restrict` disables shells, terminals, port, agent and X11 forwarding for that key; the forced command means it can run only `remote-gate`. Setup then writes `~/.config/reader/remote.json` (mode 600) on the delivering machine and verifies the key in batch mode. It changes nothing else: no SSH client configuration, and no other `authorized_keys` line. Rerunning is safe; `--force` reauthorizes, and a scope change replaces the Reader entry. If the same key is already authorized without the forced command, `remote-authorize` refuses rather than restricting a key used for other logins. `remote-authorize` holds a lock on `authorized_keys.reader-lock` while it updates the file, so setups from two machines at once keep both keys. If `ssh-agent` holds the Reader key, the authorization login can reach the gate instead of a shell; setup detects the refusal and retries once with `IdentitiesOnly=yes`. Every Reader SSH call passes `-S none`, so a `ControlMaster` connection authenticated with other credentials is never reused. Options: `--port`, `--key` (saved as an absolute path), `--passphrase` (then load it into `ssh-agent`), `--server-helper PATH` when the vault machine has no launcher and its helper is not in `~/.claude/skills/reader` or `$CODEX_HOME/skills/reader`, and `--scope`.

| Scope | Allowed operations |
| --- | --- |
| `deliver` (default) | `ingest`, `status`, `ping` |
| `library` | also `search`, `read`, `annotate`, and `serve` (the MCP server over SSH) |

`deliver` cannot read library contents. Choose `library` only for a machine you would trust with the whole vault: anyone holding that key file can read it.

While `remote.json` exists, the helper sends commands to the vault machine instead of looking for a local checkout (`READER_REMOTE=local` overrides this, and `READER_REMOTE_CONFIG` names another config file). `ingest` reads `document_path` and attachment sources on the delivering machine, sends their bytes after a JSON header line with each file's length and SHA-256, and the gate stages them under the vault's ignored `.reader/remote-staging/`, checks them, runs the ordinary ingest, and removes the staging copy. Receipts, retries and limits are the same as local delivery; because the receipt fingerprint excludes source paths, retrying with the same UUID returns the original receipt. The returned `document_path` is a path on the vault machine.

With `library` scope, an MCP client on the delivering machine can launch `ssh -i ~/.ssh/reader_ed25519 -o IdentitiesOnly=yes user@vault-host reader-remote serve` as its stdio command. The gate always starts that server with `serve --inline-only`, so `reader_ingest` refuses `document_path` and attachments, which would otherwise name files on the vault machine; use the helper to deliver files.

**The stable launcher.** Keys name `~/.reader/bin/reader`, a small script that starts the current checkout's helper with whichever `python3` is available. So a moved checkout or a replaced Python does not break any key: rerun `scripts/install.py`, which rewrites the launcher, and every key works again. `remote-authorize` writes the launcher if none works yet, and keeps one that does. It refuses to point the launcher into a linked Git worktree, which can be removed while keys still rely on it. `READER_HOME` names another folder than `~/.reader`.

A key can still break if its checkout is deleted, or if it was registered before the launcher existed. `reader_service.py status` lists each key's health under `delivery_keys`, and Reader Admin's Inbox page warns when any key cannot start, showing a count only. To repair one, rerun `remote-setup --force` on the delivering machine. On the vault machine you can instead pipe the key's public line to `reader.py remote-authorize --scope deliver`.

Use a stable address for the vault machine, such as its local hostname or a private network name (Tailscale, WireGuard). Exposing SSH to the internet is outside this design. To revoke a machine, delete its `reader-remote` line from the vault user's `authorized_keys`; delete `remote.json` and the key on the delivering machine to return it to local mode.

## Receipts, retries, and filing

Each accepted request publishes the arrival `inbox/<uuid>/` containing its payloads and `receipt.json`. The receipt records a schema version, ID, title, document path relative to the bundle, optional provenance, UTC receipt time, per-file byte lengths and SHA-256 hashes, and a fingerprint of the submission's title, document path, provenance, and file descriptors. It is a content integrity record, not a cryptographic signature or proof that a report's claims are true.

The response adds `bundle_path` relative to the vault, an absolute `document_path` for clickable links, `status`, `integrity`, and per-file `issues`. A status lookup scans receipts in inbox and library and verifies current payloads. The states are:

| State | Meaning |
| --- | --- |
| `awaiting_filing` | Receipt located in the inbox |
| `filed` | Receipt located in the library |
| `not_found` | No matching receipt; disappearance is never treated as successful filing |
| `integrity: intact` | Every receipted payload matches its recorded bytes |
| `integrity: needs_attention` | A payload is changed, missing, or resolves outside its bundle |

Reusing an ID with the same title, provenance, destinations, and bytes returns the existing receipt, including after filing. Different input under that ID is rejected. An existing damaged delivery is not overwritten. When a reply is lost, query status first; retry the same request if needed. Retries using file paths need those sources still available. Two identical reports submitted under different UUIDs are separate deliveries; global deduplication is not implemented.

To file a receipted bundle, move the entire directory to `library/<collection>/<descriptive-name>/`, preserving receipt and payload bytes. Add an `index.md` catalog note with required Reader frontmatter, context, and relative links to the original document. During filing, apply the [wide-md reading-copy procedure](reading-copies.md) to Markdown reading documents and link created derivatives alongside their unchanged originals. Link this note from the collection catalog. Check the receipt again and require `filed` plus `intact`. Receipt lookup finds the new folder without an external database. If two copies of a receipt remain, lookup fails explicitly rather than choosing one. Do not change receipt fields to conceal changed payloads.

## Failure handling and recovery

Files are staged under ignored `.reader/staging/`. Cooperating processes serialize publication through `.reader/ingest.lock`. Payloads and the receipt are written before a single directory rename makes the complete bundle visible in the inbox. Ordinary failures clean their staging folder; a killed process can leave hidden staging residue. Complete bundles already published before a lost response remain discoverable by ID.

Before cleaning staging residue, stop active Reader server/client processes, inspect the leftover files, and check the corresponding receipt ID. Retain recoverable material until the original or a complete delivery is verified. Only remove the specific abandoned staging directory you have inspected. Never clear the inbox or library to recover from a failed submission. This design addresses process interruption and cooperating local writers; it is not a power-loss durability guarantee or protection against hostile filesystem mutation. Local receipts are not remote backups.

The MCP process has the operating-system access of its local caller and may read explicitly supplied paths, including resolved symlink sources. It exposes only local stdio, with no remote authentication layer of its own. Remote access goes only through the restricted SSH gate described above; do not expose the server in any other way. Payload size limits apply after protocol decoding, so they are not a transport-level memory isolation mechanism.

## Verification and removal

`uv run --locked pytest -q` runs isolated functional tests. `scripts/verify_installation.py` additionally reads the actual Codex Reader registration, launches its stdio command from a temporary external project, delivers a Markdown document and binary attachment into the real inbox, checks status, and retries through the installed skill helper. It removes only its own verified temporary bundle. If that fixture has changed, it leaves it for inspection. It does not start a model session or verify automatic conversational skill selection.

The skill's frontmatter can be checked with the skill-creator package's `scripts/quick_validate.py` when available; that validator requires PyYAML. When validating installation, compare parsed Codex settings before and after to check that unrelated configuration is preserved. Record observed versions and results in `activity/`. Whole-library link validation, real Obsidian rendering, and automatic classification are not provided by these delivery checks. Search has its own [verification procedure](search.md#verification).

`tests/test_remote_delivery.py` covers remote delivery without a network: framing, damaged streams, malformed headers and arguments, scope refusals and dispatch, the inline-only MCP session, concurrent `authorized_keys` updates, setup's agent-key retry, and the helper in remote mode through a stand-in `ssh` (`READER_SSH`). To check a real SSH path, run a throwaway `sshd` as your own user on a loopback port with its own host key, `AuthorizedKeysFile`, and `SetEnv READER_AUTHORIZED_KEYS=… READER_ROOT=<test vault>`, point `READER_SSH` at a wrapper that adds `-p` and a temporary known-hosts file, and run `remote-setup`, `ingest`, a retry, and a refused shell login.

To uninstall, stop active clients, run `codex mcp remove reader`, and remove only the installed `reader` skill symlink after checking its target. The repository, inbox bundles, library, and receipts remain intact. The virtual environment can be recreated with `uv sync --locked`; it contains no canonical library documents.

Implementation references: [official MCP Python SDK v1](https://py.sdk.modelcontextprotocol.io/v1/) and [official Codex MCP configuration](https://developers.openai.com/codex/mcp).

The same server also exposes shared [highlight/thread tools](annotations.md), plus `reader_search` and `reader_read`; see [library search](search.md). Delivery does not refresh the search index, which covers filed library material only.

## Code and vault locations

This reference describes the configured private vault unless a code checkout is explicitly named. See [separate-vault installation](separate-vault.md). Run software setup/build commands in the code checkout and pass the private vault explicitly to CLI commands and the plugin installer. `$READER_ROOT` is the private vault path. Source documents, runtime stores, and reading activity stay in the vault.
