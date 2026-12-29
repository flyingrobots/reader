# Design sheet: Admin › Models

Route `#admin/models`. Sources: `web/src/local-model.tsx` (`LocalModelSection` and its cards),
`web/src/llm-check.tsx` (Sanity Check), `web/src/task-models.tsx` (per-task choices) and `web/src/model-order.tsx` (filing and startup settings).

## Focused activity

**Run bulk, private, judgment-light language work on a model you control, and see what it produced.** The page answers these questions, top to bottom:

1. Which server am I talking to, and does my text leave this machine? (Provider)
2. Is the server up, and which models are loaded? (Server)
3. What is running right now, and how fast? (Now)
4. What is waiting, and how do I run, pause or queue more? (Queue)
5. What finished, and why was anything rejected? (Recent)
6. Which outputs are current or stale? (Outputs in use)
7. Which tasks may run, on which model? (Tasks)
8. Which providers may handle filing? (Filing models)
9. Which model handles a particular step? (Models by task)
10. Can the selected model answer me, and what did startup/inference report? (LLM Sanity Check)

Work starts through an explicit Run, server control, or Sanity Check Send action. A remote server is refused unless
you allow it, and the page says plainly that text then leaves the machine. Sanity Check composes the installed
shadcn `Message`, `Bubble`, `InputGroup` and `CodeBlock` primitives; it shares the saved startup settings with filing.
The output panel's Copy action appears on hover or keyboard focus and stays visible on touch devices. It copies
the complete displayed output, including startup diagnostics, reasoning and response, with a copied confirmation.

## Layout

```mermaid
flowchart TB
  tb[Toolbar: server state · what this page is for] --> notices[Notices: GPU coordination · remote notice]
  notices --> r1[CardGrid: Provider form · Server]
  r1 --> r2[CardGrid: Now · Queue]
  r2 --> r3[CardGrid: Recent · Outputs in use]
  r3 --> tasks[Tasks form]
```

Two cards share each row on a wide screen and stack on tablets and phones. Forms keep their Save button in the card footer.

## Atomic composition

| Tier | Parts |
| --- | --- |
| Atoms (shadcn) | `Button`, `ButtonGroup`, `Switch`, `Select`, `Input`, `Spinner`, `Collapsible`, `AlertDialog` |
| Atoms (theme) | `StatusBadge` (server: Ready = ok, Busy and Starting = active, Off = neutral, Not installed = attention, Error = error; provider scope), `RunStateIcon` (recent outcomes; replaces the ✓ ! ✕ – glyphs) |
| Molecules | `Toolbar`, `Notice`, `FactList`, `LoadingState`; shadcn `Item` rows for models, queue tasks and recent items; `Field`/`FieldGroup` forms |
| Organisms | `StatusCard` ×7, `ConfirmAction` (*Stop server…* → *Stop for every tool* / *Keep running*) |
| Template | `AdminPage`, `CardGrid` |
| Page | `LocalModelSection` binds `context.localModel` and `localModelAction` |

Live previews, recent-run output and cached samples compose shadcn `Message`, `MessageContent`, `Bubble` and `Badge` with the Admin font token. Sample source paths use `MessageHeader`. Output stays escaped plain text with line breaks preserved; it does not inherit article serif typography. The live preview has a bounded scroll area and a caret that respects reduced motion. Reading surfaces retain their separate `.lm-mark` attribution style.

## Test hooks

`[data-lm=server|provider|now|queue|recent|outputs|settings|models|items|item-trigger|reason|count|sample|output|mark|thinking|remote-refused|remote-warning]`, `[data-server-state]`, `[data-provider]`, `[data-model][data-loaded]`, `[data-queue]`, `[data-item][data-item-state]`, `[data-outputs]`, `[data-setting]`, and the ids `lm-server-start`, `lm-server-stop`, `lm-server-stop-confirm`, `lm-server-state`, `lm-provider-*`, `lm-api-key*`, `lm-preview`, `lm-pause`, `lm-cancel`, `lm-gpu`, `lm-remote-notice`, `lm-remote-warning`.
