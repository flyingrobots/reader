# 17. Choose a model at each Reader task

Date: 2026-12-28

## Status

Accepted

## Context

An inbox arrival can need a collection choice, a full editorial decision or
several passes over a large inventory. These calls have different costs and
evidence. A single provider default also couples a quick diagnostic to article
chat, and a single art model couples writing a brief to repairing a scene.
Changing the default to tune one step changes many others.

## Decision

Use the existing Admin → Models route to set optional model IDs. Give each
task its own row and each eligible provider or registered voice its own field.
A blank field inherits the previous behavior. Keep the provider URL, credentials,
voice identity, allowed tools and job permissions separate from model IDs.

| Caller | Selections |
| --- | --- |
| Inbox | Collection choice, full classification, metadata fragments, inventory parts and synthesis. Each can prefer one already enabled provider and set an ID per provider. |
| Voice runner | Article reply, listening, joining a conversation, quiz generation, quiz review and article prompts. Each can choose a model per voice. |
| Art | Brief, scene and repair. Each can choose a model for the local endpoint and each supported voice. |
| Coding jobs | Host and devcontainer jobs have separate Codex and Claude choices. The repository policy still selects the allowed agent and permission mode. |
| Diagnostics | A separate local model for the sanity check. The article chat voice keeps its own selection. |
| Local queue and search | Standfirsts, key terms and search embeddings retain their existing settings. Query and document embeddings must use the same model and vector space. |

Keep the optional overrides in the vault’s ignored `.reader/task-models.json`.
The server validates each task, field and model ID, checks the previous saved
values and replaces the file atomically. A separate file lets older clients save
filing settings without erasing the task choices. Opening or saving this editor
never calls a model. An explicit process override wins over a preferred inbox
provider. The privacy filter applies to every intake call. Private arrivals also
require the local endpoint to be on the same machine.

## Consequences

Existing vaults need no migration. The selection takes effect on subsequent
calls. A model ID does not establish availability or capability. A task retains
the existing provider failure and retry rules. Original sources, saved prompts
and queued local work keep their existing identities.

Reader sets a single model argument on supported CLIs. An arbitrary wrapper
must declare a model argument to participate. Manual voices and external
services that choose their own models have no editable command in this form.
Model selection grants no new permission to run a tool or transmit a document.

## Verification

Use the synthetic fixtures in `tests/test_task_models.py`, `tests/test_model_chain.py`,
`tests/test_chats.py`, `tests/test_art.py`, `tests/test_llm_check.py` and the coding
job suites. The browser fixture in `tests/web_model_order.cjs` exercises the saved
settings, independent overrides, reset, cancellation, refusal and a phone layout.
