# Debate editions

A debate edition puts a navigation panel above the current Reader article. The footer, speech, reading log, revisions, margins and read receipts belong to that article. A selection opens one document. Side-by-side answers and editorial comments are excerpts. They do not generate receipts for other documents.

## Open an edition

Visit the lead article at `#read=library/debates/garden.md`. The example name stands for a vault-local slug of up to 80 lowercase letters, digits or hyphens. The front page selects opinion columns. Timeline groups submissions by seat and round. Compare pairs answers to the same question, with the selected submission below. Ruling shows findings and decisions. Replay follows an edited sequence. Profiles pair an account of each participant’s trajectory with their reflections. Only views with items appear.

Reveal identities applies to this edition across views until hidden or reloaded. This is a visual spoiler control. The vault, source, provenance, links, reading logs, speech and chat can disclose names. Use the usual vault access controls. Ask the librarians opens the existing chat for the council report when one is configured. It uses that document as context. It does not load every submission into the prompt.

## Prepare a vault edition

Keep both the lead Markdown and its matching JSON file under `library/debates/` in the private vault. For example, place the following in `garden.json` after replacing the example digest with the SHA-256 of the exact bytes of `garden.md`.

```json
{
  "title": "The Garden",
  "date": "Spring",
  "headline": "The council chose the courtyard.",
  "summary": "The courtyard offers the most shade.",
  "identities": [],
  "seats": [],
  "questions": [],
  "cases": [],
  "items": [
    {
      "view": "front",
      "label": "Editorial",
      "path": "library/debates/garden.md",
      "sha": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  ]
}
```

Item zero is the lead. Keep indices stable for shared URLs. Additional items name library Markdown files and one of `front`, `timeline`, `compare`, `ruling`, `replay` or `profiles`. Repeat a reference when it belongs in several views. The first item in each view is its default. The ruling item labelled `Council report` supplies chat context.

- Each seat has string fields `id`, `name` and `model`. Put names and aliases in `identities`. For a submission, use its seat ID in `seat`, its integer `round` and optionally `draft: true` for an earlier submission.
- Use `title`, `description`, `quote` and `kicker` for editorial context. An `arc` is an array of heading and paragraph pairs. A `note` contains a heading, comment and literal text from the rendered passage, in that order.
- Questions have a `label`, `text` and an array of plain-text `answers` in seat order. Cases are arrays of five strings giving seat, label, code, problem and response.
- Optional literal `start` and `end` markers delimit a single article inside an exported record. Reader excludes the markers, preserves offsets into the original and uses the same range for article speech. A read receipt still identifies the source file and its exact version.

If a reference or boundary is stale, Reader falls back to ordinary reading. Review the new bytes and update the matching digest and markers. Never edit an archived source to fit a manifest. To remove the edition, remove its JSON from discovery while retaining the underlying works.

Run `python3 scripts/test_jail.py -- node --test tests/debate.test.mjs` to check routing, source matching, masking and speech boundaries. Run the web build after changing the controls.
