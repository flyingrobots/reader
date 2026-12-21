# ADR 0017: Interactive `:tutor` keyboard lesson

Date: 2026-12-20

Status: Proposed (implemented on feature branch for #459).

## Context

Reader exposes a modal keyboard with motions, counts, a Space leader, marks,
registers, VISUAL mode, and a `:` command line. Pressing `?` shows the
generated key map, which lists available bindings but does not walk a new user
through actually performing them.

## Decision

Add a `:tutor` command that opens a built-in client-side keyboard lesson
(`src/reader_mcp/web_ui/tutor.mjs`).

1. **Zero network requests and zero vault writes.** The lesson renders from
   in-memory definitions and stores completion progress solely on the device
   under `localStorage` key `reader.tutor.v1`. Progress can be reset or
   dismissed at any step.
2. **Parser-owned completion.** `createKeys()` exposes an `onEvent(listener)`
   subscription that emits structured events only when the keymap parser
   accepts a binding, updates pending leader keys, opens the command line,
   runs an Ex command, or handles Escape. Declined bindings, unrecognized keys,
   and panel-internal key handlers do not emit acceptance events, so a step
   completes only when the keymap accepts the matching command.
3. **Keymap-derived key labels.** Each step defines a predicate over the live
   `keys.listed()` entries rather than hardcoding static key names in prose.
   If a binding is remapped, the displayed key labels in `:tutor` update
   automatically.
4. **Accessibility and responsive fallback.** Every step carries an explicit
   text status label (`Complete`, `Current`, `Pending`) alongside visual
   styling, updates a polite live region on completion, respects
   `prefers-reduced-motion`, and displays a keyboard-required notice with a
   link to the help guide at phone widths without a hardware keyboard.

## Alternatives considered

- **Static exercise page:** Cannot confirm whether the keymap accepted each
  command.
- **Video walkthrough:** Cannot react to real input or adapt to remapped keys.
- **Vault-backed progress:** Adds unnecessary writes and sync state for an
  onboarding lesson.

## Consequences

- `keys.mjs` gains a small subscriber API (`onEvent`) with no change to
  existing key dispatch or timeout behavior (ADR 0004).
- `:tutor` opens on any view; document-dependent steps (heading jumps and
  highlighting) require an open document and display a prerequisite note when
  invoked without one. While `:tutor` is open, practice highlights are
  suppressed so no annotation is written to the vault.
- Browser-reserved keys (for example `Ctrl+W` in some browsers) remain noted
  via Reader's existing `Space W` alias.
